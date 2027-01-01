"""Generic action-registry endpoints (EPIC #1848 keystone #2013).

Exposes the whole :data:`fichero_server.actions.registry` over HTTP so chat tools
(#1847), App Intents (#1837), and UI-action tests all drive the SAME audited
choke point:

  * ``POST /api/actions/invoke``  — run any registered action by name.
  * ``GET  /api/actions/registry`` — list registered actions + their param schemas.
  * ``GET  /api/actions/audit``   — recent audit log (newest first) for the undo stack.
  * ``POST /api/actions/audit/{audit_id}/undo`` — reverse an undoable action (or
    redo, when the target audit is itself an inverse).

Path note: ``/api/actions`` (no suffix) and ``/api/actions/{action_id}`` are
already owned by the Action *Library* router (``routes/actions.py``). To avoid
clobbering it (constitution: iterate-not-replace), the registry listing lives at
``/api/actions/registry`` rather than ``GET /api/actions``, and this router is
registered BEFORE ``actions.router`` so its static paths win over the library's
``/{action_id}`` dynamic segment.

Actor: derived from the authenticated request state by ``action_context`` so it
cannot be forged through request bodies or headers.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field, ValidationError, model_validator

from fichero_server.api.library_header import optional_library_path, require_library_path
from fichero_server.security import authz
from fichero_server.actions import ActionContext, ActionNotFoundError, ChangeSpec, action, registry
from fichero_server.actions.registry import ActionRefused
from fichero_server.actions.undo import UndoneSet
from fichero_server.actions.undo import undo_set as undo_steps_together
from fichero_server.api.auth import action_context, library_access_denial_payload, require_socket
from fichero_server.db.app import get_app_db
from fichero_server.api.main import (
    LibraryAccessDeniedError,
    get_library_database,
    get_library_database_for_write,
)
from fichero_server.db import Database
from fichero_server.models import ActionAudit

router = APIRouter(prefix="/actions", tags=["actions"])


# =============================================================================
# Request / response models
# =============================================================================


class InvokeActionRequest(BaseModel):
    name: str = Field(description="Registered action name, '<domain>.<verb>'")
    params: dict = Field(default_factory=dict, description="Raw action params")
    run_id: str | None = Field(default=None, description="AI run id, if any (#1832)")

    # SECURITY: actor and origin_window are NOT accepted from the request body.
    # The actor is derived from the authenticated session (action_context dependency)
    # and cannot be forged. Reject any request that tries to set them (#3285).
    actor: str | None = Field(
        default=None,
        description="DEPRECATED — rejected if set. Actor comes from the authenticated session.",
        exclude=True,
    )
    origin_window: str | None = Field(
        default=None,
        description="DEPRECATED — rejected if set. Use X-Fichero-Origin-Window header.",
        exclude=True,
    )

    @model_validator(mode="after")
    def reject_deprecated_fields(self) -> "InvokeActionRequest":
        """Reject actor/origin_window in the body — they must come from auth headers."""
        if self.actor is not None:
            raise ValueError(
                "actor must not be set in the request body; "
                "it is derived from the authenticated session"
            )
        if self.origin_window is not None:
            raise ValueError(
                "origin_window must not be set in the request body; "
                "use the X-Fichero-Origin-Window header instead"
            )
        return self


class ActionResultResponse(BaseModel):
    ok: bool
    result: Any
    audit_id: str
    changed_domains: list[str]


class RegisteredActionInfo(BaseModel):
    name: str
    undoable: bool
    domains: list[str]
    params_schema: dict


class RegisteredActionsResponse(BaseModel):
    items: list[RegisteredActionInfo]
    count: int


class AuditLogEntry(BaseModel):
    """One row of the audit log, shaped for the UI/undo stack."""

    id: str
    action_name: str
    actor: str
    client: str | None = Field(
        default=None,
        description="Client surface that invoked the action (X-Fichero-Client), e.g. fichero-mcp (#4469).",
    )
    device: dict | None = Field(
        default=None,
        description="The paired device that made the edit, {id, name}; None = the host (#5319).",
    )
    agent: str | None = Field(default=None, description="The agent session that ran it, e.g. worker:x; None for a person's own action (#9433).")
    target_ids: list[str]
    created_at: str
    undone: bool
    inverse_of: str | None = None
    undoable: bool = Field(
        description="Whether this row can be reversed (or, if itself an inverse, redone)."
    )


class AuditLogResponse(BaseModel):
    items: list[AuditLogEntry]
    count: int


# =============================================================================
# Endpoints
# =============================================================================


# Actions only this Mac's own app, over the engine's Unix socket, may run, undo or redo (`sharing.multiuser-switch-only-from-the-socket`, #9441).
SOCKET_ONLY_ACTIONS = frozenset({"sharing.set_multiuser"})


@router.post("/invoke", response_model=ActionResultResponse)
async def invoke_action(
    body: InvokeActionRequest,
    http_request: Request,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ActionResultResponse:
    """Validate + run a registered action through the audited choke point."""
    ctx.run_id = body.run_id
    if body.name in SOCKET_ONLY_ACTIONS:
        require_socket(http_request, "only this Mac's own app can change Multi-user")
    try:
        # Off the loop: a bulk delete of runs held every other request for seconds (#6732).
        result = await asyncio.to_thread(registry.invoke, db, body.name, body.params, ctx)
    except ActionNotFoundError:
        raise HTTPException(status_code=404, detail=f"Unknown action: {body.name}")
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())
    except ActionRefused as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except authz.AuthorizationError as exc:
        if exc.required == "hidden":
            raise HTTPException(status_code=404, detail="Not found") from exc
        raise LibraryAccessDeniedError(
            library_access_denial_payload(
                request=http_request,
                library_path=ctx.library_path or "",
                required=exc.required if exc.required == authz.REQUIRED_PERSON else "write",
                detail=str(exc),
            )
        ) from exc
    return ActionResultResponse(
        ok=result.ok,
        result=result.result,
        audit_id=result.audit_id,
        changed_domains=result.changed_domains,
    )


def _action_info(reg, *, summary: bool = False) -> RegisteredActionInfo:
    return RegisteredActionInfo(name=reg.name, undoable=reg.undoable, domains=list(reg.domains),
                                params_schema={} if summary else reg.params_model.model_json_schema())


@router.get("/registry", response_model=RegisteredActionsResponse,
            openapi_extra={"x-fichero-agent-defaults": {"summary": True}})
async def list_registered_actions(
    summary: Annotated[bool, Query(description=(
        "a lean summary: each action's name, domains and whether it can be undone, without its parameter schema "
        "(GET /api/actions/registry/{name} gives one action whole)"))] = False,
    q: Annotated[Optional[str], Query(description="only actions whose name or domain holds these words")] = None,
) -> RegisteredActionsResponse:
    """List every registered action + its param JSON schema.

    This is what chat tools (#1847) and App Intents (#1837) read to build their
    tool/intent definitions from the single registry. ``summary`` (an agent's default) leaves the schemas out
    (`openapi.mcp.answers-fit-an-agent`).
    """
    needle = (q or "").casefold()
    items = [_action_info(reg, summary=summary) for reg in registry.all()
             if not needle or needle in reg.name.casefold() or any(needle in d.casefold() for d in reg.domains)]
    return RegisteredActionsResponse(items=items, count=len(items))


@router.get("/registry/{name}", response_model=RegisteredActionInfo)
async def get_registered_action(name: str) -> RegisteredActionInfo:
    """One registered action whole, with its parameter schema; 404 for a name the registry does not have."""
    reg = next((r for r in registry.all() if r.name == name), None)
    if reg is None:
        raise HTTPException(status_code=404, detail=f"no action named {name!r}")
    return _action_info(reg)


def _refresh_replay_expected_versions(params: dict, after: dict | None) -> dict:
    """Freshen any optimistic-concurrency token(s) in a redo's replayed
    params using the CURRENT state the undo's OWN execution just recorded
    (#4957: "redo is the inverse of the inverse, worked out from the undo's
    own `after`, never a replay of recorded params").

    Redo replays the ORIGINAL forward action by name, but that action's
    recorded ``expected_version``/``expected_versions`` are however-old they
    were when it first ran. "Versions only go up" (the constitution segments
    hold to): the undo itself bumped the version at least once since then,
    so a byte-for-byte replay of the recorded params is refused as stale
    even with no other writer in between. ``after`` is the ``ChangeSpec``
    the undo action's OWN ``execute`` returned -- always the freshest known
    state, because versions only go up -- so it, not the ancient recorded
    params, is the source of truth for what to compare against. A
    genuinely stale redo (another writer touched the row after the undo)
    still compares the invoked action's live row against this refreshed
    value and is still correctly refused.

    Convention-keyed, not per-action: only ``expected_version``/
    ``expected_versions`` params paired with an ``after`` carrying
    ``version``/``versions`` are touched, so actions with no such field
    (create/delete/merge/etc., identified purely by id) pass through
    unchanged.
    """
    if not after or not isinstance(params, dict):
        return params
    refreshed = dict(params)
    current_version = after.get("version")
    if "expected_version" in refreshed and isinstance(current_version, int):
        refreshed["expected_version"] = current_version
    current_versions = after.get("versions")
    if "expected_versions" in refreshed and isinstance(current_versions, dict):
        merged = dict(refreshed["expected_versions"])
        for target_id, version in current_versions.items():
            if target_id in merged:
                merged[target_id] = version
        refreshed["expected_versions"] = merged
    return refreshed


def _audit_is_reversible(audit: ActionAudit) -> bool:
    """Can this audit row be reversed (forward → undo) or redone (inverse → replay)?

    An inverse row (``inverse_of`` set) is always reversible while not yet undone —
    undoing it replays the original forward action. A forward row is reversible iff
    its action is still registered, ``undoable``, and has an ``invert``.
    """
    if audit.undone:
        return False
    if audit.inverse_of is not None:
        return True
    try:
        reg = registry.get(audit.action_name)
    except ActionNotFoundError:
        return False
    return bool(reg.undoable and reg.invert is not None)


@router.get("/audit", response_model=AuditLogResponse)
async def list_audit_log(
    limit: int = 50,
    ids: list[str] | None = Query(default=None, max_length=50, description="Only these audit rows (an undo's step and its new row), 50 at most"),
    agent: Annotated[str | None, Query(description="Only rows this agent session ran (#9433)")] = None,
    since: Annotated[datetime | None, Query(description="Only rows made at or after this time (ISO 8601; no zone means UTC) (#9433)")] = None,
    db: Database = Depends(get_library_database),
    x_fichero_library_path: str = Depends(require_library_path),
) -> AuditLogResponse:
    """Recent action-audit rows, newest first — the UI's undo-stack history.

    With ``ids`` (repeated, 50 at most), only the named rows, each read by its id, newest first; an unknown id matches nothing.

    ``before``/``after`` payloads are deliberately omitted (they can be large and
    are only needed server-side for inversion); this returns the lightweight
    actor/action/target/timestamp/undone shape the undo stack reads.
    """
    limit = max(1, min(limit, 500))
    if ids is not None:
        audits = [a for i in dict.fromkeys(ids) if (a := db.get(ActionAudit, i)) is not None]
    else:
        audits = db.all(ActionAudit)
    if agent is not None:
        audits = [a for a in audits if ((a.device or {}).get("agent")) == agent]
    if since is not None:
        floor = since if since.tzinfo else since.replace(tzinfo=timezone.utc)
        audits = [a for a in audits if (a.created_at if a.created_at.tzinfo else a.created_at.replace(tzinfo=timezone.utc)) >= floor]
    rows = sorted(audits, key=lambda a: a.created_at, reverse=True)[:limit]
    items = [
        AuditLogEntry(
            id=a.id,
            action_name=a.action_name,
            actor=a.actor,
            client=a.client,
            device=getattr(a, "device", None),
            agent=(a.device or {}).get("agent"),
            target_ids=list(a.target_ids),
            created_at=a.created_at.isoformat(),
            undone=a.undone,
            inverse_of=a.inverse_of,
            undoable=_audit_is_reversible(a),
        )
        for a in rows
    ]
    return AuditLogResponse(items=items, count=len(items))


class AuditChainStatus(BaseModel):
    """One audit chain's verification: the walk of its rows, from `verify_audit_chain`."""

    ok: bool
    status: str = Field(description="ok, ok_legacy, tampered, truncated or anchor_missing")
    checked: int = Field(description="Rows walked before the walk ended")
    broken_audit_id: str | None = Field(default=None, description="The first row that does not verify")
    reason: str | None = None
    anchored: bool = Field(description="Whether the chain's recorded head and length were compared")


class AuditVerificationResponse(BaseModel):
    ok: bool = Field(description="Both chains verify")
    library: AuditChainStatus = Field(description="This project's action audit chain")
    app: AuditChainStatus = Field(description="The app's account, invite and session audit chain (#5792)")


def _chain_status(result) -> AuditChainStatus:
    return AuditChainStatus(
        ok=result.ok, status=result.status, checked=result.checked,
        broken_audit_id=result.broken_audit_id, reason=result.reason, anchored=result.anchored,
    )


@router.get("/audit/verify", response_model=AuditVerificationResponse)
async def verify_audit_chains(
    db: Database = Depends(get_library_database),
    x_fichero_library_path: str = Depends(require_library_path),
) -> AuditVerificationResponse:
    """Walk the project's audit chain and the app's account-audit chain and report each."""
    from fichero_server.actions.audit_chain import verify_app_audit_chain, verify_audit_chain

    library, app = await asyncio.gather(
        asyncio.to_thread(verify_audit_chain, db), asyncio.to_thread(verify_app_audit_chain, get_app_db()),
    )
    return AuditVerificationResponse(ok=library.ok and app.ok, library=_chain_status(library), app=_chain_status(app))


class UndoRefusalResponse(BaseModel):
    """Why a step was not taken back (`safety.undo.refusal-loses-nothing`)."""

    detail: str = Field(description="What happened, as a sentence for a person")
    reason: Literal["changed", "already-undone", "gone", "not-undoable"] = Field(
        description=(
            "changed: something later touched the same things (the step stays; try again after "
            "taking that back); already-undone: it was already taken back; gone: it is no longer "
            "in the project's history; not-undoable: this kind of step cannot be taken back"
        )
    )
    audit_id: str | None = Field(default=None, description="The step that refused")


_UNDO_REFUSALS: dict[int | str, dict[str, Any]] = {
    404: {"model": UndoRefusalResponse, "description": "The step is not in the project's history (reason `gone`)."},
    409: {
        "model": UndoRefusalResponse,
        "description": "The step cannot be taken back now (reason `changed`, `already-undone` or `not-undoable`).",
    },
}


class UndoSetRequest(BaseModel):
    audit_ids: list[str] = Field(min_length=1, description="The steps to take back together, all or none")


class UndoSetResponse(BaseModel):
    ok: bool
    audit_ids: list[str] = Field(
        description="The new rows the reversal wrote, newest step's first; taking THESE back as a set is the redo"
    )
    results: list[Any]
    changed_domains: list[str]


def _undo_context(ctx: Any, origin_window: str | None, library_path: str | None) -> ActionContext:
    if isinstance(ctx, ActionContext):
        return ctx
    # Direct unit calls bypass FastAPI dependency injection.
    return ActionContext(actor="system", origin_window=origin_window, library_path=library_path)


def _database_holding(db: Database, audit_ids: list[str]) -> Database:
    """The database the steps live in: the window's library, or the GLOBAL package when none of them is there and all
    of them are in it. App-wide actions (`owner_scope="app"`: the Multi-user switch, the known-library registry) write
    their rows to the global package, and a library window, the CLI or MCP must still take them back
    (`sharing.multiuser-switch-needs-no-library`, review 2026-10-31). A set is never split across two histories."""
    if any(db.get(ActionAudit, audit_id) is not None for audit_id in audit_ids):
        return db
    from fichero_server.api.routes.library.registry import get_global_database  # lazy: routes import each other

    global_db = get_global_database()
    if all(global_db.get(ActionAudit, audit_id) is not None for audit_id in audit_ids):
        return global_db
    return db  # not found anywhere: the library's own "gone" refusal says so


def _undo_set_or_refuse(db: Database, audit_ids: list[str], ctx: ActionContext, request: Request) -> UndoneSet:
    db = _database_holding(db, audit_ids)
    if any((row := db.get(ActionAudit, audit_id)) is not None and row.action_name in SOCKET_ONLY_ACTIONS for audit_id in audit_ids):
        require_socket(request, "only this Mac's own app can change Multi-user")
    try:
        return undo_steps_together(db, audit_ids, ctx)
    except authz.AuthorizationError as exc:
        raise LibraryAccessDeniedError(
            library_access_denial_payload(
                request=request,
                library_path=ctx.library_path or "",
                required="write",
                detail=str(exc),
            )
        ) from exc


@router.post("/audit/{audit_id}/undo", response_model=ActionResultResponse, responses=_UNDO_REFUSALS)
async def undo_action(
    audit_id: str,
    request: Request,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
) -> ActionResultResponse:
    """Take back one step, or redo it when the step is itself a taking-back.

    A set of one (`POST /api/actions/audit/undo`): the inverse and the step's "undone" mark are
    written in one transaction, and the step is refused, changing nothing, when a later step
    still in effect touched the same things. Refusals answer 404 or 409 with a sentence and a
    machine ``reason`` (see ``fichero_server.actions.undo``).
    """
    ctx = _undo_context(ctx, x_fichero_origin_window, x_fichero_library_path)
    done = _undo_set_or_refuse(db, [audit_id], ctx, request)
    return ActionResultResponse(
        ok=True,
        result=done.results[0],
        audit_id=done.audit_ids[0],
        changed_domains=done.changed_domains,
    )


@router.post("/audit/undo", response_model=UndoSetResponse, responses=_UNDO_REFUSALS)
async def undo_set(
    body: UndoSetRequest,
    request: Request,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
) -> UndoSetResponse:
    """Take back a set of steps together, newest first, all or none (`safety.undo.a-set-is-undone-whole`).

    If any one step is refused, nothing is changed and the refusal names that step
    (``audit_id``). The answer lists the new rows; taking those back as a set is the redo.
    """
    ctx = _undo_context(ctx, x_fichero_origin_window, x_fichero_library_path)
    done = _undo_set_or_refuse(db, body.audit_ids, ctx, request)
    return UndoSetResponse(
        ok=True,
        audit_ids=done.audit_ids,
        results=done.results,
        changed_domains=done.changed_domains,
    )


# =============================================================================
# ACL management action (#2024)
# =============================================================================


class AclSetParams(BaseModel):
    user: str = Field(description="Target user id or username")
    role: str | None = Field(default=None, description="owner/editor/viewer")
    target_id: str | None = Field(default=None, description="Folder/file id override")
    effect: str | None = Field(default=None, description="grant/deny override")
    remove: bool = Field(
        default=False,
        description="Revoke: remove the user's whole-library role (fail-closed)",
    )


def _invert_acl_set(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not before or (after and "override" in after):
        return None
    role_before = before.get("role")
    user_id = before.get("user_id")
    if not user_id:
        return None
    if role_before is None:
        return ("acl.set", {"user": user_id, "remove": True})
    return ("acl.set", {"user": user_id, "role": role_before})


@action("acl.set", AclSetParams, domains=["authz"], undoable=True, invert=_invert_acl_set, owner_only=True)
def _acl_set(_db: Database, params: AclSetParams, ctx: ActionContext):
    """Owner-only ACL mutation through the shared registry write path."""
    # Asserted up front, before any lookup, in every branch (role, remove, override).
    authz.require_owner(ctx.actor, ctx.library_path)
    resolved = authz.resolve_user(params.user)
    if resolved is None:
        raise ValueError("unknown user or library")
    library_path = authz.normalize_library_path(ctx.library_path)
    if library_path is None:
        raise ValueError("unknown user or library")
    existing_role = get_app_db().get_library_role(resolved.id, library_path)
    before = {
        "user_id": resolved.id,
        "role": existing_role.role if existing_role is not None else None,
    }
    changes: dict[str, Any] = {"user": params.user}
    target_ids: list[str] = []

    if params.remove:
        # Revoke = drop the whole-library role. Overrides are subtree-scoped and
        # out of scope here; a role-less user is denied by the fail-closed
        # choke point. Owner-gated inside authz.remove_role.
        authz.remove_role(
            actor=ctx.actor,
            library=ctx.library_path,
            user=params.user,
        )
        changes["removed_role"] = True
        return (
            changes,
            ChangeSpec(
                domains=["authz"],
                target_ids=target_ids,
                before=before,
                after=changes,
                emit_type="authz.changed",
            ),
        )

    if params.role is not None:
        role = authz.set_role(
            actor=ctx.actor,
            library=ctx.library_path,
            user=params.user,
            role=params.role,
        )
        changes["role"] = role.model_dump(mode="json")

    if params.target_id is not None or params.effect is not None:
        if not params.target_id or not params.effect:
            raise ValueError("target_id and effect must be provided together")
        override = authz.set_override(
            actor=ctx.actor,
            library=ctx.library_path,
            user=params.user,
            target_id=params.target_id,
            effect=params.effect,
        )
        changes["override"] = override.model_dump(mode="json")
        target_ids.append(params.target_id)

    if params.role is None and params.effect is None:
        raise ValueError("role or override effect is required")

    return (
        changes,
        ChangeSpec(
            domains=["authz"],
            target_ids=target_ids,
            before=before,
            after=changes,
            emit_type="authz.changed",
        ),
    )
