"""ActionRegistry — the single audited write path (EPIC #1848 / keystone #2013).

See ``docs/contributor_manual/architecture/action_layer.md``. The shapes here are the interface
contract the per-domain sweep (#2014) builds on; do not fork them.

Snapshot approach (design choice **(a)**): the action's ``execute`` returns
``(result, ChangeSpec)`` and the ChangeSpec carries ``before``/``after`` itself.
``invoke`` does NOT call a separate ``snapshot(db, params)`` callable. This is
the cleaner of the two options offered by the plan because ``execute`` can embed
ids it *produced* (e.g. the merge's own audit id, which its undo needs)
into ``after`` — a blind before/after snapshot taken by ``invoke`` could not.

``invoke`` contract:
  1. resolve the action (unknown name -> :class:`ActionNotFoundError`)
  2. validate ``raw_params`` into the action's Pydantic ``params_model``
  3. run ``execute(db, params, ctx)`` -> ``(result, ChangeSpec)``
  4. write an :class:`fichero_server.models.ActionAudit` row — **NOT best-effort**
     (if the audit cannot be written the action fails)
  5. ``emit_change`` to the observable layer — **best-effort** (never raises)
  6. return an :class:`ActionResult`
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from fichero_server.core.timeutil import version_token

from fichero_server.actions import answered_rows

logger = logging.getLogger(__name__)

EmitFn = Callable[["ActionContext", "ChangeSpec"], None]


# =============================================================================
# Context, result, and the change spec returned by execute()
# =============================================================================


@dataclass
class ActionContext:
    """Who/where/why an action is running.

    ``library_path`` is required for ``emit_change`` (the observable layer is
    keyed by library); routes populate it from the ``X-Fichero-Library-Path``
    header. ``actor``/``origin_window`` flow straight into the audit + change
    event. ``run_id`` ties the action to an AI run (#1832).

    ``on_progress`` / ``on_document`` / ``should_cancel`` are OPTIONAL hooks a route can
    attach so a long-running action (folder ingest) can report progress and
    per-item results back to the caller WHILE it runs — not only in the trailing
    ``ChangeSpec``. The action layer stays the one audited write path; these
    callbacks are read-only side-channels for live UI updates (#4065/#4067).
    Default ``None`` so chat-tools / App Intents / tests that don't care about
    streaming are untouched.
    """

    actor: str = "system"
    # Client surface (X-Fichero-Client) — audit attribution only, never authz (#4469).
    client: str | None = None
    # The paired device behind a device token, {id, name}: attribution only (#5319).
    device: dict | None = None
    origin_window: str | None = None
    run_id: str | None = None
    library_path: str | None = None
    is_bootstrap: bool = False
    on_progress: "Callable[[int, int], None] | None" = None
    on_document: "Callable[[Any], None] | None" = None
    should_cancel: "Callable[[], bool] | None" = None
    # #4869: True ONLY when the CALLING ROUTE CODE ITSELF is one of the MCP
    # tool routes (`api/routes/mcp/tools.py`) -- hardcoded `True` there, by
    # the route's own identity, never derived from anything a client sends
    # (unlike `client` above, which comes from an optional, self-reported
    # header and is explicitly documented as unverified). This identifies
    # the SURFACE an action came through, not a verified property of the
    # authenticated account -- there is no first-class "agent principal"
    # today (#4869's own open question). A write path uses this ONLY to
    # decide `KnowledgeClaim.provenance_kind` (`human` vs `agent`); it is
    # never an authorization input.
    via_mcp: bool = False
    # True ONLY inside an invocation the undo endpoint made (`inverse_of` set by `_invoke`, never a client's word): an action that
    # may write only what an earlier audit row held (`taxonomy.restore`) refuses every other caller.
    is_undo: bool = False
    # A read-only action that lists documents keeps only those this returns True for (set for a caller whose reads differ
    # page by page: a person with a deny, or shared a folder). None: everything (#6320).
    may_read: "Callable[[str], bool] | None" = None


def started_by_for(ctx: "ActionContext") -> str:
    """Who a run says started it: "<client> for <person>" for a CLI or MCP client, "<person> on <device>" for a
    device, "<agent> for <person>" for an agent session, else the person (#5732, #2403)."""
    person = ctx.actor or "owner"
    device = ctx.device or {}
    if agent := device.get("agent"):
        return f"{agent} for {person}"
    name = device.get("name")
    if not name:
        return person
    return f"{name} for {person}" if device.get("kind") in ("cli", "mcp") else f"{person} on {name}"


@dataclass
class ActionResult:
    """What ``invoke`` returns to a caller (route / chat tool / test)."""

    ok: bool
    result: Any
    audit_id: str
    changed_domains: list[str]


@dataclass
class ChangeSpec:
    """What ``execute`` hands back to ``invoke`` so it can audit + broadcast.

    ``before``/``after`` are JSON-able dicts (``model_dump(mode="json")``) and
    become the audit's undo payload. ``emit_type`` + the typed id-lists feed a
    single :class:`fichero_server.api.change_stream.ChangeEvent`; carrying every touched
    domain's ids in one typed event matches the proven observable-layer pattern
    (the existing merge emits one ``entity.merged`` carrying both entity + claim
    ids). ``domains`` populates :attr:`ActionResult.changed_domains`.
    """

    domains: list[str]
    target_ids: list[str] = field(default_factory=list)
    before: dict | None = None
    after: dict | None = None
    #: #4955 addendum: set this to the SAME id an ``execute`` already minted
    #: for its OWN child rows (e.g. a segment action's `SegmentVersion`/
    #: `SegmentForwarding.audit_id`) so ``invoke`` uses it as the
    #: `ActionAudit.id` it writes for this call, instead of a second,
    #: unrelated default id -- the two must be the SAME id for a child row's
    #: `audit_id` to ever resolve to a real audit row. ``None`` (the
    #: default) leaves `ActionAudit`'s own default factory in charge, so
    #: every action that does not mint its own child-row id is unaffected.
    audit_id: str | None = None
    emit_type: str | None = None
    entity_ids: list[str] = field(default_factory=list)
    claim_ids: list[str] = field(default_factory=list)
    document_ids: list[str] = field(default_factory=list)
    artifact_ids: list[str] = field(default_factory=list)
    citation_ids: list[str] = field(default_factory=list)
    reference_ids: list[str] = field(default_factory=list)
    interpretation_ids: list[str] = field(default_factory=list)
    #: Source-model slice 2 (#4920). Nothing emits these yet -- no segment
    #: action exists until slice 4.
    segment_ids: list[str] = field(default_factory=list)
    pass_ids: list[str] = field(default_factory=list)
    note_ids: list[str] = field(default_factory=list)
    annotation_ids: list[str] = field(default_factory=list)
    action_ids: list[str] = field(default_factory=list)
    research_ids: list[str] = field(default_factory=list)
    #: See `ChangeEvent.row_kind`.
    row_kind: str | None = None
    # #4205: document id -> parent id, for ids in ``document_ids``. Absent
    # means "parent unknown, fetch it" and NEVER "root", so bulk actions
    # that only have ids may leave it empty without misleading a client.
    document_parents: dict[str, str] = field(default_factory=dict)
    emit_fn: EmitFn | None = None


# Type aliases for the action callables.
ExecuteFn = Callable[[Any, BaseModel, ActionContext], "tuple[Any, ChangeSpec]"]
# invert(before, after, ctx) -> (inverse_action_name, inverse_raw_params) | None
InvertFn = Callable[
    [dict | None, dict | None, ActionContext], "tuple[str, dict] | None"
]


@runtime_checkable
class Action(Protocol):
    """Structural type for a registered action (the execute callable)."""

    def __call__(
        self, db: Any, params: BaseModel, ctx: ActionContext
    ) -> tuple[Any, ChangeSpec]: ...


@dataclass
class ActionRegistration:
    """One entry in the registry."""

    name: str
    params_model: type[BaseModel]
    execute: ExecuteFn
    domains: list[str]
    undoable: bool = False
    invert: InvertFn | None = None
    atomic: bool = True
    # Whether this action only READS state (no domain mutation). The action layer
    # is otherwise the write path — every registered action is assumed to mutate
    # unless it explicitly opts in here. The chat-tools agent loop (#1847) uses
    # this bit to expose/dispatch ONLY read-only actions while mutations stay
    # gated behind a later write-policy review (EPIC #1848). Default False =
    # mutating, so existing actions are untouched and fail safe.
    read_only: bool = False
    # #4957: when THIS action is the one being undone (i.e. it is itself an
    # inverse/redo row with `inverse_of` set) and it has its OWN `invert`,
    # compute the next step from ITS OWN recorded `after` instead of
    # replaying the row it points at. Declared per action, opt-in, default
    # False -- every action that does not set this keeps today's replay
    # behaviour byte-for-byte (`actions_registry.undo_action`'s redo leg).
    # Segment actions that MINT a new id/physical row on redo (create,
    # pass_create's inverse `pass_delete`, merge, split, carry, match_propose)
    # set this so redoing them undoes/redoes the SAME id every time, never a
    # replay of an earlier, now-stale row's params; segment actions with a
    # working compare-and-set token (update, delete, undelete,
    # restore_version) do NOT set it -- replay-with-a-refreshed-token is
    # already provably correct for them (see `_refresh_replay_expected_versions`)
    # and stays their behaviour. Never a name-prefix test, never global.
    # #5057: also the inverse of a create whose params audit a DIGEST in place of their content
    # (`audit_with_digests`): replaying such a create's audit row would run it without the words.
    redo_via_own_invert: bool = False
    # The action's own inverse keeps work done since (it writes only where the thing still holds what this step
    # left, and says it kept the rest), so taking the step back after a later change is safe and is not refused
    # as overwriting it (`safety.undo.refuses-when-changed`). Set only where the inverse has been read and does
    # that: `document.write_extracted_date` passes `expected` and keeps a date changed since (#5597).
    undo_keeps_later_work: bool = False
    # Only a library OWNER may run this action (`sharing.owner-only-asserted-in-the-action`, #5766). Asserted here,
    # in `invoke`, before `execute`, so every door (`POST /api/actions/invoke`, MCP, chat, a route) is held to it
    # with library WRITE alone never enough. The loopback owner (bootstrap) passes. Declared per action.
    owner_only: bool = False
    # Whose ownership `owner_only` asks for: "library" (the library's owner role, the default) or "app" (the person is an owner of
    # the app, `AccountUser.is_owner`): an app-wide setting such as Multi-user belongs to no one library (## 797).
    owner_scope: str = "library"
    # A confirmation (a verdict, a merge): only a person's session runs it, an agent session is refused with 403
    # `agent_cannot_confirm` (`multiuser.agent-proposes-person-confirms`, #9433). Declared per action.
    person_confirms: bool = False
    # A compare-and-set for an update of a row that others may be writing (`multiuser.no-silent-overwrite`, #9433):
    # `current_version(db, params)` answers `(version, row)` for the row the params name, or None when it is gone.
    # `invoke` refuses, before `execute`, a session naming no `expected_version` when it is an agent's, and a version
    # that is no longer the row's (409 `version_conflict`, the current row and the agent who wrote it). Declared per action.
    current_version: Callable[[Any, BaseModel], tuple[int, dict] | None] | None = None
    # For an action whose effect is not all in the database (a file in the project folder): `snapshot(db, params, ctx)` reads
    # what it will touch before it runs, and `restore(db, params, ctx, token)` puts just that back if the invocation then
    # fails (the action, its audit row, the commit). Every door, an undo and a redo too, goes through `invoke`, so every door has it.
    snapshot: Callable[[Any, BaseModel, ActionContext], Any] | None = None
    restore: Callable[[Any, BaseModel, ActionContext, Any], None] | None = None


class ActionNotFoundError(KeyError):
    """Raised by ``invoke``/``get`` for an unregistered action name."""


class ActionRefused(Exception):
    """An action refusing, changing nothing, because what it would act on has changed since (a redo of an
    accept whose proposal a later run replaced). Its message says so in words; routes, the undo/redo route
    among them, answer 409."""


# =============================================================================
# The registry
# =============================================================================


class ActionRegistry:
    """Process-global map of ``<domain>.<verb>`` -> :class:`ActionRegistration`."""

    def __init__(self) -> None:
        self._actions: dict[str, ActionRegistration] = {}

    def register(self, reg: ActionRegistration) -> ActionRegistration:
        """Register (or overwrite) an action. Overwrite is intentional so a
        module re-imported under test re-registers idempotently."""
        self._actions[reg.name] = reg
        logger.debug("action registered: %s (undoable=%s)", reg.name, reg.undoable)
        return reg

    def get(self, name: str) -> ActionRegistration:
        try:
            return self._actions[name]
        except KeyError as exc:
            raise ActionNotFoundError(name) from exc

    def names(self) -> list[str]:
        return sorted(self._actions)

    def all(self) -> list[ActionRegistration]:
        return [self._actions[n] for n in self.names()]

    # -- the one write choke point -------------------------------------------

    def invoke(
        self,
        db: Any,
        name: str,
        raw_params: dict,
        ctx: ActionContext,
        *,
        inverse_of: str | None = None,
    ) -> ActionResult:
        """`_invoke`, with the action's own `restore` run if it fails (see :attr:`ActionRegistration.snapshot`)."""
        from fichero_server.llm.usage import spending_as

        reg = self.get(name)  # ActionNotFoundError if unknown
        with spending_as(ctx):  # a model call inside the action is spent for this session (`multiuser.cost-per-identity`)
            if reg.snapshot is None or reg.restore is None:
                return self._invoke(db, name, raw_params, ctx, inverse_of=inverse_of)
            params = reg.params_model.model_validate(raw_params)
            token = reg.snapshot(db, params, ctx)
            try:
                return self._invoke(db, name, raw_params, ctx, inverse_of=inverse_of)
            except BaseException:
                reg.restore(db, params, ctx, token)
                raise

    def _invoke(
        self,
        db: Any,
        name: str,
        raw_params: dict,
        ctx: ActionContext,
        *,
        inverse_of: str | None = None,
    ) -> ActionResult:
        """Validate -> execute -> audit -> emit. The single mutation path.

        ``inverse_of`` is set by the undo endpoint when this invocation IS the
        inverse of an earlier action: it records the original audit's id on the
        new row so that undoing THIS row (undo-of-undo / redo) can replay the
        original forward action. Ordinary callers leave it ``None``.
        """
        from fichero_server.actions.audit_chain import save_chained_audit
        from fichero_server.models import ActionAudit  # local import: avoid cycle at module load

        reg = self.get(name)  # ActionNotFoundError if unknown
        from fichero_server.security import authz

        if reg.person_confirms and (ctx.device or {}).get("agent"):
            raise authz.AuthorizationError("an agent proposes; a person confirms", required=authz.REQUIRED_PERSON)
        if not ctx.is_bootstrap and (ctx.device or {}).get("agent"):
            authz.assert_agent_limit(ctx.actor, ctx.library_path, ctx.device["agent"], write=True)
        params = reg.params_model.model_validate(raw_params)
        ctx = replace(ctx, is_undo=inverse_of is not None)

        if reg.owner_only and not ctx.is_bootstrap:
            if reg.owner_scope == "app":
                authz.require_app_owner(ctx.actor)
            else:
                authz.require_owner(ctx.actor, ctx.library_path)  # raises AuthorizationError: nothing has run yet
        target_ids = authz.target_ids_from_params(params)
        app_wide = reg.owner_only and reg.owner_scope == "app"  # checked above: it names no library to write
        if not ctx.is_bootstrap and not app_wide:
            # A claim or entity rests on pages this caller may not read: its routes sit behind `whole_library_reader_only`, so the
            # action twin is refused to the same callers (#6325: a denied editor deleted a seeded claim through /api/actions/invoke).
            if target_ids and {"claim", "entity"} & set(reg.domains) and not (
                authz.reads_every_gated_page(ctx.actor, ctx.library_path) or authz.is_library_owner(ctx.actor, ctx.library_path)
            ):
                raise authz.AuthorizationError("read access denied", required="read")
            # A schedule or file watcher fires a saved recipe with no caller to check, so the save is held to the run rule (#6325, review 8 item 4).
            if name in ("workflow.create", "workflow.update", "workflow.import") and authz.page_walk_needed(ctx.actor, ctx.library_path) and not (
                authz.reads_every_gated_page(ctx.actor, ctx.library_path)
            ):
                from fichero_server.workflows.run_scope import recipe_hazard, saved_recipe_nodes, with_sub_workflows
                from fichero_server.workflows.subworkflow import sub_workflow_resolver_for_db

                if why := recipe_hazard(with_sub_workflows(saved_recipe_nodes(name, params), sub_workflow_resolver_for_db(db))):
                    raise authz.AuthorizationError(why, required="read")
            if not target_ids:
                authz.assert_can_write(ctx.actor, ctx.library_path)
            for target_id in target_ids:
                authz.assert_can_write(ctx.actor, ctx.library_path, target_id)

        if reg.current_version is not None and inverse_of is None:
            _refuse_stale_write(db, reg, params, ctx, target_ids)

        from fichero_server import sync_folder
        from fichero_server.actions import page_text_cache

        if reg.atomic:
            with db.transaction():
                result, spec = reg.execute(db, params, ctx)
                # `page_content` is a cache of the derived text (#5077); the one writer is called
                # here so it commits or rolls back with the change that made it stale.
                refreshed = page_text_cache.refresh_in_transaction(db, spec, name, params)
                # Its re-embed is queued in the same transaction: a crash cannot lose it (#5359).
                page_text_cache.queue_reembed(db, refreshed, run_id=ctx.run_id, library=ctx.library_path)
                # And the rewrite of its files in any synced folder (#4952).
                touched = [*refreshed, *spec.document_ids]
                sync_folder.queue_rewrites(db, touched, watched=_waited_on(ctx, touched))
                # A move or rename in the project re-arranges any kept-arranged folder (#5480).
                sync_folder.queue_arrangement(db, name)

                # Audit write is NOT best-effort: if it fails the action fails. The
                # before/after captured by execute ARE the undo payload.
                audit = ActionAudit(
                    **({"id": spec.audit_id} if spec.audit_id else {}),
                    action_name=name,
                    actor=ctx.actor,
                    client=ctx.client,
                    device=ctx.device,
                    target_ids=list(spec.target_ids),
                    params=_audit_params(params),
                    before=spec.before,
                    after=spec.after,
                    run_id=ctx.run_id,
                    inverse_of=inverse_of,
                )
                save_chained_audit(db, audit)
        else:
            result, spec = reg.execute(db, params, ctx)
            refreshed = page_text_cache.refresh_in_transaction(db, spec, name, params)
            page_text_cache.queue_reembed(db, refreshed, run_id=ctx.run_id, library=ctx.library_path)
            touched = [*refreshed, *spec.document_ids]
            sync_folder.queue_rewrites(db, touched, watched=_waited_on(ctx, touched))
            sync_folder.queue_arrangement(db, name)
            audit = ActionAudit(
                **({"id": spec.audit_id} if spec.audit_id else {}),
                action_name=name,
                actor=ctx.actor,
                client=ctx.client,
                device=ctx.device,
                target_ids=list(spec.target_ids),
                params=_audit_params(params),
                before=spec.before,
                after=spec.after,
                run_id=ctx.run_id,
                inverse_of=inverse_of,
            )
            save_chained_audit(db, audit)

        # The request's answer names this row (`undo.one-path.every-answer-names-its-row`).
        answered_rows.note(audit.id)

        # Broadcast to the observable layer — best-effort, never breaks the action.
        self._emit(ctx, spec)

        return ActionResult(
            ok=True,
            result=result,
            audit_id=audit.id,
            changed_domains=list(spec.domains),
        )

    def _emit(self, ctx: ActionContext, spec: ChangeSpec) -> None:
        from fichero_server.api.change_stream import CHANGE_ID_LISTS, _emitting_agent, emit_change  # local: avoid cycle at module load

        if spec.emit_fn is not None:
            token = _emitting_agent.set((ctx.device or {}).get("agent"))
            try:
                spec.emit_fn(ctx, spec)
            except Exception as exc:  # pragma: no cover - emit is already best-effort
                logger.debug("action custom emit_change failed (ignored): %s", exc)
            finally:
                _emitting_agent.reset(token)
            return
        if not ctx.library_path or not spec.emit_type:
            return
        try:
            # Iterates the one declared tuple (source-model slice 2, #4920)
            # rather than naming each id list here by hand -- a kind added
            # to CHANGE_ID_LISTS and to ChangeSpec reaches emit_change with
            # no third edit needed.
            id_list_kwargs = {name: getattr(spec, name) for name in CHANGE_ID_LISTS}
            emit_change(
                ctx.library_path,
                type=spec.emit_type,
                row_kind=spec.row_kind,
                document_parents=spec.document_parents,
                run_id=ctx.run_id,
                actor=ctx.actor,
                origin_window=ctx.origin_window,
                origin_user=ctx.actor,
                device=(ctx.device or {}).get("name"),
                agent=(ctx.device or {}).get("agent"),
                **id_list_kwargs,
            )
        except Exception as exc:  # pragma: no cover - emit is already best-effort
            logger.debug("action emit_change failed (ignored): %s", exc)


def _refuse_stale_write(db: Any, reg: ActionRegistration, params: BaseModel, ctx: ActionContext, target_ids: list[str]) -> None:
    """`multiuser.no-silent-overwrite`: 409 `version_required` for an agent that names no version, 409 `version_conflict`
    for one that is no longer the row's. A person's edit that names none is let through (the app keeps its own guard)."""
    from fastapi import HTTPException

    from fichero_server.models import ActionAudit

    # ponytail: a check before `execute`, not a row lock; two agents reading one version at the same instant can both pass.
    # A compare-and-set inside the write's transaction is the upgrade path.
    expected = getattr(params, "expected_version", None)
    if expected is None:
        if (ctx.device or {}).get("agent"):
            raise HTTPException(status_code=409, detail={
                "code": "version_required", "message": f"{reg.name} needs expected_version from an agent session: read the row, send its version",
            })
        return
    found = reg.current_version(db, params)
    if found is None or found[0] == expected:
        return  # a missing row is the action's own 404
    version, row = found
    wrote = db.query_json_list_intersects(ActionAudit, "target_ids", target_ids)
    last = max(wrote, key=lambda a: a.created_at, default=None)
    raise HTTPException(status_code=409, detail={
        "code": "version_conflict", "message": "changed since it was read; nothing was written",
        "expected_version": expected, "current_version": version, "current": row,
        "agent": ((last.device or {}).get("agent") if last else None),
    })


class Versioned(BaseModel):
    """Mixin for an update action's params: the version of the row as last read."""

    expected_version: int | None = Field(default=None, description="The row's version as last read (its `version_token`); a changed row is refused 409 `version_conflict`. An agent session must name it.")


def row_version(model: type, id_field: str):
    """`current_version` for an action whose params name a row by `id_field` and whose row keeps `updated_at`."""

    def current(db: Any, params: BaseModel) -> tuple[int, dict] | None:
        row = db.get(model, getattr(params, id_field))
        return None if row is None else (version_token(row.updated_at), row.model_dump(mode="json"))

    return current


# Process-global singleton — THE registry.
registry = ActionRegistry()


#: A change to more pages than this is bulk work (an import, a run), not one a person waits on.
WAITED_ON_PAGES = 10  # ponytail: a count, not a signal from the app; a "the person is looking" flag if this misjudges


def _waited_on(ctx: ActionContext, document_ids: list[str]) -> bool:
    """A person's own small change, whose results they wait to see (`activity.throttle.watched-first`):
    not a run's, not the engine's, not an edit read back from a synced folder."""
    from fichero_server.models.readings import FROM_SYNCED_FOLDER, OUTSIDE_FICHERO

    return (ctx.run_id is None and ctx.actor not in ("system", OUTSIDE_FICHERO, FROM_SYNCED_FOLDER)
            and len(set(document_ids)) <= WAITED_ON_PAGES)


def _audit_params(params: BaseModel) -> dict:
    """What of an action's params the audit row keeps.

    Every action's params are audited in full -- that is the default and it
    stays the default, because an audit chain that quietly drops arguments
    cannot be used to answer "what exactly was asked for".

    A params model may narrow this by defining ``audit_params()``, and exactly
    one kind of thing may use it: CONTENT THE RECORD ALREADY HOLDS ONCE
    (source-model slice 8, #4934). A person's transcription of a line belongs
    in the reading they wrote; copying it into the audit chain as well makes
    the chain a second, un-editable edition of the same text, growing without
    limit and never corrected. The digest goes in instead, which still proves
    which text the action wrote. Nothing may hide an id, a target or a
    decision this way.
    """
    hook = getattr(params, "audit_params", None)
    if callable(hook):
        return hook()
    return params.model_dump(mode="json")


def audit_with_digests(params: BaseModel, *fields: str) -> dict:
    """An ``audit_params()`` body: every argument, with each named CONTENT field replaced by
    ``<field>_sha256`` (absent when the field was empty), as ``_audit_params`` allows (#5057).

    A params model that uses it must not be REDONE by replaying its audit row: the default redo
    re-runs the forward action with these params, and the words are not in them. Its inverse must
    redo by its own invert (``redo_via_own_invert``), restoring the row's own snapshot.
    """
    recorded = params.model_dump(mode="json")
    for name in fields:
        value = recorded.pop(name, None)
        if value is not None:
            text = value if isinstance(value, str) else json.dumps(value, sort_keys=True)
            recorded[f"{name}_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return recorded


def action(
    name: str,
    params_model: type[BaseModel],
    *,
    domains: list[str],
    undoable: bool = False,
    invert: InvertFn | None = None,
    atomic: bool = True,
    read_only: bool = False,
    redo_via_own_invert: bool = False,
    undo_keeps_later_work: bool = False,
    owner_only: bool = False,
    owner_scope: str = "library",
    person_confirms: bool = False,
    current_version: Callable[[Any, BaseModel], tuple[int, dict] | None] | None = None,
    snapshot: Callable[[Any, BaseModel, ActionContext], Any] | None = None,
    restore: Callable[[Any, BaseModel, ActionContext, Any], None] | None = None,
) -> Callable[[ExecuteFn], ExecuteFn]:
    """Decorator: register ``fn`` as the action ``name``.

    ``fn`` must have signature ``(db, params, ctx) -> (result, ChangeSpec)``.

    ``read_only=True`` marks an action that only reads state; the chat-tools
    agent loop (#1847) only exposes/dispatches these while mutations stay gated.

    ``redo_via_own_invert=True`` -- see :attr:`ActionRegistration.redo_via_own_invert`
    (#4957). Opt-in, per action; default False leaves every action's redo
    behaviour exactly as it is today.
    """

    def decorator(fn: ExecuteFn) -> ExecuteFn:
        registry.register(
            ActionRegistration(
                name=name,
                params_model=params_model,
                execute=fn,
                domains=list(domains),
                undoable=undoable,
                invert=invert,
                atomic=atomic,
                read_only=read_only,
                redo_via_own_invert=redo_via_own_invert,
                undo_keeps_later_work=undo_keeps_later_work,
                owner_only=owner_only,
                owner_scope=owner_scope,
                person_confirms=person_confirms,
                current_version=current_version,
                snapshot=snapshot,
                restore=restore,
            )
        )
        return fn

    return decorator
