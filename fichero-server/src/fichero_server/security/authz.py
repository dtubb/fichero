"""Per-library ACL authorizer.

Authorization is enforced at shared choke-points:

* ``fichero_server.actions.registry.ActionRegistry.invoke`` for writes.
* ``fichero_server.api.main.get_library_database`` for reads.
* ``fichero_server.api.main.get_library_database_for_write`` for route writes.

All checks are gated behind ``FICHERO_MULTIUSER``. With the flag off, this
module returns allow so existing single-user behavior is unchanged.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from fichero_server.db.app import get_app_db
from fichero_server.db.library_paths import nfc_path
from fichero_server.models.canvas import CanvasItem, CanvasLayout
from fichero_server.models.editorial import EditorialFact
from fichero_server.models.hands import HandAttribution
from fichero_server.models.kg_comments import KgComment
from fichero_server.models.letterforms import LetterformDescription
from fichero_server.models.campaigns import Campaign, CampaignMembership, ReadingCampaigns
from fichero_server.models.hermeneutics import Interpretation
from fichero_server.models.knowledge import (
    Annotation,
    DocumentCitation,
    KnowledgeGraphInclusion,
    LibraryItemLink,
    Note,
    ProjectInclusion,
    ReferenceProvenance,
)
from fichero_server.models.reading_orders import ReadingOrder, ReadingOrderEntry
from fichero_server.models.rights import RightsRecord
from fichero_server.models.readings import ReadingChoice
from fichero_server.models.typed_links import TypedLink
from fichero_server.models import (
    AccountUser,
    AgentNote,
    Artifact,
    ConvertedBoxOrigin,
    ContentRepresentation,
    DocType,
    Document,
    DocumentNote,
    ImageEditChain,
    Rendition,
    Segment,
    SegmentCarry,
    SegmentForwarding,
    SegmentMatch,
    SegmentPass,
    SegmentPassChoice,
    SegmentVersion,
)
from fichero_server.security.multiuser import multiuser_enabled as _multiuser_enabled

logger = logging.getLogger(__name__)

ROLE_OWNER = "owner"
ROLE_EDITOR = "editor"
ROLE_VIEWER = "viewer"
#: A person shared only a folder (or folders) of the project (`sharing.share-sheet-chooses-what`, #5967): the role gives
#: nothing by itself; they reach what the folder grants below name, and nothing beside them.
ROLE_SCOPED = "scoped"
VALID_ROLES = frozenset({ROLE_OWNER, ROLE_EDITOR, ROLE_VIEWER, ROLE_SCOPED})

EFFECT_GRANT = "grant"
EFFECT_DENY = "deny"
#: A folder shared to edit: read AND write on the folder and everything under it (a plain grant reads).
EFFECT_EDIT = "edit"
VALID_EFFECTS = frozenset({EFFECT_GRANT, EFFECT_DENY, EFFECT_EDIT})


#: `AuthorizationError.required` of a refusal that a person, not an agent, must act (#9433): its 403 carries the code below.
REQUIRED_PERSON = "person"


class AuthorizationError(PermissionError):
    """Raised when multi-user ACLs deny an operation.

    `required` (F4, 2026-09-20 review) names WHAT was denied -- "read",
    "write", or "owner" -- so the handler that turns this into a 403 can
    tell the app the truth instead of hard-coding "write" for every raise
    site (this same class is also raised for "read access denied",
    "owner access required" and "cannot revoke your own library role").
    Read from this attribute, never parsed out of the message string.
    """

    def __init__(self, message: str, *, required: str = "write") -> None:
        super().__init__(message)
        self.required = required


class AuthzResolutionError(RuntimeError):
    """A target id's document/ancestor chain could not be resolved (#4917).

    Raised by `_target_ancestor_ids` on any lookup failure -- a broken
    library, a bad path, a dropped connection. `_matching_override_effect`
    treats this as a DENY, never as "no ancestors, no restriction": a
    resolution failure must never be indistinguishable from "nothing to
    restrict".
    """

    def __init__(self, target_id: str) -> None:
        self.target_id = target_id
        super().__init__(f"could not resolve ancestors for target {target_id!r}")


@dataclass(frozen=True)
class ResolvedUser:
    id: str
    username: str


def multiuser_enabled() -> bool:
    """Return True when per-user authentication/authorization is enabled."""
    return _multiuser_enabled()


def normalize_library_path(library: str | Path | None) -> str | None:
    """Normalize a library path for ACL key comparisons."""
    if library is None:
        return None
    return str(Path(nfc_path(library)).expanduser().resolve())


def resolve_user(user: Any) -> ResolvedUser | None:
    """Resolve an AccountUser, user id, or username to a stable user id."""
    if user is None:
        return None
    if isinstance(user, AccountUser):
        if not user.active:
            return None
        return ResolvedUser(id=user.id, username=user.username)

    raw = str(user).strip()
    if not raw or raw == "system":
        return None

    app_db = get_app_db()
    row = app_db.get_user(raw)
    if row is None:
        row = app_db.get_user_by_username(raw)
    if row is None or not row.active:
        return None
    return ResolvedUser(id=row.id, username=row.username)


#: The routes a `scoped` person (shared a folder, not the project) may call with NO target id: each one filters its rows
#: through `readable_rows` / `readable_documents`. Any other library-level read is REFUSED for them, so a new route is
#: closed until it is listed here (`sharing.share-sheet-chooses-what`, #5967, review 704). "module:function". A test walks
#: the route table: every entry is a real route whose source filters, and no unlisted route lets a scoped person through.
SCOPED_LIBRARY_READ_ROUTES: frozenset[str] = frozenset({
    "fichero_server.api.routes.check:list_verdicts",
    "fichero_server.api.routes.find_documents:list_find_documents_scores",
    "fichero_server.api.routes.training:preview_training_set",
    "fichero_server.api.routes.citation.rendering:export_bibtex",
    "fichero_server.api.routes.document.dataset:dataset_query",  # no id in the path: its body names the folder, `read_check` walks it (#6320)
    "fichero_server.api.routes.document.documents:list_documents",
    "fichero_server.api.routes.document.documents:list_roots",
    "fichero_server.api.routes.document.documents:list_workspaces",
    "fichero_server.api.routes.document.documents:list_deleted_documents",
    "fichero_server.api.routes.document.documents:get_run_history",
    "fichero_server.api.routes.document.signs:list_sign_instances",
    "fichero_server.api.routes.document.hands:everything_in_a_hand",
    "fichero_server.api.routes.document.segments:list_segments_in_scope",
    "fichero_server.api.routes.document.reading_orders:flows_onto_page",
    "fichero_server.api.routes.system.bookmarks:list_bookmarks",
})


def is_scoped(user: Any, library: str | Path | None) -> bool:
    """Whether ``user`` holds only the `scoped` role on the library (shared a folder of it, not the project)."""
    if not multiuser_enabled():
        return False
    resolved = resolve_user(user)
    library_path = normalize_library_path(library)
    if resolved is None or library_path is None:
        return False
    role = get_app_db().get_library_role(resolved.id, library_path)
    return role is not None and role.role == ROLE_SCOPED


def assert_can_read(user: Any, library: str | Path | None, target_id: str | None = None) -> None:
    if not can_read(user, library, target_id):
        raise AuthorizationError("read access denied", required="read")


def assert_can_write(user: Any, library: str | Path | None, target_id: str | None = None) -> None:
    if not can_write(user, library, target_id):
        raise AuthorizationError("write access denied", required="write")


def assert_can_read_every(user: Any, library: str | Path | None, page_ids: Any, *, bootstrap: bool) -> None:
    """Refuse a job whose pages include one this caller may not read: the pages a training set, a
    check or an evaluation EXPANDS its scope to. The action layer checks the ids the request names; a
    folder it may read can still hold a page denied on its own, which the job would read or send.
    Fail closed: the whole job is refused, never quietly run on fewer pages. The owner (bootstrap)
    reads everything, and with multi-user off `can_read` answers before any lookup."""
    if bootstrap:
        return
    for page_id in page_ids:
        assert_can_read(user, library, page_id)


def page_walk_needed(user: Any, library: str | Path | None, *, write: bool = False) -> bool:
    """Whether a check of every page under a named folder can refuse anyone this caller: a per-page answer differs from the
    answer for the named id only through a per-person override, a restricting rights record, or a folder-scoped or
    read-only role. An owner, an editor (or a viewer reading) with none of those has nothing to find, so the walk (one
    lookup per page, 1.6 ms each: 11 s at 5,000 pages) is skipped. Anything unclear: walk."""
    if not multiuser_enabled():
        return False
    resolved = resolve_user(user)
    library_path = normalize_library_path(library)
    if resolved is None or library_path is None:
        return True
    app_db = get_app_db()
    role = app_db.get_library_role(resolved.id, library_path)
    if role is None or role.role not in (ROLE_OWNER, ROLE_EDITOR, ROLE_VIEWER) or (write and role.role == ROLE_VIEWER):
        return True
    if app_db.list_library_acl_overrides(resolved.id, library_path):
        return True
    try:
        from fichero_server.db.manager import db_manager

        return any(r.withdrawn_at is None for r in db_manager.get_database(library_path).query(RightsRecord, restricted=True))
    except Exception:  # fail closed: a lookup error walks
        return True


def is_library_owner(user: Any, library: str | Path | None) -> bool:
    """The owner of the library with no override of their own: the counts and graph views never turn off for them because someone
    restricted a page (the page itself stays theirs only if a rights record names them; #6325 review 6 item 6)."""
    resolved = resolve_user(user)
    library_path = normalize_library_path(library)
    if not multiuser_enabled() or resolved is None or library_path is None:
        return False
    app_db = get_app_db()
    role = app_db.get_library_role(resolved.id, library_path)
    return role is not None and role.role == ROLE_OWNER and not app_db.list_library_acl_overrides(resolved.id, library_path)


def reads_every_gated_page(user: Any, library: str | Path | None) -> bool:
    """Whether this caller's read answer is the same for every page: a project role with no override of their own, and every
    restricting rights record either names them or sits on a page they may read. The owner and a named reader pass (O1, #6320);
    a person with a deny, a folder-scoped role or an unnamed restricted page does not. Anything unclear: False."""
    if not multiuser_enabled():
        return True
    resolved = resolve_user(user)
    library_path = normalize_library_path(library)
    if resolved is None or library_path is None:
        return False
    app_db = get_app_db()
    role = app_db.get_library_role(resolved.id, library_path)
    if role is None or role.role not in (ROLE_OWNER, ROLE_EDITOR, ROLE_VIEWER) or app_db.list_library_acl_overrides(resolved.id, library_path):
        return False
    try:
        from fichero_server.db.manager import db_manager

        restricting = [r for r in db_manager.get_database(library_path).query(RightsRecord, restricted=True) if r.withdrawn_at is None]
    except Exception:  # fail closed
        return False
    return all(resolved.id in (r.readers or []) or (r.target_kind != "library" and can_read(user, library, r.target_id)) for r in restricting)


def can_read(user: Any, library: str | Path | None, target_id: str | None = None) -> bool:
    """Return whether ``user`` may read a library or target subtree."""
    return _allowed(user, library, target_id, write=False)


def can_write(user: Any, library: str | Path | None, target_id: str | None = None) -> bool:
    """Return whether ``user`` may mutate a library or target subtree."""
    return _allowed(user, library, target_id, write=True)


def require_owner(user: Any, library: str | Path | None) -> ResolvedUser:
    """Resolve and require owner role for ACL management actions."""
    resolved = resolve_user(user)
    library_path = normalize_library_path(library)
    if resolved is None or library_path is None:
        raise AuthorizationError("owner access required", required="owner")
    role = get_app_db().get_library_role(resolved.id, library_path)
    if role is None or role.role != ROLE_OWNER:
        raise AuthorizationError("owner access required", required="owner")
    return resolved


def require_app_owner(user: Any) -> ResolvedUser:
    """Require that the person is an owner of the app (an app-wide setting, not one library's)."""
    resolved = resolve_user(user)
    row = get_app_db().get_user(resolved.id) if resolved else None
    if row is None or not row.is_owner:
        raise AuthorizationError("owner access required", required="owner")
    return resolved


def set_role(*, actor: Any, library: str | Path | None, user: str, role: str):
    """Owner-only role grant/update helper used by the registry action.

    An owner cannot lower their OWN role, for the reason `remove_role` gives:
    the sole owner would leave the library with no owner. A second owner can.
    """
    role = role.strip().lower()
    if role not in VALID_ROLES:
        raise ValueError(f"invalid library role: {role}")

    resolved_actor = require_owner(actor, library)
    library_path = normalize_library_path(library)
    target_user = resolve_user(user)
    if target_user is None or library_path is None:
        raise ValueError("unknown user or library")
    if target_user.id == resolved_actor.id and role != ROLE_OWNER:
        raise AuthorizationError("cannot lower your own library role", required="owner")
    return get_app_db().set_library_role(
        user_id=target_user.id,
        library_path=library_path,
        role=role,
    )


def remove_role(*, actor: Any, library: str | Path | None, user: str) -> None:
    """Owner-only revoke: delete a user's whole-library role (fail-closed).

    An owner cannot revoke their OWN role — that would let the sole owner lock
    themselves (and everyone) out of a library only they administer. A second
    owner can still remove the first, so a library always keeps at least one.
    """
    resolved_actor = require_owner(actor, library)
    library_path = normalize_library_path(library)
    target_user = resolve_user(user)
    if target_user is None or library_path is None:
        raise ValueError("unknown user or library")
    if target_user.id == resolved_actor.id:
        raise AuthorizationError("cannot revoke your own library role", required="owner")
    get_app_db().delete_library_role(target_user.id, library_path)


def set_override(
    *,
    actor: Any,
    library: str | Path | None,
    user: str,
    target_id: str,
    effect: str,
):
    """Owner-only grant/deny override helper used by the registry action."""
    effect = effect.strip().lower()
    if effect not in VALID_EFFECTS:
        raise ValueError(f"invalid ACL override effect: {effect}")

    require_owner(actor, library)
    library_path = normalize_library_path(library)
    target_user = resolve_user(user)
    if target_user is None or library_path is None or not target_id:
        raise ValueError("unknown user, library, or target")
    return get_app_db().set_library_acl_override(
        user_id=target_user.id,
        library_path=library_path,
        target_id=target_id,
        effect=effect,
    )


#: What the owner lets an agent do in a library (`multiuser.agent-limited-per-library`, #9433): stored in the access override
#: table as a row whose target is `agent:<label>` and whose effect is the limit. `none` answers 404 (`required="hidden"`).
AGENT_LIMITS = ("none", "read", "propose", "write")
AGENT_LIMIT_DEFAULT = "propose"
AGENT_TARGET_PREFIX = "agent:"


def set_agent_limit(*, actor: Any, library: str | Path | None, agent: str, limit: str):
    """Owner-only: limit the agent with this label in this library."""
    if limit not in AGENT_LIMITS:
        raise ValueError(f"invalid agent limit: {limit}")
    owner = require_owner(actor, library)
    library_path = normalize_library_path(library)
    if not agent:
        raise ValueError("an agent limit names the agent")
    return get_app_db().set_library_acl_override(
        user_id=owner.id, library_path=library_path, target_id=AGENT_TARGET_PREFIX + agent, effect=limit)


def assert_agent_limit(user: Any, library: str | Path | None, agent: str | None, *, write: bool) -> None:
    """Refuse an agent session what the owner's limit for it in this library does not allow."""
    if not agent or not multiuser_enabled():
        return
    if resolve_user(user) is None:
        return
    library_path = normalize_library_path(library)
    if library_path is None:
        return
    # The limit is the owner's, whoever the agent session acts as: read it from the library's owners' rows, the most
    # restrictive one when several owners set one.
    app_db = get_app_db()
    rows = [
        app_db.get_library_acl_override(role.user_id, library_path, AGENT_TARGET_PREFIX + agent)
        for role in app_db.list_library_roles(library_path)
        if role.role == ROLE_OWNER
    ]
    limits = [row.effect for row in rows if row and row.effect in AGENT_LIMITS]
    limit = min(limits, key=AGENT_LIMITS.index) if limits else AGENT_LIMIT_DEFAULT
    if limit == "none":
        raise AuthorizationError("not found", required="hidden")
    if write and limit == "read":
        raise AuthorizationError("write access denied", required="write")


def folder_of_library(library_path: str, folder_id: str) -> None:
    """Refuse, in words, a target that is not a folder of this project."""
    from fichero_server.db.manager import db_manager

    folder = db_manager.get_database(library_path).get(Document, folder_id)
    if folder is None or getattr(folder, "doc_type", None) != DocType.folder:
        raise ValueError("choose a folder of this project to share")


def apply_folder_grant(*, library_path: str, user_id: str, folder_id: str, role: str) -> str:
    """Write a folder grant: (person, project, folder, role). The caller has checked that the one granting is the project's
    owner (`grant_folder` at once, an invitation at its mint). A person who holds no role on the project becomes a `scoped`
    member of it; one who already holds a project role keeps it (a viewer shared a folder to edit may write there).
    Returns the effect given: `grant` (read) or `edit`."""
    role = role.strip().lower()
    if role not in (ROLE_VIEWER, ROLE_EDITOR):
        raise ValueError(f"a folder is shared to view or to edit, not as {role!r}")
    folder_of_library(library_path, folder_id)
    app_db = get_app_db()
    if app_db.get_library_role(user_id, library_path) is None:
        app_db.set_library_role(user_id=user_id, library_path=library_path, role=ROLE_SCOPED)
    effect = EFFECT_EDIT if role == ROLE_EDITOR else EFFECT_GRANT
    app_db.set_library_acl_override(user_id=user_id, library_path=library_path, target_id=folder_id, effect=effect)
    return effect


def grant_folder(*, actor: Any, library: str | Path | None, user: str, folder_id: str, role: str) -> str:
    """Owner-only: share one FOLDER of the project with a person (`sharing.share-sheet-chooses-what`, #5967): the person
    reaches the folder and everything under it, nothing beside it."""
    require_owner(actor, library)
    library_path = normalize_library_path(library)
    target_user = resolve_user(user)
    if target_user is None or library_path is None:
        raise ValueError("unknown user or library")
    return apply_folder_grant(library_path=library_path, user_id=target_user.id, folder_id=folder_id, role=role)


def ensure_owner_role(user: Any, library: str | Path | None) -> bool:
    """Bootstrap a library's first owner.

    The creator/adopter becomes owner only when multi-user mode is enabled,
    there is a resolved authenticated user, and the library has no role rows.
    Returns True when a new owner row was written.
    """
    if not multiuser_enabled():
        return False
    resolved = resolve_user(user)
    library_path = normalize_library_path(library)
    if resolved is None or library_path is None:
        return False

    app_db = get_app_db()
    if app_db.list_library_roles(library_path):
        return False
    app_db.set_library_role(
        user_id=resolved.id,
        library_path=library_path,
        role=ROLE_OWNER,
    )
    # An owner account owns every library on this Mac (#5755), not only the one that opened it.
    for owner_id in app_db.owner_user_ids():
        if app_db.get_library_role(owner_id, library_path) is None:
            app_db.set_library_role(user_id=owner_id, library_path=library_path, role=ROLE_OWNER)
    return True


def target_ids_from_params(params: Any) -> list[str]:
    """Best-effort target id extraction for registry-level write checks."""
    if params is None:
        return []
    data = params.model_dump(mode="python") if hasattr(params, "model_dump") else params
    if not isinstance(data, dict):
        return []
    target_ids: list[str] = []
    _collect_target_ids(data, target_ids, depth=0)
    return target_ids


#: How deep the write check looks. An anchor's `refines` chain is the deepest real nesting (five
#: levels under `update.anchor` on `annotation.update`); past this a structure is not a target.
_MAX_TARGET_DEPTH = 8

#: Lists of ids whose key does not end in `_ids`: `document.copy_into_project`'s `ids`, `document.transfer`'s `items` (#6325, H7).
_ID_LIST_KEYS = frozenset({"ids", "items"})


def _collect_target_ids(data: dict, target_ids: list[str], *, depth: int) -> None:
    """Every `*_id` / `*_ids` in `data`, at ANY depth: nested objects and lists of objects alike.

    **Access control (#5135).** A write's targets are not only its top-level ids. A BULK action
    carries them in a list (`segment.update_many`'s `updates[].segment_id`); a shaped action
    carries them in a nested OBJECT (`segment.create`'s `anchor.document_id`,
    `representation.create`'s `source_anchor.refines.document_id`, `annotation.update`'s
    `update.anchor.document_id`). Read at the top level only, those were never resolved to their
    documents, so a person denied a document could write into it by naming it one level down.
    Every id at every depth is now a target, and `ActionRegistry.invoke` checks them all BEFORE
    the action runs: one id the caller may not write refuses the whole write, and nothing is
    written. An id that names no document (a workflow node, a Wikidata property) matches no
    override and costs one lookup, and only when the library is multi-user.
    """
    if depth > _MAX_TARGET_DEPTH:
        return
    for key, value in data.items():
        if key == "id" or key.endswith("_id"):
            _append_target_id(target_ids, value)
        elif key.endswith("_ids") or key in _ID_LIST_KEYS:
            _append_target_ids(target_ids, value)  # a list of strings; a list of objects (`items`) is walked below
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        _collect_target_ids(item, target_ids, depth=depth + 1)
        elif isinstance(value, dict):
            _collect_target_ids(value, target_ids, depth=depth + 1)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    _collect_target_ids(item, target_ids, depth=depth + 1)


def target_id_from_request(request: Any) -> str | None:
    """Best-effort target id extraction for read dependency checks."""
    for source in (getattr(request, "path_params", {}) or {}, getattr(request, "query_params", {}) or {}):
        for key, value in source.items():
            if key == "id" or key.endswith("_id"):
                target_ids: list[str] = []
                _append_target_id(target_ids, value)
                if target_ids:
                    return target_ids[0]
    return None


def target_ids_from_request(request: Any) -> list[str]:
    """EVERY single id a request names in its path or query -- `id` or `*_id` -- in order (#5180).

    The read and write dependencies check each one. Checking only the first let a request name an
    id it may read FIRST and then one it may not: `?document_id=<allowed>&segment_id=<denied>`
    answered the denied segment. A `*_ids` LIST is not here: a list route filters its scope itself
    and says how many it withheld (`readable_documents`, #5135) instead of refusing the whole list.
    """
    target_ids: list[str] = []
    path_params = getattr(request, "path_params", {}) or {}
    query_params = getattr(request, "query_params", None)
    pairs = list(path_params.items())
    if query_params is not None:
        declared = _declared_query_names(request)  # a query name the route does not declare is no target: it is a decoy (#6325, H5)
        pairs += [(k, v) for k, v in (query_params.multi_items() if hasattr(query_params, "multi_items") else query_params.items())
                  if declared is None or k in declared]
    for key, value in pairs:
        if key == "id" or key.endswith("_id"):
            _append_target_id(target_ids, value)
    return target_ids


def _declared_query_names(request: Any) -> set[str] | None:
    """The query parameters the matched route (and its dependencies) declare; None when no route is matched yet (every name counts)."""
    dependant = getattr(getattr(request, "scope", {}).get("route"), "dependant", None)
    if dependant is None:
        return None
    names: set[str] = set()
    stack = [dependant]
    while stack:
        node = stack.pop()
        names.update(q.alias for q in node.query_params)
        stack.extend(node.dependencies)
    return names


def _append_target_id(target_ids: list[str], value: Any) -> None:
    if isinstance(value, str) and value and value not in target_ids:
        target_ids.append(value)


def _append_target_ids(target_ids: list[str], value: Any) -> None:
    if isinstance(value, list):
        for item in value:
            _append_target_id(target_ids, item)


def _allowed(
    user: Any,
    library: str | Path | None,
    target_id: str | None,
    *,
    write: bool,
) -> bool:
    if not multiuser_enabled():
        return True

    resolved = resolve_user(user)
    library_path = normalize_library_path(library)
    if resolved is None or library_path is None:
        return False

    app_db = get_app_db()
    role = app_db.get_library_role(resolved.id, library_path)
    if role is None:
        return False

    if role.role == ROLE_OWNER:
        base_allowed = True
    elif role.role == ROLE_EDITOR:
        base_allowed = True
    elif role.role == ROLE_VIEWER:
        base_allowed = not write
    elif role.role == ROLE_SCOPED:
        # Shared a folder, not the project: the library itself may be opened to read (every list is filtered to what they
        # may open), nothing is written at library level, and a target is reached only through a folder grant on it or
        # on a folder above it (`sharing.share-sheet-chooses-what`, #5967). Not shared = refused.
        base_allowed = (not write) if not target_id else False
    else:
        return False

    effect = _matching_override_effect(resolved.id, library_path, target_id)
    if effect == EFFECT_DENY:
        return False
    if effect == EFFECT_EDIT:
        allowed = True  # shared to edit: reads and writes on the folder and everything under it
    elif effect == EFFECT_GRANT:
        allowed = (base_allowed if write else True)
    else:
        allowed = base_allowed
    return allowed and not _rights_refuse(resolved.id, library_path, target_id)


def _rights_refuse(user_id: str, library_path: str, target_id: str | None) -> bool:
    """ACCESS CONTROL, `source.rights.one-check` (slice 14, #4953): a rights record that RESTRICTS
    its target refuses every account it does not name -- owner and editor included (ruled
    2026-09-20) -- for reads and writes alike, on the target and everything under it.

    Records pass downward and only tighten (`models/rights.py`), so the records that apply are
    those on the library and on the target and each of its document ancestors, and an account
    must be named by EVERY restricting one among them: the intersection, as `combine` computes it.

    The cheap question first, as for overrides (#4917): a library with no live restricting record
    -- every real library today -- costs one query and behaves exactly as before. Fails CLOSED: a
    lookup error refuses rather than reading as "no restriction".
    """
    from fichero_server.db.manager import db_manager

    try:
        db = db_manager.get_database(library_path)
        restricting = [r for r in db.query(RightsRecord, restricted=True) if r.withdrawn_at is None]
        if not restricting:
            return False
        applies = {"library"}  # `rights.LIBRARY_TARGET`
        if target_id:
            applies.update(_target_ancestor_ids(library_path, target_id) or [target_id])
    except Exception as exc:  # AuthzResolutionError included: fail closed
        logger.warning("authz: rights lookup failed for %r in %r, refusing: %s", target_id, library_path, exc)
        return True
    return any(user_id not in r.readers for r in restricting if r.target_id in applies)



def _matching_override_effect(
    user_id: str, library_path: str, target_id: str | None
) -> str | None:
    if not target_id:
        return None

    # Ruling 1 (cost, #4917): the cheap question first. No override at all
    # for this user/library means none can possibly match, so resolving
    # ancestors -- up to 7 indexed `db.get` calls for a non-document id --
    # would be pure waste on EVERY audited write's EVERY target id,
    # including claim/entity/note ids that will never resolve to anything.
    # Only load overrides here (never inside the resolver, which stays
    # pure ancestor-lookup); resolve ONLY once we know an override exists
    # to check against.
    overrides = get_app_db().list_library_acl_overrides(user_id, library_path)
    if not overrides:
        return None
    by_target = {override.target_id: override.effect for override in overrides}

    try:
        target_and_ancestors = _target_ancestor_ids(library_path, target_id)
    except AuthzResolutionError:
        # Fail CLOSED (#4917): a lookup error is a real problem, not "no
        # restriction applies" -- deny outright rather than let a broken
        # resolution silently behave like an unrestricted target.
        logger.warning("authz: treating unresolvable target %r as denied", target_id)
        return EFFECT_DENY
    if not target_and_ancestors:
        target_and_ancestors = [target_id]

    for candidate in target_and_ancestors:
        effect = by_target.get(candidate)
        if effect in VALID_EFFECTS:
            return effect
    return None


#: (model, how to reach the document id it belongs to) -- an ORDERED
#: table, not a chain of ifs, so a later slice can extend it (#4917).
#: Each resolver takes `(db, row)` so a kind that names something else
#: (a `SegmentCarry` names a match, not a document, directly) can do one
#: more indexed get. Checked only when `target_id` is not itself a
#: `Document` -- one indexed `db.get` per kind, in order, until one hits;
#: never a scan.
_DOCUMENT_ID_RESOLVERS: tuple[tuple[type, Callable[[Any, Any], "str | None"]], ...] = (
    (Artifact, lambda db, row: row.document_id),
    (Segment, lambda db, row: row.document_id),
    (SegmentPass, lambda db, row: row.document_id),
    (SegmentMatch, lambda db, row: row.document_id),
    (SegmentVersion, lambda db, row: row.document_id),
    (SegmentForwarding, lambda db, row: row.document_id),
    # Where a converted box was (#5066): of one document, like the segment it is keyed by.
    (ConvertedBoxOrigin, lambda db, row: row.document_id),
    (SegmentCarry, lambda db, row: _document_id_of_segment_match(db, row.match_id)),
    # A record hung on a SEGMENT belongs to that segment's document: an editorial fact (#4935) and a
    # hand attribution. Without these, a `fact_id` / `attribution_id` resolved "itself only" and a
    # person denied the page could withdraw its facts or attributions by naming them.
    (EditorialFact, lambda db, row: _document_id_of_segment(db, row.segment_id)),
    (HandAttribution, lambda db, row: _document_id_of_segment(db, row.segment_id)),
    (LetterformDescription, lambda db, row: _document_id_of_segment(db, row.segment_id)),
    # Campaigns of writing (#4935): a campaign is of a document; a membership hangs on a segment; which
    # campaigns a reading takes in hangs on the reading, which (like every reading) is of a document --
    # so a `representation_id` alone (reading.take_in, and the older reading actions that name only
    # it) resolves to its document too, instead of "itself only".
    (Campaign, lambda db, row: row.document_id),
    (CampaignMembership, lambda db, row: _document_id_of_segment(db, row.segment_id)),
    (ReadingCampaigns, lambda db, row: _document_id_of_representation(db, row.representation_id)),
    # #5177: every other kind that belongs to ONE document, found by the guard
    # (`tests/unit/security/test_every_id_param_reaches_its_document.py`). Without these a
    # `representation_id`, `order_id`, `entry_id`, `choice_id`, `annotation_id`, `note_id`,
    # `link_id` ... was checked as itself only, and a deny on the page never reached it.
    (ContentRepresentation, lambda db, row: row.document_id),
    (ReadingOrder, lambda db, row: row.document_id),
    (ReadingOrderEntry, lambda db, row: _document_id_of_order(db, row.order_id)),
    (ReadingChoice, lambda db, row: row.document_id),
    (SegmentPassChoice, lambda db, row: row.document_id),
    (Rendition, lambda db, row: row.document_id),
    (DocumentNote, lambda db, row: row.document_id),
    (AgentNote, lambda db, row: row.source_anchor.page_id or row.source_anchor.document_id or NO_DOCUMENT),
    (ImageEditChain, lambda db, row: row.document_id),
    (ReferenceProvenance, lambda db, row: row.document_id),
    (DocumentCitation, lambda db, row: row.source_document_id),
    # Records that MAY be anchored to a document (or a folder, itself a Document row) and may
    # instead be library-level: `NO_DOCUMENT` says the second, which is "itself only" -- never
    # the fail-closed "a kind matched and its document is unknown".
    (Annotation, lambda db, row: row.document_id or row.page_id or row.folder_id or NO_DOCUMENT),
    (Interpretation, lambda db, row: row.document_id or NO_DOCUMENT),
    (Note, lambda db, row: row.page_id or row.folder_id or NO_DOCUMENT),
    (CanvasItem, lambda db, row: row.folder_id),
    (CanvasLayout, lambda db, row: row.folder_id),
    # A link between two things belongs to the documents of its ends: the FROM end's, else the
    # TO end's; a link between library-level things is library-level.
    (TypedLink, lambda db, row: _owning_document(db, row.from_id) or _owning_document(db, row.to_id) or NO_DOCUMENT),
    (LibraryItemLink, lambda db, row: _owning_document(db, row.target_id) or NO_DOCUMENT),
    (ProjectInclusion, lambda db, row: _owning_document(db, row.target_id) or NO_DOCUMENT),
    # A rights record (archive's semantics, #5177): on the library -> no document; on a segment ->
    # the segment's page; otherwise its target IS the document.
    (RightsRecord, lambda db, row: NO_DOCUMENT if row.target_kind == "library"
        else _document_id_of_segment(db, row.target_id) if row.target_kind == "segment" else row.target_id),
    # Declared with #5178; including a document in the knowledge graph is a fact about that document.
    (KnowledgeGraphInclusion, lambda db, row: _owning_document(db, row.target_id) or NO_DOCUMENT),
    # A comment (#4643) on a segment -> the segment's page; on a source -> that document; on a claim or an
    # entity -> no document (library-level, like the node it is on).
    (KgComment, lambda db, row: _document_id_of_segment(db, row.anchor_id) if row.anchor_kind == "segment"
        else row.anchor_id if row.anchor_kind == "source" else NO_DOCUMENT),
)

#: A resolver's answer for a row that belongs to NO document (a library-level annotation or note,
#: a link between two entities): checked as itself only, like an id of no known kind.
NO_DOCUMENT = "\x00library"


def _document_id_of_order(db: Any, order_id: str) -> "str | None":
    order = db.get(ReadingOrder, order_id)
    return order.document_id if order is not None else None


def _owning_document(db: Any, target_id: str | None, _depth: int = 0) -> "str | None":
    """The document `target_id` is, or belongs to; None when it is neither (an entity, a claim)."""
    if not target_id or _depth > 3:
        return None
    if db.get(Document, target_id) is not None:
        return target_id
    for model, get_document_id in _DOCUMENT_ID_RESOLVERS:
        if model in (TypedLink, LibraryItemLink, ProjectInclusion, KnowledgeGraphInclusion):
            continue  # a link's end is never another link: no chains to follow
        row = db.get(model, target_id)
        if row is not None:
            document_id = get_document_id(db, row)
            return None if document_id == NO_DOCUMENT else document_id
    return None


def _document_id_of_segment_match(db: Any, match_id: str) -> str | None:
    match = db.get(SegmentMatch, match_id)
    return match.document_id if match else None


def _document_id_of_representation(db: Any, representation_id: str) -> "str | None":
    reading = db.get(ContentRepresentation, representation_id)
    return reading.document_id if reading is not None else None


def _document_id_of_segment(db: Any, segment_id: str) -> "str | None":
    segment = db.get(Segment, segment_id)
    return segment.document_id if segment is not None else None


def _resolve_owning_document_id(db: Any, target_id: str) -> str | None:
    """The document id `target_id` belongs to, per `_DOCUMENT_ID_RESOLVERS`,
    or `None` when it matches NONE of the known kinds (kept as "itself
    only" by the caller -- today's honest behaviour for anything outside
    the segment domain, e.g. a claim or entity id).

    Raises `AuthzResolutionError` (F1, 2026-09-20 review) when a kind DOES
    match but its owning document cannot be established -- an
    empty/missing `document_id` on the row (a `SegmentCarry` whose match
    was deleted; any row with a blank `document_id`), or a `document_id`
    that names no `Document` row. This distinction matters: "no kind
    matched" is honestly nothing to resolve, but "a kind matched, document
    unknown" is the EXACT silent-unrestricted shape this fix exists to
    remove (a row found, "itself only" returned, no override on the
    document -- or folder -- ever able to match) -- it must deny, never
    fall through the same way.
    """
    for model, get_document_id in _DOCUMENT_ID_RESOLVERS:
        row = db.get(model, target_id)
        if row is None:
            continue
        document_id = get_document_id(db, row)
        if document_id == NO_DOCUMENT:
            return None
        if not document_id or db.get(Document, document_id) is None:
            raise AuthzResolutionError(target_id)
        return document_id
    return None


def _target_ancestor_ids(library_path: str, target_id: str) -> list[str]:
    """Target id, then every document ancestor up to the root (#4917).

    Resolves an id that BELONGS TO a document -- an artifact, a segment, a
    segment pass, a match, a version, a forwarding note, a carry -- to its
    owning document FIRST (`_resolve_owning_document_id`), then walks
    `Document.parent_id` exactly as before. A grant/deny placed on the
    document (or a folder above it) therefore reaches every one of these
    child kinds, not just a literal document id -- `ActionRegistry.invoke`
    checks each segment/pass id named by an action's params AS ITS OWN
    target, so this is the ONE place that connection has to exist.

    An id that matches nothing known is "itself only" -- unchanged
    behaviour for ids outside the segment domain.

    FAILS CLOSED: any lookup error raises `AuthzResolutionError`, which
    `_matching_override_effect` treats as a deny -- never silently
    "no ancestors, no restriction" (the exact shape of the bug this
    replaces).
    """
    from fichero_server.db.manager import db_manager

    try:
        db = db_manager.get_database(library_path)
        doc = db.get(Document, target_id)
        ids: list[str] = []
        if doc is None:
            document_id = _resolve_owning_document_id(db, target_id)
            if document_id is None:
                return [target_id]
            ids.append(target_id)
            doc = db.get(Document, document_id)
        seen: set[str] = set(ids)
        while doc is not None and doc.id not in seen:
            ids.append(doc.id)
            seen.add(doc.id)
            parent_id = doc.parent_id
            doc = db.get(Document, parent_id) if parent_id else None
        return ids
    except AuthzResolutionError:
        # Already the right shape (raised by `_resolve_owning_document_id`
        # itself, F1) -- re-raise as-is rather than wrapping it a second
        # time under the generic handler below.
        raise
    except Exception as exc:
        logger.warning(
            "authz: ancestor resolution failed for target %r in %r: %s",
            target_id, library_path, exc,
        )
        raise AuthzResolutionError(target_id) from exc
