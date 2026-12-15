"""Entity merge/split with audit trail + semantic entity search.

Ported from the deprecated ``/api/knowledge-graph/entities/{merge,split,audit,semantic}``
endpoints. Lives under ``/api/kg/entity-curation``. The history the Swift curation UI
shows ("Davidson absorbed 3 aliases") is read from the actions' ``ActionAudit`` rows by
``knowledge.merge_history``.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from fichero_server.core.timeutil import utc_now
from typing import TYPE_CHECKING, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from fichero_server.api.library_header import require_library_path
from fichero_server.api.auth import action_context, request_actor
from fichero_server.api.routes.auth.accounts import _require_owner_or_bootstrap
from fichero_server.api.main import whole_library_reader_only, get_library_database, get_library_database_for_write
from fichero_server.db import Database
from fichero_server.db.manager import db_manager
from fichero_server.db.embeddings import KG_ENTITY_EMBEDDINGS_TABLE
from fichero_server.models.knowledge import (
    EntityMergeAudit,
    EntityMergeOperationType,
    EntityCurationState,
    EntityType,
    AuthoritySnapshot,
    LibrarySetting,
    KnowledgeEntity,
    KnowledgeClaim,
)
from fichero_server.models import EntityAuditListResponse, KGGraphListResponse
from fichero_server.core.off_loop import off_loop
from fichero_server.workflows.tools._entity_run_index import save_indexed

if TYPE_CHECKING:
    from fichero_server.knowledge.dedupe import EntityMergeGroup

router = APIRouter(dependencies=[Depends(whole_library_reader_only)], prefix="/kg/entity-curation")
kg_entities_router = APIRouter(dependencies=[Depends(whole_library_reader_only)], prefix="/kg/entities", tags=["knowledge-graph"])



class EntityMergeRequest(BaseModel):
    absorbing_entity_id: str = Field(
        description="Entity that absorbs the others (survivor)"
    )
    absorbed_entity_ids: list[str] = Field(
        description="Entities merged into the absorber"
    )
    merged_aliases: list[str] = Field(default_factory=list)
    merged_description: str | None = None


class EntitySplitRequest(BaseModel):
    primary_entity_id: str
    split_off_entity_ids: list[str]
    aliases_to_move: list[str] = Field(default_factory=list)


class EntityAuditResponse(BaseModel):
    id: str
    operation_type: EntityMergeOperationType
    source_entity_ids: list[str]
    target_entity_id: str
    alias_changes: dict
    reversal_id: str | None
    created_by: str
    created_at: datetime


class EmbedEntitiesResponse(BaseModel):
    embedded: int
    table: str


class BatchEntityCurationRequest(BaseModel):
    entity_ids: list[str] = Field(min_length=1, description="Entity IDs to update.")
    curation_state: EntityCurationState = Field(
        description="New curation state for every listed entity."
    )


class BatchEntityCurationResponse(BaseModel):
    updated: int
    entity_ids: list[str] = Field(
        default_factory=list, description="Entity IDs whose state actually changed."
    )


class _EmbedEntityRequest(BaseModel):
    entity_ids: list[str] | None = None


class ExternalAuthoritySettings(BaseModel):
    external_authority_enabled: bool = False


class AuthorityRefreshRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    limit: int = Field(default=10, ge=1, le=20)
    authorities: list[Literal["wikidata", "viaf", "loc", "wikipedia"]] = Field(
        default_factory=lambda: ["wikidata", "viaf", "loc"], min_length=1
    )


#: The authorities an entity may be linked to (`knowledge.authorities`): the three with fetchers,
#: and the gazetteers (maps D2), whose records arrive as recorded snapshots.
LinkableAuthority = Literal["wikidata", "viaf", "loc", "pleiades", "tgn", "geonames", "whg"]


class AuthorityLinkRequest(BaseModel):
    entity_id: str = Field(min_length=1)
    authority: LinkableAuthority
    authority_id: str = Field(min_length=1)


_EXTERNAL_AUTHORITY_SETTING_ID = "external_authority_enabled"


def _external_authority_enabled(db: Database) -> bool:
    """Fail closed per library; the legacy app-wide key is intentionally ignored."""
    setting = db.get(LibrarySetting, _EXTERNAL_AUTHORITY_SETTING_ID)
    return setting is not None and setting.value == "true"


async def _fetch_wikidata_snapshots(query: str, limit: int) -> list[AuthoritySnapshot]:
    """The sole Wikidata network path; callers must check the opt-in first."""
    payload = await _authority_json(
        "Wikidata",
        "https://www.wikidata.org/w/api.php",
        {"action": "wbsearchentities", "search": query, "language": "en", "format": "json", "limit": limit},
    )

    now = utc_now()
    return [
        AuthoritySnapshot(
            authority="wikidata",
            authority_id=row["id"],
            label=row.get("label") or row["id"],
            aliases=row.get("aliases") or [],
            type=row.get("datatype"),
            description=row.get("description"),
            source_url=f"https://www.wikidata.org/wiki/{row['id']}",
            fetched_at=now,
        )
        for row in payload.get("search", [])
        if row.get("id")
    ]


async def _authority_json(name: str, url: str, params: dict[str, Any]) -> dict[str, Any]:
    """Bounded JSON request shared by the explicit authority refreshers."""
    from fichero_server.core.egress import check_egress  # noqa: PLC0415
    check_egress("cloud", what="the name to look up", to="the authority service")
    import httpx

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                url, params=params, headers={"User-Agent": "Fichero/authority-cache"}
            )
            response.raise_for_status()
            return response.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"{name} refresh failed: {exc}") from exc


async def _fetch_viaf_snapshots(query: str, limit: int) -> list[AuthoritySnapshot]:
    payload = await _authority_json(
        "VIAF", "https://viaf.org/viaf/AutoSuggest", {"query": query}
    )
    now = utc_now()
    return [
        AuthoritySnapshot(
            authority="viaf",
            authority_id=str(row["viafid"]),
            label=row.get("term") or str(row["viafid"]),
            type=row.get("nametype"),
            source_url=f"https://viaf.org/viaf/{row['viafid']}",
            fetched_at=now,
        )
        for row in payload.get("result", [])[:limit]
        if row.get("viafid")
    ]


async def _fetch_loc_snapshots(query: str, limit: int) -> list[AuthoritySnapshot]:
    payload = await _authority_json(
        "LoC", "https://id.loc.gov/authorities/suggest2/", {"q": query}
    )
    now = utc_now()
    return [
        AuthoritySnapshot(
            authority="loc",
            authority_id=row["uri"].rstrip("/").rsplit("/", 1)[-1],
            label=row.get("a") or row["uri"],
            type=row.get("type"),
            source_url=row["uri"],
            fetched_at=now,
        )
        for row in payload.get("hits", [])[:limit]
        if row.get("uri")
    ]


async def _fetch_wikipedia_snapshots(query: str, limit: int) -> list[AuthoritySnapshot]:
    """Wikipedia articles matching `query`, each as the Wikidata item it is attached to: the article
    is the evidence (its opening and its address), the item is the identity. An article without an
    item is dropped, since nothing could be linked to it."""
    payload = await _authority_json(
        "Wikipedia",
        "https://en.wikipedia.org/w/api.php",
        {"action": "query", "format": "json", "generator": "search", "gsrsearch": query, "gsrlimit": limit,
         "prop": "extracts|pageprops|info", "exintro": 1, "explaintext": 1, "exsentences": 2,
         "exlimit": "max", "ppprop": "wikibase_item", "inprop": "url"},
    )
    now = utc_now()
    pages = sorted(payload.get("query", {}).get("pages", {}).values(), key=lambda page: page.get("index", 0))
    return [
        AuthoritySnapshot(
            authority="wikidata",
            authority_id=page["pageprops"]["wikibase_item"],
            label=page["title"],
            description=page.get("extract"),
            source_url=page["fullurl"],
            fetched_at=now,
        )
        for page in pages
        if (page.get("pageprops") or {}).get("wikibase_item")
    ]


async def _fetch_authority_snapshots(
    query: str, limit: int, authorities: list[str]
) -> list[AuthoritySnapshot]:
    fetchers = {
        "wikidata": _fetch_wikidata_snapshots,
        "viaf": _fetch_viaf_snapshots,
        "loc": _fetch_loc_snapshots,
        "wikipedia": _fetch_wikipedia_snapshots,
    }
    snapshots: list[AuthoritySnapshot] = []
    for authority in dict.fromkeys(authorities):
        # The refresh is sequential and bounded, keeping each explicit request
        # polite to public authorities without introducing a second scheduler.
        snapshots.extend(await fetchers[authority](query, limit))
        await asyncio.sleep(0.1)
    return snapshots


def _cache_authority_snapshots(
    db: Database, snapshots: list[AuthoritySnapshot]
) -> list[AuthoritySnapshot]:
    existing = {(row.authority, row.authority_id): row for row in db.query(AuthoritySnapshot)}
    for snapshot in snapshots:
        previous = existing.get((snapshot.authority, snapshot.authority_id))
        if previous is not None:
            snapshot.id = previous.id
        db.save(snapshot)
    return snapshots


def _vector_similarity(row: dict[str, Any]) -> float:
    """Return a stable similarity score from LanceDB row metadata."""
    if row.get("_score") is not None:
        return float(row["_score"])
    distance = row.get("_distance")
    if distance is None:
        return 0.0
    value = 1.0 - (float(distance) ** 2) / 2.0
    return max(-1.0, min(1.0, value))


def _entity_embeddings_table_name(db: Database) -> str | None:
    """Resolve the canonical entity vector table for semantic search."""
    return db.ensure_canonical_entity_embedding_table()  # type: ignore[attr-defined]


def search_entities_semantic_impl(
    *,
    db: Database,
    q: str,
    entity_type: EntityType | None = None,
    limit: int = 20,
) -> KGGraphListResponse:
    """Shared semantic entity retrieval for the route and /api/search."""
    table_name = _entity_embeddings_table_name(db)
    if table_name is None:
        raise HTTPException(
            status_code=503,
            # In words, no route (`openapi.mcp.refusals-in-words`).
            detail=(
                "The people, places and things are not indexed for search by meaning yet: index the "
                "entities first (or rebuild the knowledge graph's vectors), then search again."
            ),
        )
    try:
        query_vector = db._embed_text(q)  # type: ignore[attr-defined]
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Embedding generation failed: {exc}"
        ) from exc
    results = db.search_vectors(table_name, query_vector, limit=limit)
    entity_ids = [r["id"] for r in results]
    if not entity_ids:
        return KGGraphListResponse(items=[], count=0)
    entities = {e.id: e for e in db.all(KnowledgeEntity) if e.id in entity_ids}
    score_map = {r["id"]: _vector_similarity(r) for r in results}
    items = [
        {**entities[eid].model_dump(), "similarity_score": score_map.get(eid, 0.0)}
        for eid in entity_ids
        if eid in entities
        and (entity_type is None or entities[eid].entity_type == entity_type)
    ]
    return KGGraphListResponse(items=items, count=len(items))


def _new_audit_id() -> str:
    from uuid import uuid4

    return uuid4().hex


def _record(
    operation_type: EntityMergeOperationType,
    source_entity_ids: list[str],
    target_entity_id: str,
    alias_changes: dict[str, Any],
    actor: str,
    when: datetime,
) -> dict[str, Any]:
    """What one merge, split, link or undo changed: the `after["record"]` of its `ActionAudit` row."""
    return {
        "operation_type": operation_type.value,
        "source_entity_ids": source_entity_ids,
        "target_entity_id": target_entity_id,
        "alias_changes": alias_changes,
        "created_by": actor,
        "created_at": when.isoformat(),
    }


def _record_response(
    audit_id: str, record: dict[str, Any], *, reversal_id: str | None
) -> dict[str, Any]:
    """The `EntityAuditResponse` of a record the action has just written under `audit_id`."""
    return {"id": audit_id, **record, "reversal_id": reversal_id}


def merge_entities_impl(
    db: Database, request: EntityMergeRequest, actor: str = "human"
) -> tuple[dict[str, Any], list[str], list[str]]:
    """The proven entity-merge algorithm — reconciliation + persistence.

    Extracted verbatim from the ``/merge`` route so BOTH the route and the
    ``entity.merge`` action (EPIC #1848) drive the *same* code (iterate-not-
    replace: the algorithm is wrapped, never re-derived). Mutates + persists the
    absorber, absorbed entities, and re-pointed claims, and returns ``(record, absorbed_ids,
    repointed_claim_ids)``; the record (see ``_record``) is what the calling action stores
    in its ``ActionAudit`` row. Emission to the observable layer stays with the caller. Raises
    ``HTTPException`` on bad ids exactly as before.

    #4859: a merge also repoints every SCALAR entity-id field a claim carries
    when it names an absorbed entity — `subject_entity_id`, plus the sibling
    attribution ids `speaker_entity_id`, `subject_of_inquiry_entity_id`,
    `scribe_entity_id`, `editor_entity_id` (the full list checked against the
    model, `KnowledgeClaim` in models/knowledge.py, and shared as
    ``CLAIM_ENTITY_ID_FIELDS`` with `_entity_writer.py`'s own
    `_repoint_claim_entity_references`, so the two repointing sites can't
    drift on which fields exist). Without this, a claim keeps naming a
    now-soft-deleted entity in one of these fields after the merge, even
    though `entity_ids` was corrected. `object_entity_id` is in
    ``CLAIM_ENTITY_ID_FIELDS`` and is repointed with the others (#6756).

    Deliberately UNCHANGED by a merge (creative-director ruling, #4859): a
    claim's ``subject_canonical`` and ``text``. A merge says two records are
    the same entity; it does not rewrite what the source said, so the
    claim's own sentence stays exactly as extracted/composed. Only the
    resolved id fields change, never the display text.

    Per-claim, per-field repoints are recorded on the audit as
    ``alias_changes["claim_field_repoints"] = [{"claim_id", "field",
    "old_entity_id"}, ...]`` so ``entity.unmerge`` (`undo_entity_operation_impl`)
    can restore EXACTLY those (claim, field) pairs and leave everything else
    untouched, even a claim whose `entity_ids` were ALSO repointed by this
    same merge. `undo_entity_operation_impl` also still reads the OLDER
    ``alias_changes["claim_subject_repoints"] = {claim_id: old_id}`` shape
    this function wrote before this change (d5e00d094) — audits written
    since then must still undo correctly.
    """
    absorber = db.get(KnowledgeEntity, request.absorbing_entity_id)
    if absorber is None:
        raise HTTPException(
            status_code=404,
            detail=f"Absorbing entity not found: {request.absorbing_entity_id}",
        )

    absorbed: list[KnowledgeEntity] = []
    for eid in request.absorbed_entity_ids:
        ent = db.get(KnowledgeEntity, eid)
        if ent is None:
            raise HTTPException(
                status_code=404, detail=f"Absorbed entity not found: {eid}"
            )
        if ent.merged_into_id is not None:
            if ent.merged_into_id == absorber.id:
                continue
            raise HTTPException(
                status_code=409,
                detail=f"Entity {eid} was already merged into {ent.merged_into_id}",
            )
        absorbed.append(ent)

    alias_changes: dict[str, Any] = {"added": [], "removed": [], "moved_to": {}}
    absorber_aliases = set(absorber.aliases)
    now = utc_now()
    for ent in absorbed:
        for alias in ent.aliases:
            if alias not in absorber_aliases:
                alias_changes["added"].append(alias)
                absorber_aliases.add(alias)
            alias_changes["moved_to"][alias] = absorber.id
        alias_changes["removed"].extend(ent.aliases)
        ent.merged_into_id = absorber.id
        ent.updated_at = now

    for alias in request.merged_aliases:
        stripped = alias.strip()
        if stripped and stripped not in absorber_aliases:
            alias_changes["added"].append(stripped)
            absorber_aliases.add(stripped)

    # Names move with their aliases (maps D6): the absorber keeps each absorbed name's language,
    # script, dates and source, not just its text.
    have = {name.text for name in absorber.names}
    absorber.names = [*absorber.names, *(name for ent in absorbed for name in ent.names if name.text not in have)]
    absorber.aliases = sorted(absorber_aliases)
    if request.merged_description:
        absorber.description = request.merged_description
    absorber.updated_at = now

    # Re-point claims: replace absorbed entity IDs with the absorber ID so
    # claim queries on the absorber surface all previously-absorbed evidence.
    # #4859: also repoint every scalar entity-id field (subject + the sibling
    # attribution ids) the same way — a claim naming an absorbed entity in
    # ANY of these fields must name the survivor there too, not just carry
    # the survivor in its `entity_ids` list. Recorded per (claim, field) so
    # undo restores exactly these and nothing else.
    from fichero_server.workflows.tools._entity_writer import CLAIM_ENTITY_ID_FIELDS

    absorbed_ids = {e.id for e in absorbed}
    repointed_claim_ids: list[str] = []
    claim_field_repoints: list[dict[str, str]] = []
    for claim in db.query(KnowledgeClaim):
        changed = False
        old_ids = claim.entity_ids or []
        if any(eid in absorbed_ids for eid in old_ids):
            new_ids = [absorber.id if eid in absorbed_ids else eid for eid in old_ids]
            seen: set[str] = set()
            claim.entity_ids = [
                eid for eid in new_ids if not (eid in seen or seen.add(eid))
            ]  # type: ignore[func-returns-value]
            changed = True

        for field in CLAIM_ENTITY_ID_FIELDS:
            current = getattr(claim, field, None)
            if current in absorbed_ids:
                claim_field_repoints.append(
                    {"claim_id": claim.id, "field": field, "old_entity_id": current}
                )
                setattr(claim, field, absorber.id)
                changed = True

        if changed:
            claim.updated_at = now
            save_indexed(db, claim)
            repointed_claim_ids.append(claim.id)

    alias_changes["claim_field_repoints"] = claim_field_repoints

    # #4415: the record names who merged (`actor`), not a hardcoded "human": anything asking
    # "did a person curate this row?" reads it.
    record = _record(
        EntityMergeOperationType.merge, [e.id for e in absorbed], absorber.id, alias_changes, actor, now
    )
    save_indexed(db, *absorbed, absorber)  # a merge inside a run (merge_dedup_only) updates the run's index (#8220)

    return record, [absorber.id, *sorted(absorbed_ids)], repointed_claim_ids


@router.post("/merge", response_model=EntityAuditResponse)
async def merge_entities(
    request: EntityMergeRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> EntityAuditResponse:
    result = registry.invoke(
        db,
        "entity.merge",
        request.model_dump(mode="json"),
        ctx,
    )
    return EntityAuditResponse.model_validate(result.result)


def batch_set_entity_curation_state_impl(
    db: Database, request: "BatchEntityCurationRequest"
) -> BatchEntityCurationResponse:
    """Extracted verbatim from the former bare `PATCH /batch-curation`
    route (#4831) -- same 404-on-missing, same skip-if-unchanged, one
    `ActionAudit` row from the `entity.batch_curation` action. Mirrors the shape
    `batch_set_claim_curation_state_impl` (claim.batch_curation) already
    has -- same naming, same `undoable=False` action below.
    """
    entities: list[KnowledgeEntity] = []
    for entity_id in request.entity_ids:
        entity = db.get(KnowledgeEntity, entity_id)
        if entity is None:
            raise HTTPException(
                status_code=404, detail=f"Entity not found: {entity_id}"
            )
        entities.append(entity)

    now = utc_now()
    updated_ids: list[str] = []
    for entity in entities:
        if entity.curation_state == request.curation_state:
            continue
        entity.curation_state = request.curation_state
        entity.updated_at = now
        save_indexed(db, entity)
        updated_ids.append(entity.id)

    return BatchEntityCurationResponse(updated=len(updated_ids), entity_ids=updated_ids)


@kg_entities_router.patch(
    "/batch-curation",
    response_model=BatchEntityCurationResponse,
    summary="Batch set entity curation state",
)
async def batch_set_entity_curation_state(
    request: BatchEntityCurationRequest,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> BatchEntityCurationResponse:
    # Thin caller of `entity.batch_curation` (#4831). Same declared params
    # as before -- `request_actor` takes only `Request` (no Header/Query
    # sub-dependency), so it never added anything to the OpenAPI schema;
    # `library_path` was never an explicit param on this route either,
    # so it is derived from `db` here, the same way #4829's
    # `entity.link_authority` route already does.
    from pathlib import Path

    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    result = registry.invoke(
        db, "entity.batch_curation", request.model_dump(mode="json"), ctx
    )
    return BatchEntityCurationResponse.model_validate(result.result)


def split_entity_impl(
    db: Database, request: "EntitySplitRequest", actor: str = "human"
) -> dict[str, Any]:
    """Split one entity into a primary + new split-off entities. Extracted
    from the former bare `/split` route (#4831) -- same reconciliation,
    same record shape `merge_entities_impl` returns (its sibling), just the
    inverse operation type.

    Task 6 Part A: `created_by` now threads the real `actor`, the SAME
    #4415 fix `merge_entities_impl` already has (its own comment: hardcoding
    "human" was a lie whenever a workflow tool drove the operation, and
    anything asking "did a person curate this row?" read that lie as yes).
    Was hardcoded `"human"` unconditionally until now -- reported in #4831,
    fixed here per that review's own instruction.

    """
    primary = db.get(KnowledgeEntity, request.primary_entity_id)
    if primary is None:
        raise HTTPException(
            status_code=404,
            detail=f"Primary entity not found: {request.primary_entity_id}",
        )

    moved = {a.strip() for a in request.aliases_to_move if a.strip()}
    # #5072: a merge can leave the absorbed spelling as an alias on the primary; a split that keeps it
    # lets the next dedupe/import pull the name straight back. The split-off names leave with them.
    for sid in request.split_off_entity_ids:
        sp0 = db.get(KnowledgeEntity, sid)
        if sp0 is not None:
            moved.update({sp0.canonical_name, *sp0.aliases})
    alias_changes: dict[str, Any] = {
        "restored_from": list(moved),
        "moved_to": {},
        # The names leaving, whole, so an undo restores them with their dates and sources (D6).
        "names_moved": [name.model_dump(mode="json") for name in primary.names if name.text in moved],
    }
    primary.drop_names(moved)
    primary.aliases = [a for a in primary.aliases if a not in moved]
    now = utc_now()
    primary.updated_at = now

    split_ids: list[str] = []
    for sid in request.split_off_entity_ids:
        sp = db.get(KnowledgeEntity, sid)
        if sp is None:
            raise HTTPException(
                status_code=404, detail=f"Split-off entity not found: {sid}"
            )
        sp.merged_into_id = None
        sp.updated_at = now
        save_indexed(db, sp)
        split_ids.append(sp.id)
        alias_changes["moved_to"][sp.id] = []

    record = _record(EntityMergeOperationType.split, split_ids, primary.id, alias_changes, actor, now)
    save_indexed(db, primary)
    return record


@router.post("/split", response_model=EntityAuditResponse)
async def split_entity(
    request: EntitySplitRequest,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> EntityAuditResponse:
    """Split one entity into a primary + new split-off entities."""
    # Thin caller of `entity.split` (#4831). Same declared params as
    # before -- none of them were `Depends(action_context)`, so building
    # `ActionContext` from them directly here adds NOTHING new to the
    # OpenAPI schema (confirmed via `build_openapi_schema()`). The one-
    # line docstring above is kept (not moved to a comment) because it
    # was already the route's OpenAPI `description` before this change --
    # removing it would itself be a diff.
    ctx = ActionContext(
        actor=actor,
        library_path=x_fichero_library_path,
        origin_window=x_fichero_origin_window,
    )
    result = registry.invoke(db, "entity.split", request.model_dump(mode="json"), ctx)
    return EntityAuditResponse.model_validate(result.result)


def _record_to_undo(db: Database, audit_id: str) -> dict[str, Any]:
    """The record of the merge or split `audit_id` names: an `ActionAudit` id (its `after["record"]`),
    or the id of an `EntityMergeAudit` row written before that table's writes stopped (read only).
    404 when neither exists; 409 when the operation was already taken back."""
    from fichero_server.models import ActionAudit

    already = HTTPException(
        status_code=409,
        detail="This operation was already undone or is not directly reversible",
    )
    for undo in db.query(ActionAudit, action_name="entity.unmerge"):
        if not undo.undone and (undo.params or {}).get("audit_id") == audit_id:
            raise already
    row = db.get(ActionAudit, audit_id)
    if row is not None and (row.after or {}).get("record"):
        if row.undone:
            raise already
        return row.after["record"]
    legacy = db.get(EntityMergeAudit, audit_id)
    if legacy is None:
        raise HTTPException(
            status_code=404, detail=f"Audit record not found: {audit_id}"
        )
    if legacy.reversal_id != legacy.id:
        raise already
    return _record(
        legacy.operation_type, list(legacy.source_entity_ids), legacy.target_entity_id,
        legacy.alias_changes, legacy.created_by, legacy.created_at,
    )


def undo_entity_operation_impl(
    db: Database, audit_id: str, actor: str = "human"
) -> dict[str, Any]:
    """Reverse a previous merge/split from its record (returns the undo record). Extracted from the
    former ``/audit/{id}/undo`` route so the ``entity.merge`` action's ``invert`` reuses the exact same
    proven reversal (iterate-not-replace). Raises ``HTTPException`` on missing/already-undone records.

    #4843: ``actor`` (``ctx.actor`` from the caller) names who performed the
    UNDO on the resulting ``undo_merge``/``undo_split`` record.
    """
    audit = _record_to_undo(db, audit_id)
    operation_type = audit["operation_type"]
    source_entity_ids = audit["source_entity_ids"]
    target_entity_id = audit["target_entity_id"]
    alias_changes = audit["alias_changes"]

    now = utc_now()
    if operation_type == EntityMergeOperationType.merge.value:
        absorber = db.get(KnowledgeEntity, target_entity_id)
        if absorber is None:
            raise HTTPException(
                status_code=404,
                detail=f"Target entity not found: {target_entity_id}",
            )
        restored: list[str] = []
        for eid in source_entity_ids:
            ent = db.get(KnowledgeEntity, eid)
            if ent is None:
                raise HTTPException(
                    status_code=404, detail=f"Source entity not found: {eid}"
                )
            ent.merged_into_id = None
            ent.updated_at = now
            save_indexed(db, ent)
            for alias, target in alias_changes.get("moved_to", {}).items():
                if target == absorber.id and alias in ent.aliases:
                    restored.append(alias)
        absorbed_aliases = set(alias_changes.get("added", []))
        absorber.drop_names(absorbed_aliases)
        absorber.aliases = [a for a in absorber.aliases if a not in absorbed_aliases]
        absorber.updated_at = now
        save_indexed(db, absorber)

        # #4859: restore EXACTLY the (claim, field) pairs this merge
        # repointed — never `entity_ids` (there is no restoration for that
        # today; out of this fix's scope), and never a claim/field that
        # never named an absorbed entity in the first place. Each restore is
        # guarded by "does the field still hold the absorber's id right
        # now?": if a curator re-pointed it again SINCE the merge (e.g. via
        # claim.patch), this undo must not clobber that later, real edit.
        #
        # Reads BOTH audit shapes: the current
        # ``claim_field_repoints`` list (``{"claim_id", "field",
        # "old_entity_id"}``), and the OLDER ``claim_subject_repoints``
        # dict (``{claim_id: old_subject_entity_id}``) this function wrote
        # before this change (d5e00d094, subject-only) — an audit written
        # in that shape must still undo correctly.
        repoint_records: list[dict[str, str]] = list(
            alias_changes.get("claim_field_repoints") or []
        )
        for claim_id, old_subject_id in (
            alias_changes.get("claim_subject_repoints") or {}
        ).items():
            repoint_records.append(
                {
                    "claim_id": claim_id,
                    "field": "subject_entity_id",
                    "old_entity_id": old_subject_id,
                }
            )

        restored_claim_fields: list[dict[str, str]] = []
        for record in repoint_records:
            claim = db.get(KnowledgeClaim, record["claim_id"])
            field = record["field"]
            if claim is None or getattr(claim, field, None) != absorber.id:
                continue
            setattr(claim, field, record["old_entity_id"])
            claim.updated_at = now
            save_indexed(db, claim)
            restored_claim_fields.append({"claim_id": claim.id, "field": field})

        undo = _record(
            EntityMergeOperationType.undo_merge,
            source_entity_ids,
            target_entity_id,
            {
                "added": [],
                "removed": [],
                "moved_to": {},
                "restored_from": restored,
                "restored_claim_fields": restored_claim_fields,
            },
            actor,
            now,
        )
    elif operation_type == EntityMergeOperationType.split.value:
        primary = db.get(KnowledgeEntity, target_entity_id)
        if primary is None:
            raise HTTPException(
                status_code=404,
                detail=f"Primary entity not found: {target_entity_id}",
            )
        moved = alias_changes.get("restored_from", [])
        from fichero_server.models.knowledge import EntityName

        have = {name.text for name in primary.names}
        primary.names = [*primary.names, *(EntityName.model_validate(row) for row in alias_changes.get("names_moved", [])
                                           if row.get("text") not in have)]
        primary.aliases = sorted(set(primary.aliases) | set(moved))
        primary.updated_at = now
        save_indexed(db, primary)
        undo = _record(
            EntityMergeOperationType.undo_split,
            source_entity_ids,
            target_entity_id,
            {"restored_from": [], "moved_to": {}},
            actor,
            now,
        )
    else:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot undo operation type: {operation_type}",
        )

    return undo


@router.get("/audit", response_model=EntityAuditListResponse)
async def list_entity_audits(
    entity_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Database = Depends(get_library_database),
) -> EntityAuditListResponse:
    """List entity merge/split audit records, optionally filtered by entity."""
    from fichero_server.knowledge.merge_history import merge_records

    items = [EntityAuditResponse.model_validate(r) for r in merge_records(db, entity_id)[:limit]]
    return EntityAuditListResponse(items=items, count=len(items))


def _embed_entities_sync(
    db: Database,
    entities: list[KnowledgeEntity],
) -> int:
    """CPU-bound work for embed_entities. Runs off the event loop."""
    return db.embed_entities(entities)


@router.post("/semantic/embed", response_model=EmbedEntitiesResponse)
async def embed_entities(
    request: _EmbedEntityRequest | None = None,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> EmbedEntitiesResponse:
    """Embed entities into LanceDB for semantic search.

    The FastEmbed call is CPU-bound and (for a real corpus) runs hundreds
    of synchronous invocations. Off-load to a worker thread so the FastAPI
    event loop can keep serving other endpoints (e.g. /api/health) while
    embedding is in flight (#1004).
    """
    # #4831 batch 3: the actual embedding call moved into `entity.embed`'s
    # action body (registered below), so the WHOLE `registry.invoke` (audit
    # write included) runs off the event loop. A `#` comment, not a
    # docstring addition -- verified via the in-memory schema diff that
    # extending the docstring changes this route's OpenAPI `description`.
    from pathlib import Path

    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))

    def _invoke():
        return registry.invoke(
            db,
            "entity.embed",
            (request or _EmbedEntityRequest()).model_dump(mode="json"),
            ctx,
        )

    result = await asyncio.to_thread(_invoke)
    return EmbedEntitiesResponse(**result.result)


@router.get("/semantic", response_model=KGGraphListResponse, dependencies=[Depends(whole_library_reader_only)])
async def search_entities_semantic(
    q: str = Query(..., description="Natural language query"),
    entity_type: EntityType | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    """Semantic entity search via LanceDB."""
    return await asyncio.to_thread(  # the query embed waits up to its bound (`activity.read.get-embeds-its-own-query`)
        search_entities_semantic_impl,
        db=db,
        q=q,
        entity_type=entity_type,
        limit=limit,
    )


# ---------------------------------------------------------------------------
# Entity-resolution candidate pairs via graph-context Jaccard (#988)
# ---------------------------------------------------------------------------
#
# Neo4j's entity-resolution playbook calls out *graph-based methods* as the
# missing link beyond name-similarity + deterministic rules: two entities
# with overlapping neighborhoods are likely the same real-world entity.
# We already had vector-similar (`/semantic`) which catches name + alias
# overlap; this endpoint adds the structural-similarity signal.


class CandidatePair(BaseModel):
    """One candidate merge pair surfaced by graph-context similarity."""

    entity_a_id: str
    entity_a_name: str
    entity_b_id: str
    entity_b_name: str
    jaccard: float = Field(ge=0.0, le=1.0)
    shared_neighbors: int
    entity_type: str | None = None
    entity_a_library_path: str | None = None
    entity_b_library_path: str | None = None


#: How a candidate was found, and the confidence that method earns. A RANK of the match method,
#: not a measured probability: the entity's own name being the record's label is a stronger match
#: than a name meeting one of many aliases (Pleiades lists `Paris` among Lutetia's fifteen names).
MATCH_CONFIDENCE = {"name": 1.0, "alias": 0.5}

#: What a snapshot's own `type` says it holds (a gazetteer's `place`, VIAF's `nametype`): a candidate is not offered to an entity of
#: another type. A snapshot whose type is not listed here (Wikidata's `datatype`, none) is not excluded.
SNAPSHOT_TYPE_HOLDS = {
    "place": {EntityType.location},
    "geographic": {EntityType.location},
    "personal": {EntityType.person},
    "corporate": {EntityType.organization},
}


def _external_authority_candidates(
    db: Database, entity_id: str
) -> list[dict[str, Any]]:
    """Match one entity against local snapshots only; this must never fetch.

    Each candidate says how it was found (`found_by`) and with what `confidence`, and its `state`:
    `chosen` when the entity is already `same_as` it (kept after the choice), else `proposed`. A
    candidate a person REJECTED (a `different_from` link, maps D4) is not offered again."""
    from fichero_server.knowledge.authorities import (
        DIFFERENT_FROM, AuthorityIdRefused, canonical_uri, same_as_links,
    )
    from fichero_server.workflows.tools._entity_writer import _apply_entity_resolution_rules

    entity = db.get(KnowledgeEntity, entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail=f"Entity not found: {entity_id}")
    resolved = _apply_entity_resolution_rules(
        db, entity.canonical_name, entity.entity_type
    )
    if resolved is None or entity.curation_state == EntityCurationState.rejected:
        return []
    name = resolved[0].casefold()
    names = {name, *(alias.casefold() for alias in entity.aliases)}
    chosen = {link.to_id for link in same_as_links(db, entity.id)}
    rejected = {link.to_id for link in same_as_links(db, entity.id, DIFFERENT_FROM)} - chosen
    rows = []
    for snapshot in db.query(AuthoritySnapshot):
        if entity.entity_type not in SNAPSHOT_TYPE_HOLDS.get((snapshot.type or "").casefold(), set(EntityType)):
            continue
        label = snapshot.label.casefold()
        if name == label:
            found_by = "name"
        elif names & {label, *(alias.casefold() for alias in snapshot.aliases)}:
            found_by = "alias"
        else:
            continue
        try:
            uri = canonical_uri(snapshot.authority, snapshot.authority_id)
        except AuthorityIdRefused:
            continue  # a cached record no link could be made to is not a candidate
        if uri in rejected:
            continue
        rows.append(
            {
                "entity_id": entity.id,
                "entity_name": entity.canonical_name,
                "authority": snapshot.authority,
                "authority_id": snapshot.authority_id,
                "uri": uri,
                "snapshot_id": snapshot.id,
                "label": snapshot.label,
                "aliases": snapshot.aliases,
                "type": snapshot.type,
                "description": snapshot.description,
                "source_url": snapshot.source_url,
                "fetched_at": snapshot.fetched_at,
                "found_by": found_by,
                "confidence": MATCH_CONFIDENCE[found_by],
                "state": "chosen" if uri in chosen else "proposed",
            }
        )
    return sorted(rows, key=lambda row: (-row["confidence"], row["authority"], row["authority_id"]))


def _cross_library_candidate_pairs(
    request: Request,
    *,
    same_type_only: bool,
    top_k: int,
) -> list[CandidatePair]:
    """Match rule-resolved entity names across the libraries this user may read."""
    from fichero_server.security import authz
    from fichero_server.workflows.tools._entity_writer import _apply_entity_resolution_rules

    by_key: dict[tuple[str, str | None], list[tuple[str, KnowledgeEntity]]] = {}
    # ponytail: cross-library vectors are per-library stores; use the existing
    # rule-resolved identity until a shared vector index is intentionally added.
    bootstrap_auth = getattr(getattr(request, "state", None), "bootstrap_auth", False)
    user = getattr(getattr(request, "state", None), "user", None)
    for library_path in db_manager.open_library_paths():
        if not bootstrap_auth and not authz.can_read(user, library_path):
            continue
        library_db = db_manager.get_database(library_path)
        for entity in library_db.query(KnowledgeEntity):
            if entity.curation_state == EntityCurationState.rejected:
                continue
            resolved = _apply_entity_resolution_rules(
                library_db, entity.canonical_name, entity.entity_type
            )
            if resolved is None:
                continue
            name, entity_type = resolved
            key = (name.casefold(), entity_type.value if same_type_only else None)
            by_key.setdefault(key, []).append((library_path, entity))

    rows: list[CandidatePair] = []
    for entities in by_key.values():
        for index, (left_path, left) in enumerate(entities):
            for right_path, right in entities[index + 1 :]:
                if left_path == right_path:
                    continue
                rows.append(
                    CandidatePair(
                        entity_a_id=left.id,
                        entity_a_name=left.canonical_name,
                        entity_b_id=right.id,
                        entity_b_name=right.canonical_name,
                        jaccard=1.0,
                        shared_neighbors=0,
                        entity_type=left.entity_type.value,
                        entity_a_library_path=left_path,
                        entity_b_library_path=right_path,
                    )
                )
    return rows[:top_k]


def _curation_candidate_entities(db: Database) -> dict[str, KnowledgeEntity]:
    """Entities eligible for reconciliation after persisted curation choices."""
    from fichero_server.workflows.tools._entity_writer import _apply_entity_resolution_rules

    return {
        entity.id: entity
        for entity in db.query(KnowledgeEntity)
        if entity.curation_state != EntityCurationState.rejected
        and _apply_entity_resolution_rules(
            db, entity.canonical_name, entity.entity_type
        )
        is not None
    }


@router.get(
    "/candidates",
    response_model=KGGraphListResponse,
    summary="Graph-context merge candidates (Jaccard over co-occurrence neighborhoods)",
    description=(
        "Surfaces entity pairs whose claim-neighborhoods overlap heavily — "
        "the structural-similarity signal Neo4j calls out as the third leg "
        "of entity resolution after rule-based (alias dedup) and "
        "probabilistic / vector (the /semantic endpoint above). "
        "Pairs are filtered to same entity_type by default — cross-type "
        "merges (e.g. Person ↔ Place) are almost always wrong. (#988)"
    ),
)
async def candidate_pairs(
    request: Request,
    min_jaccard: float = Query(default=0.5, ge=0.0, le=1.0),
    top_k: int = Query(default=20, ge=1, le=200),
    same_type_only: bool = Query(default=True),
    scope: Literal["library", "folder", "cross-library", "external-authority"] = Query(default="library"),
    folder_id: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    """Compute Jaccard similarity over the co-occurrence graph between
    every pair of entities of the same type. O(E²) in the entity count
    but bounded by the shared networkx graph cache (#990).
    """
    import networkx as nx
    from fichero_server.knowledge.graph import build_full_cooccurrence

    if scope == "cross-library":
        rows = _cross_library_candidate_pairs(
            request, same_type_only=same_type_only, top_k=top_k
        )
        return KGGraphListResponse(items=rows, count=len(rows))
    if scope == "external-authority":
        if not entity_id:
            raise HTTPException(status_code=422, detail="entity_id is required for external-authority scope")
        rows = _external_authority_candidates(db, entity_id)
        return KGGraphListResponse(items=rows[:top_k], count=min(len(rows), top_k))

    graph = build_full_cooccurrence(db)
    if scope == "folder":
        if not folder_id:
            raise HTTPException(status_code=422, detail="folder_id is required for folder scope")
        from fichero_server.api.routes.claim.claims import _descendant_doc_ids

        doc_ids = _descendant_doc_ids(db, folder_id)
        entity_ids = {
            entity_id
            for claim in db.query_in(KnowledgeClaim, "source_document_id", doc_ids)
            for entity_id in (claim.entity_ids or [])
        }
        entity_ids.update(db.knowledge_entity_ids_scoped_to_documents(doc_ids))
        graph = graph.subgraph(entity_ids).copy()
    if graph.number_of_nodes() < 2:
        return KGGraphListResponse(items=[], count=0)
    by_id = _curation_candidate_entities(db)
    graph = graph.subgraph(by_id).copy()
    nodes = [n for n in graph.nodes() if n in by_id]
    candidate_node_pairs = [
        (a, b)
        for i, a in enumerate(nodes)
        for b in nodes[i + 1 :]
        if (not same_type_only) or (by_id[a].entity_type == by_id[b].entity_type)
    ]
    if not candidate_node_pairs:
        return KGGraphListResponse(items=[], count=0)
    scored = nx.jaccard_coefficient(graph, candidate_node_pairs)
    rows: list[CandidatePair] = []
    for u, v, coef in scored:
        if coef < min_jaccard:
            continue
        # Count shared neighbors directly so the response carries an
        # interpretable number alongside the score (helps reviewers
        # decide: 8 shared > 0.6 → trust; 1 shared > 0.6 → barely).
        shared = len(set(graph.neighbors(u)) & set(graph.neighbors(v)))
        ent_a = by_id.get(u)
        ent_b = by_id.get(v)
        if ent_a is None or ent_b is None:
            continue
        rows.append(
            CandidatePair(
                entity_a_id=u,
                entity_a_name=ent_a.canonical_name,
                entity_b_id=v,
                entity_b_name=ent_b.canonical_name,
                jaccard=float(coef),
                shared_neighbors=shared,
                entity_type=(
                    ent_a.entity_type.value
                    if ent_a.entity_type and hasattr(ent_a.entity_type, "value")
                    else None
                ),
            )
        )
    rows.sort(key=lambda r: r.jaccard, reverse=True)
    rows = rows[:top_k]
    return KGGraphListResponse(items=rows, count=len(rows))


# ---------------------------------------------------------------------------
# Batch entity dedupe — plan (dry-run) and audited apply (#4508)
# ---------------------------------------------------------------------------


class EntityDedupeGroup(BaseModel):
    """One planned merge: absorbed entities fold into the survivor."""

    survivor_id: str
    survivor_name: str
    entity_type: str
    absorbed_ids: list[str]
    absorbed_names: list[str]
    basis: Literal["normalized-name", "alias-collision", "spelling-variant", "similarity"]
    similarity: float | None = None
    audit_id: str | None = Field(
        default=None, description="Id of the merge's action row once applied; null on dry-run."
    )


class EntityDedupeRequest(BaseModel):
    apply: bool = Field(
        default=False,
        description="False (default) returns the plan only; true executes every "
        "planned merge through the audited entity.merge action.",
    )
    include_reviewed: bool = Field(
        default=False,
        description="By default only unreviewed entities are absorbed; curated "
        "rows stay put unless explicitly opted in.",
    )
    min_similarity: float | None = Field(
        default=None,
        ge=0.5,
        le=1.0,
        description="Opt-in fuzzy tier: also group same-type entities whose "
        "normalized names reach this SequenceMatcher ratio. Off by default — "
        "exact normalized-name/alias collisions only.",
    )
    spelling_variants: bool = Field(
        default=False,
        description="Also group same-type entities whose names are the same name written differently "
        "(old spelling, accents, the usual abbreviations, titles; kg.entity.variant-spellings-proposed). "
        "These are proposed for review, never merged: with apply this is refused.",
    )
    propose: bool = Field(
        default=False,
        description="Put each planned pair into the entity review queue (/api/kg/review/pairs) for a person "
        "to accept or reject, instead of merging. A pair already queued, accepted or rejected is skipped.",
    )


class EntityDedupeResponse(BaseModel):
    dry_run: bool
    entity_count: int = Field(description="Live (unmerged, unrejected) entities scanned.")
    groups: list[EntityDedupeGroup]
    duplicates_found: int = Field(description="Entities the plan would absorb.")
    merges_applied: int = 0
    proposals_queued: int = Field(default=0, description="Pairs put into the review queue by `propose`.")


def _dedupe_group_payload(group: EntityMergeGroup) -> EntityDedupeGroup:
    return EntityDedupeGroup(
        survivor_id=group.survivor.id,
        survivor_name=group.survivor.canonical_name,
        entity_type=group.survivor.entity_type.value,
        absorbed_ids=[e.id for e in group.absorbed],
        absorbed_names=[e.canonical_name for e in group.absorbed],
        basis=group.basis,
        similarity=group.similarity,
    )


@router.post(
    "/dedupe",
    response_model=EntityDedupeResponse,
    summary="Plan (dry-run) or apply batch entity dedupe via audited merges",
    description=(
        "Groups same-type entities by normalized canonical name and alias "
        "collision (plus an opt-in similarity tier) and either returns the "
        "merge plan (default) or executes it — every merge going through the "
        "audited, undoable entity.merge action, one action row per "
        "group. Cross-type merges are structurally impossible; rejected and "
        "already-merged entities never participate; only unreviewed entities "
        "are absorbed unless include_reviewed is set. (#4508)"
    ),
)
@off_loop
def dedupe_entities(
    request: EntityDedupeRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> EntityDedupeResponse:
    from fichero_server.knowledge.dedupe import plan_entity_dedupe

    if request.apply and (request.spelling_variants or request.propose):
        raise HTTPException(
            status_code=422,
            detail="spelling variants are proposed for a person to review, never merged in bulk; "
            "and propose and apply are two different requests",
        )
    entities = list(db.query(KnowledgeEntity))
    live_count = sum(
        1
        for e in entities
        if e.merged_into_id is None and e.curation_state != EntityCurationState.rejected
    )
    plan = plan_entity_dedupe(
        entities,
        # A person decides each proposed pair, so curated entities are proposed like any other.
        include_reviewed=request.include_reviewed or request.spelling_variants,
        min_similarity=request.min_similarity,
        spelling_variants=request.spelling_variants,
    )
    groups = [_dedupe_group_payload(group) for group in plan]
    proposals_queued = _propose_pairs(db, plan, ctx) if request.propose else 0
    merges_applied = 0
    if request.apply:
        for group in groups:
            result = registry.invoke(
                db,
                "entity.merge",
                {
                    "absorbing_entity_id": group.survivor_id,
                    "absorbed_entity_ids": group.absorbed_ids,
                    # The absorbed spellings become aliases so no name form
                    # (e.g. the accented 'Quibdó') is lost to search.
                    "merged_aliases": [
                        name
                        for name in group.absorbed_names
                        if name != group.survivor_name
                    ],
                    "merged_description": None,
                },
                ctx,
            )
            group.audit_id = result.result["id"]
            merges_applied += 1
    return EntityDedupeResponse(
        dry_run=not request.apply,
        entity_count=live_count,
        groups=groups,
        duplicates_found=sum(len(group.absorbed_ids) for group in groups),
        merges_applied=merges_applied,
        proposals_queued=proposals_queued,
    )


def _propose_pairs(db: Database, plan: list[EntityMergeGroup], ctx: ActionContext) -> int:
    """Each direct pair of the plan (`direct_pairs`: two entities whose own names match) into the review queue
    through `review.queue`, unless that pair was ever queued before (pending, accepted or rejected: a person's
    decision is remembered)."""
    from fichero_server.knowledge.dedupe import BASIS_SPELLING, direct_pairs
    from fichero_server.models.knowledge import EntityMatchCandidate

    seen = {frozenset((c.survivor_entity_id, c.candidate_entity_id)) for c in db.query(EntityMatchCandidate)}
    why = {BASIS_SPELLING: "the same name written differently", "normalized-name": "the same name",
           "alias-collision": "a name both hold"}
    queued = 0
    for group in plan:
        for keep, other, basis, score in direct_pairs(group):
            if frozenset((keep.id, other.id)) in seen:
                continue
            registry.invoke(db, "review.queue", {
                "survivor_entity_id": keep.id, "candidate_entity_id": other.id,
                "method": "name_variant" if basis == BASIS_SPELLING else "duplicate_name",
                "score": score,
                "reason": f"{other.canonical_name!r} and {keep.canonical_name!r}: {why[basis]}",
            }, ctx)
            seen.add(frozenset((keep.id, other.id)))
            queued += 1
    return queued


@router.get(
    "/authority/settings",
    response_model=ExternalAuthoritySettings,
    summary="Read the app-wide external-authority opt-in",
)
async def get_external_authority_settings(
    db: Database = Depends(get_library_database),
) -> ExternalAuthoritySettings:
    return ExternalAuthoritySettings(external_authority_enabled=_external_authority_enabled(db))


@router.put(
    "/authority/settings",
    response_model=ExternalAuthoritySettings,
    summary="Set the app-wide external-authority opt-in",
)
async def put_external_authority_settings(
    body: ExternalAuthoritySettings,
    _owner: None = Depends(_require_owner_or_bootstrap),
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> ExternalAuthoritySettings:
    from pathlib import Path

    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    registry.invoke(
        db, "kg.set_external_authority_enabled", body.model_dump(mode="json"), ctx
    )
    return body


@router.post(
    "/authority/refresh",
    response_model=KGGraphListResponse,
    summary="Explicitly refresh local Wikidata authority snapshots",
    description="Outbound network is attempted only by this explicitly requested, opt-in endpoint.",
)
async def refresh_external_authority(
    body: AuthorityRefreshRequest,
    db: Database = Depends(get_library_database_for_write),
) -> KGGraphListResponse:
    if not _external_authority_enabled(db):
        raise HTTPException(status_code=403, detail="External authority refresh is disabled")
    snapshots = _cache_authority_snapshots(
        db, await _fetch_authority_snapshots(body.query, body.limit, body.authorities)
    )
    return KGGraphListResponse(
        items=[snapshot.model_dump(mode="json") for snapshot in snapshots], count=len(snapshots)
    )


class LinkAuthorityParams(BaseModel):
    """``entity.link_authority`` params (#4829). Same fields as
    ``AuthorityLinkRequest`` -- kept as a separate model (not a reuse of the
    request type) the same way every other action here pairs its own Params
    class with the route's own Request model, even when the fields match.
    """

    entity_id: str = Field(min_length=1)
    authority: LinkableAuthority
    authority_id: str = Field(min_length=1)


def link_authority_impl(
    db: Database, params: LinkAuthorityParams, actor: str = "human", provenance_kind=None,
) -> dict[str, Any]:
    """Confirm + persist one entity-to-authority link. Extracted verbatim
    from the former bare route body (#4829) -- same lookups, same metadata
    write; returns the record the inspector's curation history lists (the
    action stores it in its `ActionAudit` row).

    #4843: `created_by` is now `actor` (`ctx.actor`), not the literal
    `"human"` this route used to always record. The earlier reasoning here
    -- "this operation's own meaning is 'a human confirmed this', not
    'whoever's credential made the call'" -- no longer holds now that
    `entity.link_authority` is reachable by agents through
    `POST /api/actions/invoke` (7523bcf95): an agent-confirmed match is a
    real, common case the hardcoded string actively misrepresented. See
    `docs/contributor_manual/specs/harness/audited-action-layer.md`'s
    `audit.actor-attribution-is-real-not-hardcoded` for the full reasoning,
    recorded there so this is not re-litigated the next time someone reads
    this docstring.
    """
    entity = db.get(KnowledgeEntity, params.entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail=f"Entity not found: {params.entity_id}")
    from fichero_server.knowledge.authorities import AuthorityIdRefused, normalise

    try:
        # One spelling of an identifier (maps D2): a URI form is read back to the id; one that
        # fits no pattern of its authority is refused, never stored as given.
        params = params.model_copy(update={"authority_id": normalise(params.authority, params.authority_id)})
    except AuthorityIdRefused as refusal:
        raise HTTPException(status_code=422, detail=str(refusal)) from refusal
    snapshot = next(
        (row for row in db.query(AuthoritySnapshot)
         if row.authority == params.authority and row.authority_id == params.authority_id),
        None,
    )
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Authority snapshot not found; refresh it first")
    # A chosen link is a `same_as` typed link to the canonical URI (maps D3): maker, certainty,
    # time, several per entity -- not a dict in metadata, which is migrated on open and not read.
    from fichero_server.knowledge.authorities import link_entity
    from fichero_server.models.knowledge import ProvenanceKind

    from fichero_server.knowledge.authorities import DIFFERENT_FROM, SAME_AS, same_as_links

    link = {"authority": snapshot.authority, "authority_id": snapshot.authority_id}
    maker = provenance_kind or ProvenanceKind.human
    # The candidates as they stood when the choice was made: its namesakes at the SAME authority
    # are rejected by this choice (an entity is one Pleiades place), remembered and not offered
    # again. Other authorities' candidates stay proposed -- several gazetteers per entity (D3).
    namesakes = [row for row in _external_authority_candidates(db, entity.id)
                 if row["authority"] == snapshot.authority and row["state"] == "proposed"
                 and row["authority_id"] != snapshot.authority_id]
    live_before = {row.id for kind in (SAME_AS, DIFFERENT_FROM) for row in same_as_links(db, entity.id, kind)}
    chosen = link_entity(db, entity.id, snapshot.authority, snapshot.authority_id,
                         provenance_kind=maker, created_by=actor)
    # Choosing what was rejected earlier withdraws the rejection: the person's latest word stands.
    withdrawn: list[str] = []
    for earlier in same_as_links(db, entity.id, DIFFERENT_FROM):
        if earlier.to_id == chosen.to_id:
            earlier.deleted_at = utc_now()
            db.save(earlier)
            withdrawn.append(earlier.id)
    rejected = [
        link_entity(db, entity.id, row["authority"], row["authority_id"], provenance_kind=maker,
                    created_by=actor, note=f"another candidate was chosen: {chosen.to_id}",
                    link_type=DIFFERENT_FROM).to_id
        for row in namesakes
    ]
    if rejected:
        link["rejected"] = rejected
    # What this step made and withdrew, so taking it back (`entity.unlink_authority`) touches only that.
    live_after = {row.id for kind in (SAME_AS, DIFFERENT_FROM) for row in same_as_links(db, entity.id, kind)}
    link["created_link_ids"] = sorted(live_after - live_before)
    link["withdrawn_link_ids"] = withdrawn
    entity.updated_at = utc_now()
    db.save(entity)
    return _record(
        EntityMergeOperationType.authority_link, [], entity.id, {"authority_link": link}, actor, utc_now()
    )


@router.post(
    "/authority/link",
    response_model=EntityAuditResponse,
    summary="Confirm and persist an entity-to-authority link",
)
async def link_external_authority(
    body: AuthorityLinkRequest,
    db: Database = Depends(get_library_database_for_write),
) -> EntityAuditResponse:
    # Thin caller of `entity.link_authority` (#4829) -- same URL, same
    # request/response shape as before this went through the audited action
    # layer. Registering it there is what makes it reachable via
    # `/api/actions/invoke` (agent/CLI/MCP), produce an `ActionAudit` row,
    # and be visible to `entity.purge_nlp_draft`'s independent-touch check.
    #
    # A plain comment, not a docstring: FastAPI copies a route function's
    # `__doc__` verbatim into the OpenAPI `description` field, and the
    # "same request/response, Swift must not notice" requirement for this
    # change rules that out too (confirmed via `build_openapi_schema()`).
    #
    # `ActionContext` is built directly here, NOT via `Depends(action_context)`
    # -- that dependency adds two new optional request headers
    # (`X-Fichero-Origin-Window`/`X-Fichero-Client`) to this route's OpenAPI
    # operation (also confirmed: adding it produced a real, if harmless,
    # diff; removing it produced none). `actor` stays the literal `"human"`
    # this route always recorded (see `link_authority_impl`'s docstring);
    # `library_path` comes from the already-open `db` handle, the same
    # derivation `emit_workflow_kg_changes_for_db` uses, needing no header.
    from pathlib import Path

    ctx = ActionContext(actor="human", library_path=str(Path(db.path).parent))
    result = registry.invoke(
        db,
        "entity.link_authority",
        {
            "entity_id": body.entity_id,
            "authority": body.authority,
            "authority_id": body.authority_id,
        },
        ctx,
    )
    return EntityAuditResponse.model_validate(result.result)


# ---------------------------------------------------------------------------
# Wikidata enrichment (#3757 follow-on) — import external statements as claims
# ---------------------------------------------------------------------------
#
# Builds on the authority-link seam above: once an entity is linked to a
# Wikidata QID (metadata["authority_links"]), the user can fetch that QID's
# statements and import selected ones as Fichero claims. The claims are marked
# WIKIDATA-SOURCED (created_by + metadata.authority), never given a
# source_document_id — "Wikidata says" must never masquerade as "the diary says".


class EnrichPreviewRequest(BaseModel):
    entity_id: str = Field(min_length=1)
    qid: str | None = Field(
        default=None,
        description="Wikidata QID to enrich from. Defaults to the entity's "
        "linked Wikidata authority id.",
    )


class WikidataStatementModel(BaseModel):
    property_id: str
    property_label: str
    value_label: str
    value_qid: str | None = None
    value_url: str | None = None
    statement_id: str


class EnrichPreviewResponse(BaseModel):
    entity_id: str
    qid: str
    endpoint: str
    subject_label: str
    statements: list[WikidataStatementModel]


class EnrichImportStatement(BaseModel):
    property_id: str
    property_label: str
    value_label: str
    value_qid: str | None = None
    value_url: str | None = None


class EnrichImportRequest(BaseModel):
    entity_id: str = Field(min_length=1)
    qid: str = Field(min_length=1)
    statements: list[EnrichImportStatement] = Field(min_length=1)


class EnrichImportResponse(BaseModel):
    entity_id: str
    imported: int
    claim_ids: list[str] = Field(default_factory=list)


def _resolve_wikidata_qid(db: Database, entity: KnowledgeEntity, explicit_qid: str | None) -> str:
    """The QID to enrich from: an explicit one, else the linked Wikidata id (its `same_as` link)."""
    from fichero_server.knowledge.authorities import authority_links_of

    if explicit_qid:
        return explicit_qid.strip()
    for link in authority_links_of(db, entity.id):
        if link["authority"] == "wikidata":
            return link["authority_id"]
    raise HTTPException(
        status_code=422,
        detail="No Wikidata QID: link this entity to a Wikidata authority first, "
        "or pass an explicit qid.",
    )


@router.post(
    "/enrich/preview",
    response_model=EnrichPreviewResponse,
    summary="Fetch a linked entity's Wikidata statements for review",
    description="Opt-in outbound network, gated by the same external-authority "
    "switch as /authority/refresh. Returns statements only — nothing is written.",
)
async def enrich_preview(
    body: EnrichPreviewRequest,
    db: Database = Depends(get_library_database),
) -> EnrichPreviewResponse:
    from fichero_server.knowledge.wikidata_enrich import fetch_statements_sparql
    from fichero_server.api.routes.system.settings import resolve_selected_endpoint
    from fichero_server.db.app import get_app_db

    if not _external_authority_enabled(db):
        raise HTTPException(status_code=403, detail="External authority enrichment is disabled")
    entity = db.get(KnowledgeEntity, body.entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail=f"Entity not found: {body.entity_id}")
    qid = _resolve_wikidata_qid(db, entity, body.qid)
    endpoint = resolve_selected_endpoint(get_app_db())
    try:
        statements = await fetch_statements_sparql(qid, endpoint)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — surface a clear, non-silent error
        raise HTTPException(
            status_code=502, detail=f"Wikidata enrichment failed: {exc}"
        ) from exc
    return EnrichPreviewResponse(
        entity_id=entity.id,
        qid=qid,
        endpoint=endpoint,
        subject_label=entity.canonical_name,
        statements=[
            WikidataStatementModel(**stmt.model_dump(), statement_id=stmt.statement_id)
            for stmt in statements
        ],
    )


def enrich_import_impl(db: Database, body: "EnrichImportRequest") -> EnrichImportResponse:
    """Import selected (already-fetched) Wikidata statements as WIKIDATA-
    SOURCED claims (#4831, batch 4). Extracted verbatim from the former bare
    route body -- no network call here: `body.statements` were already
    fetched by the separate, by-design `enrich_preview` route (its own
    outbound network is the opt-in gate this pipeline is built around); this
    function only writes claims from data the caller already has.
    """
    from fichero_server.api.routes.claim import claims, requests as claim_requests
    from fichero_server.knowledge.wikidata_enrich import (
        WikidataStatement,
        statement_to_claim_text,
    )
    from fichero_server.models.knowledge import ProvenanceKind

    entity = db.get(KnowledgeEntity, body.entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail=f"Entity not found: {body.entity_id}")
    source_url = f"https://www.wikidata.org/wiki/{body.qid}"
    claim_ids: list[str] = []
    for item in body.statements:
        stmt = WikidataStatement(**item.model_dump())
        claim = claims.create_claim_impl(
            db,
            claim_requests.ClaimCreateRequest(
                text=statement_to_claim_text(entity.canonical_name, stmt),
                # WIKIDATA-SOURCED: no source_document_id — this is an external
                # assertion, not something read in this corpus.
                source_document_id=None,
                source_ref=stmt.value_url or source_url,
                entity_ids=[entity.id],
                created_by="wikidata",
                # #4869: an external-import claim, not a workflow-extracted
                # or human/agent-asserted one -- its own closed value, set
                # here at the ONE place this pipeline creates claims.
                provenance_kind=ProvenanceKind.external_import,
                confidence_source="wikidata",
                subject_canonical=entity.canonical_name,
                subject_entity_id=entity.id,
                predicate_verb=stmt.property_label,
                object_phrase=stmt.value_label,
                metadata={
                    "authority": "wikidata",
                    "authority_id": body.qid,
                    "property_id": stmt.property_id,
                    "value_qid": stmt.value_qid,
                    "source_url": source_url,
                },
            ),
        )
        claim_ids.append(claim.id)
    return EnrichImportResponse(
        entity_id=entity.id, imported=len(claim_ids), claim_ids=claim_ids
    )


@router.post(
    "/enrich/import",
    response_model=EnrichImportResponse,
    summary="Import selected Wikidata statements as WIKIDATA-SOURCED claims",
)
async def enrich_import(
    body: EnrichImportRequest,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> EnrichImportResponse:
    # Built directly from this route's OWN already-declared params, not
    # `Depends(action_context)` -- that dependency adds two NEW header
    # parameters (X-Fichero-Origin-Window, X-Fichero-Client) to this
    # operation's OpenAPI schema, one of the three traps
    # `audit.wrapping-a-route-preserves-its-openapi-surface` names.
    from pathlib import Path

    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    result = registry.invoke(db, "entity.enrich_import", body.model_dump(mode="json"), ctx)
    return EnrichImportResponse.model_validate(result.result)


# ---------------------------------------------------------------------------
# Action layer registration (EPIC #1848 keystone #2013) — entity.merge pilot
# ---------------------------------------------------------------------------
#
# entity.merge is exhibit A: the action WRAPS the proven `merge_entities_impl`
# algorithm above (iterate-not-replace) and routes through `registry.invoke`,
# which writes the generic ActionAudit + emits the same `entity.merged` change
# event. Its inverse, entity.unmerge, reuses `undo_entity_operation_impl` — the
# exact reversal the existing /audit/{id}/undo route uses. The original typed
# routes above are untouched and stay green; the action is the *additional*
# uniform path that chat tools / App Intents / tests drive via
# POST /api/actions/invoke.

from fichero_server.actions.registry import action, ActionContext, ChangeSpec, registry  # noqa: E402


@action(
    "entity.enrich_import",
    EnrichImportRequest,
    domains=["entity", "claim"],
    # No true inverse exists to register: a real undo would need to delete
    # every one of `response.claim_ids` in one operation, and no batch
    # "delete N claims" action exists today (`claim.delete` inverts exactly
    # one claim). Building that batch-delete/inverse pair is new capability,
    # not this route's minimal registry-wrapping -- so this stays
    # undoable=False, same honest gap `entity.batch_curation`/
    # `claim.batch_curation` already have for the same reason.
    undoable=False,
)
def _action_enrich_import(
    db: Database, params: EnrichImportRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    response = enrich_import_impl(db, params)
    spec = ChangeSpec(
        domains=["claim"],
        target_ids=response.claim_ids,
        # No `before`: this only CREATES claims, nothing existing is
        # touched (mirrors claim.create's own after-only ChangeSpec shape).
        after={"claim_ids": response.claim_ids, "entity_id": response.entity_id},
        emit_type="claim.updated" if response.claim_ids else None,
        claim_ids=response.claim_ids,
        entity_ids=[response.entity_id],
    )
    return response.model_dump(mode="json"), spec


class UnmergeEntitiesParams(BaseModel):
    """Params for entity.unmerge — the inverse of entity.merge."""

    audit_id: str = Field(description="Id of the merge or split action row to reverse")


def _snapshot_entities(db: Database, entity_ids: list[str]) -> dict[str, Any]:
    """JSON-able snapshot of the named entities (existing ones only)."""
    snap: dict[str, Any] = {}
    for eid in entity_ids:
        ent = db.get(KnowledgeEntity, eid)
        if ent is not None:
            snap[eid] = ent.model_dump(mode="json")
    return snap


def _invert_merge(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Derive the inverse action from a merge audit's after-payload (rows written before the
    `EntityMergeAudit` table's writes stopped carry its id as `entity_merge_audit_id`)."""
    if not after:
        return None
    merge_audit_id = after.get("audit_id") or after.get("entity_merge_audit_id")
    if not merge_audit_id:
        return None
    return ("entity.unmerge", {"audit_id": merge_audit_id})


def _invert_unmerge(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not after:
        return None
    target_entity_id = after.get("target_entity_id")
    source_entity_ids = after.get("source_entity_ids")
    if not target_entity_id or not source_entity_ids:
        return None
    return (
        "entity.merge",
        {
            "absorbing_entity_id": target_entity_id,
            "absorbed_entity_ids": source_entity_ids,
        },
    )


@action(
    "entity.merge",
    EntityMergeRequest,
    domains=["entity", "claim"],
    undoable=True,
    invert=_invert_merge,
)
def _action_merge_entities(
    db: Database, params: EntityMergeRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    # Capture before-state of every touched entity BEFORE the impl mutates.
    touched = [params.absorbing_entity_id, *params.absorbed_entity_ids]
    before = _snapshot_entities(db, touched)
    record, entity_ids, repointed_claim_ids = merge_entities_impl(db, params, ctx.actor)
    audit_id = _new_audit_id()
    after = {
        "audit_id": audit_id,
        "record": record,
        "entities": _snapshot_entities(db, entity_ids),
    }
    spec = ChangeSpec(
        domains=["entity", "claim"],
        target_ids=entity_ids,
        before=before,
        after=after,
        audit_id=audit_id,
        emit_type="entity.merged",
        entity_ids=entity_ids,
        claim_ids=repointed_claim_ids,
    )
    return _record_response(audit_id, record, reversal_id=audit_id), spec


@action(
    "entity.unmerge",
    UnmergeEntitiesParams,
    domains=["entity", "claim"],
    undoable=True,
    invert=_invert_unmerge,
)
def _action_unmerge_entities(
    db: Database, params: UnmergeEntitiesParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    undo = undo_entity_operation_impl(db, params.audit_id, ctx.actor)
    entity_ids = [undo["target_entity_id"], *undo["source_entity_ids"]]
    audit_id = _new_audit_id()
    spec = ChangeSpec(
        domains=["entity", "claim"],
        target_ids=entity_ids,
        after={
            "audit_id": audit_id,
            "record": undo,
            "target_entity_id": undo["target_entity_id"],
            "source_entity_ids": undo["source_entity_ids"],
        },
        audit_id=audit_id,
        emit_type="entity.split",
        entity_ids=entity_ids,
    )
    return _record_response(audit_id, undo, reversal_id=params.audit_id), spec


@action(
    "entity.split",
    EntitySplitRequest,
    domains=["entity"],
    # `undo_entity_operation_impl` (backing `entity.unmerge`) ALREADY
    # handles `operation_type == split` (mirrors merge) -- undo is real
    # here, unlike `entity.link_authority`.
    undoable=True,
    # Identical shape to merge's own invert: both write `after["audit_id"]`, and
    # `entity.unmerge` dispatches on the record's own `operation_type` -- one invert function
    # correctly serves both actions, no `_invert_split` needed.
    invert=_invert_merge,
)
def _action_split_entity(
    db: Database, params: "EntitySplitRequest", ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    record = split_entity_impl(db, params, ctx.actor)
    entity_ids = [record["target_entity_id"], *record["source_entity_ids"]]
    audit_id = _new_audit_id()
    spec = ChangeSpec(
        domains=["entity"],
        target_ids=entity_ids,
        after={"audit_id": audit_id, "record": record},
        audit_id=audit_id,
        emit_type="entity.split",
        entity_ids=entity_ids,
    )
    return _record_response(audit_id, record, reversal_id=audit_id), spec


class UnlinkAuthorityParams(BaseModel):
    """Params for entity.unlink_authority: the typed links one link step made and the ones it withdrew."""

    entity_id: str = Field(min_length=1)
    created_link_ids: list[str] = Field(default_factory=list)
    withdrawn_link_ids: list[str] = Field(default_factory=list)


def _invert_link_authority(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    link = (((after or {}).get("record") or {}).get("alias_changes") or {}).get("authority_link")
    if not isinstance(link, dict) or "created_link_ids" not in link:
        return None
    return ("entity.unlink_authority", {
        "entity_id": (after["record"] or {}).get("target_entity_id"),
        "created_link_ids": link["created_link_ids"],
        "withdrawn_link_ids": link["withdrawn_link_ids"],
    })


@action(
    "entity.unlink_authority",
    UnlinkAuthorityParams,
    domains=["entity"],
    undoable=False,
)
def _action_unlink_authority(
    db: Database, params: UnlinkAuthorityParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.models.typed_links import TypedLink

    now = utc_now()
    for link_id in params.created_link_ids:
        link = db.get(TypedLink, link_id)
        if link is not None and link.from_id == params.entity_id and link.deleted_at is None:
            link.deleted_at = now
            db.save(link)
    for link_id in params.withdrawn_link_ids:
        link = db.get(TypedLink, link_id)
        if link is not None and link.from_id == params.entity_id:
            link.deleted_at = None
            db.save(link)
    entity = db.get(KnowledgeEntity, params.entity_id)
    if entity is not None:
        entity.updated_at = now
        db.save(entity)
    audit_id = _new_audit_id()
    record = _record(EntityMergeOperationType.authority_link, [], params.entity_id,
                     {"authority_unlink": params.model_dump(mode="json")}, ctx.actor, now)
    spec = ChangeSpec(
        domains=["entity"],
        target_ids=[params.entity_id],
        after={"audit_id": audit_id, "record": record},
        audit_id=audit_id,
        emit_type="entity.updated",
        entity_ids=[params.entity_id],
    )
    return _record_response(audit_id, record, reversal_id=None), spec


@action(
    "entity.link_authority",
    LinkAuthorityParams,
    domains=["entity"],
    # Taken back by `entity.unlink_authority`, which removes the links this step made and
    # restores the rejection it withdrew (#7819).
    undoable=True,
    invert=_invert_link_authority,
)
def _action_link_authority(
    db: Database, params: LinkAuthorityParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.api.routes.document.segments import provenance_kind_from_ctx

    record = link_authority_impl(db, params, ctx.actor, provenance_kind_from_ctx(ctx))
    audit_id = _new_audit_id()
    spec = ChangeSpec(
        domains=["entity"],
        target_ids=[params.entity_id],
        after={"audit_id": audit_id, "record": record},
        audit_id=audit_id,
        emit_type="entity.updated",
        entity_ids=[params.entity_id],
    )
    return _record_response(audit_id, record, reversal_id=None), spec


@action(
    "entity.batch_curation",
    BatchEntityCurationRequest,
    domains=["entity"],
    undoable=False,
)
def _action_batch_entity_curation(
    db: Database, params: "BatchEntityCurationRequest", ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    response = batch_set_entity_curation_state_impl(db, params)
    spec = ChangeSpec(
        domains=["entity"],
        target_ids=response.entity_ids,
        after={
            "curation_state": params.curation_state.value,
            "updated_ids": response.entity_ids,
        },
        emit_type="entity.updated" if response.entity_ids else None,
        entity_ids=response.entity_ids,
    )
    return response.model_dump(mode="json"), spec


@action(
    "entity.embed",
    _EmbedEntityRequest,
    domains=["entity"],
    # A derived-index refresh, not user data -- re-running it recomputes the
    # SAME vectors from the SAME entity fields, same reasoning
    # `triangulation.recompute`/`claim.embed` (#4831 batches 2/3) already
    # give for staying non-undoable.
    undoable=False,
)
def _action_embed_entities(
    db: Database, params: "_EmbedEntityRequest", ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    if params.entity_ids:
        entities = [db.get(KnowledgeEntity, eid) for eid in params.entity_ids]
        if missing := [
            eid for eid, entity in zip(params.entity_ids, entities) if entity is None
        ]:
            raise HTTPException(status_code=404, detail=f"Entity not found: {missing[0]}")
    else:
        entities = db.all(KnowledgeEntity)

    if not entities:
        result = {"embedded": 0, "table": KG_ENTITY_EMBEDDINGS_TABLE}
    else:
        embedded = _embed_entities_sync(db, entities)
        result = {"embedded": embedded, "table": KG_ENTITY_EMBEDDINGS_TABLE}
    spec = ChangeSpec(domains=["entity"], after=result)
    return result, spec


class SetExternalAuthorityEnabledParams(BaseModel):
    external_authority_enabled: bool = False


def _invert_set_external_authority_enabled(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if before is None:
        return None
    return ("kg.set_external_authority_enabled", before)


@action(
    "kg.set_external_authority_enabled",
    SetExternalAuthorityEnabledParams,
    domains=["kg"],
    undoable=True,
    invert=_invert_set_external_authority_enabled,
    owner_only=True,
    owner_scope="app",
)
def _action_set_external_authority_enabled(
    db: Database, params: SetExternalAuthorityEnabledParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    existing = db.get(LibrarySetting, _EXTERNAL_AUTHORITY_SETTING_ID)
    before = {"external_authority_enabled": existing.value == "true"} if existing else None
    db.save(
        LibrarySetting(
            id=_EXTERNAL_AUTHORITY_SETTING_ID,
            value="true" if params.external_authority_enabled else "false",
        )
    )
    after = {"external_authority_enabled": params.external_authority_enabled}
    spec = ChangeSpec(
        domains=["kg"],
        target_ids=[_EXTERNAL_AUTHORITY_SETTING_ID],
        before=before,
        after=after,
    )
    return after, spec


# Resolve forward refs in EntityAuditListResponse (declared in models.py with
# items: list["EntityAuditResponse"]). See #1144.
from fichero_server.models import EntityAuditListResponse  # noqa: E402

EntityAuditListResponse.model_rebuild(
    _types_namespace={"EntityAuditResponse": EntityAuditResponse}
)
