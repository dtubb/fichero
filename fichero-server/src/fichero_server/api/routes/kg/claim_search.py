"""Claim semantic search — embed + query + similar.

Ported from the deprecated ``/api/knowledge-graph/claims/semantic*`` and
``/api/knowledge-graph/claims/{id}/similar`` endpoints. Lives under
``/api/kg/claim-search`` so it groups with the rest of the KG surface
in OpenAPI codegen.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import request_actor
from fichero_server.api.main import whole_library_reader_only, get_library_database, get_library_database_for_write
from fichero_server.db import Database
from fichero_server.db.embeddings import KG_CLAIM_EMBEDDINGS_TABLE
from fichero_server.models import KGClaimSearchResponse, KGGraphListResponse
from fichero_server.models.knowledge import (
    ClaimCurationState,
    ClaimType,
    KnowledgeClaim,
)

router = APIRouter(dependencies=[Depends(whole_library_reader_only)], prefix="/kg/claim-search")

class EmbedClaimsResponse(BaseModel):
    embedded: int
    table: str


class _EmbedClaimRequest(BaseModel):
    claim_ids: list[str] | None = None


def _vector_similarity(row: dict) -> float:
    """Return a stable similarity score from LanceDB row metadata."""
    if row.get("_score") is not None:
        return float(row["_score"])
    distance = row.get("_distance")
    if distance is None:
        return 0.0
    value = 1.0 - (float(distance) ** 2) / 2.0
    return max(-1.0, min(1.0, value))


def _embed_claims_sync(db: Database, claims: list[KnowledgeClaim]) -> int:
    """CPU-bound work for embed_claims. Runs off the event loop."""
    return db.embed_claims(claims)


def search_claims_semantic_impl(
    *,
    db: Database,
    q: str,
    claim_type: ClaimType | None = None,
    curation_state: ClaimCurationState | None = None,
    limit: int = 20,
) -> KGClaimSearchResponse:
    """Shared semantic claim retrieval for the route and /api/search."""
    if KG_CLAIM_EMBEDDINGS_TABLE not in db._lance_tables():
        raise HTTPException(
            status_code=503,
            # In words, no route (`openapi.mcp.refusals-in-words`): an agent reads this as all it has to go on.
            detail=("The claims are not indexed for search by meaning yet: index the claims first, "
                    "then search again."),
        )

    try:
        query_vector = db._embed_text(q)  # type: ignore[attr-defined]
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Embedding generation failed: {exc}") from exc

    results = db.search_vectors(KG_CLAIM_EMBEDDINGS_TABLE, query_vector, limit=limit)
    # A GET never embeds the claims that lack a vector: it says how many, and a lane job does them
    # (`activity.read.claims-backfill-is-a-lane-job`).
    indexed = db._vector_table_stats(KG_CLAIM_EMBEDDINGS_TABLE)["indexed_count"]
    missing = max(0, db.count(KnowledgeClaim) - int(indexed))
    if missing:
        from fichero_server.importers.derivatives import queue_knowledge_backfill

        queue_knowledge_backfill(db, "claims")
    not_embedded = missing or None
    claim_ids = [r["id"] for r in results]
    if not claim_ids:
        return KGClaimSearchResponse(items=[], count=0, not_embedded=not_embedded)

    claims = {c.id: c for c in db.all(KnowledgeClaim) if c.id in claim_ids}
    score_map = {r["id"]: _vector_similarity(r) for r in results}
    items = [
        {**claims[cid].model_dump(), "similarity_score": score_map.get(cid, 0.0)}
        for cid in claim_ids
        if cid in claims
        and (claim_type is None or claims[cid].claim_type == claim_type)
        and (curation_state is None or claims[cid].curation_state == curation_state)
    ]
    return KGClaimSearchResponse(items=items, count=len(items), not_embedded=not_embedded)


@action(
    "claim.embed",
    _EmbedClaimRequest,
    domains=["claim"],
    # A derived-index refresh, not user data -- re-running it recomputes the
    # SAME vectors from the SAME claim text, the same reasoning
    # `triangulation.recompute` (#4831 batch 2) already gives for staying
    # non-undoable. Nothing here is a correction a person could "take back".
    undoable=False,
)
def _action_embed_claims(
    db: Database, params: "_EmbedClaimRequest", ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    if params.claim_ids:
        claims = [db.get(KnowledgeClaim, cid) for cid in params.claim_ids]
        claims = [c for c in claims if c is not None]
    else:
        claims = db.all(KnowledgeClaim)

    if not claims:
        result = {"embedded": 0, "table": KG_CLAIM_EMBEDDINGS_TABLE}
    else:
        embedded = _embed_claims_sync(db, claims)
        result = {"embedded": embedded, "table": KG_CLAIM_EMBEDDINGS_TABLE}
    spec = ChangeSpec(domains=["claim"], after=result)
    return result, spec


@router.post("/embed", response_model=EmbedClaimsResponse)
async def embed_claims(
    request: _EmbedClaimRequest | None = None,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> EmbedClaimsResponse:
    """Embed claims into LanceDB for semantic search.

    Runs the synchronous FastEmbed batch in a worker thread so the FastAPI
    event loop stays responsive — same fix as the entity-curation peer (#1004).
    """
    # #4831 batch 3: the actual embedding call moved into `claim.embed`'s
    # action body, so the WHOLE `registry.invoke` (audit write included)
    # runs off the event loop, not just the embedding call by itself. A `#`
    # comment, not a docstring addition -- extending the docstring here
    # would change this route's OpenAPI `description` (verified: it did,
    # caught via the in-memory schema diff before landing this).
    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))

    def _invoke():
        return registry.invoke(
            db,
            "claim.embed",
            (request or _EmbedClaimRequest()).model_dump(mode="json"),
            ctx,
        )

    result = await asyncio.to_thread(_invoke)
    return EmbedClaimsResponse(**result.result)


@router.get("", response_model=KGClaimSearchResponse, dependencies=[Depends(whole_library_reader_only)])
async def search_claims_semantic(
    q: str = Query(..., description="Natural language query"),
    claim_type: ClaimType | None = Query(default=None),
    curation_state: ClaimCurationState | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    db: Database = Depends(get_library_database),
) -> KGClaimSearchResponse:
    """Semantic claim search via LanceDB cosine similarity."""
    # In a thread: the query embed waits up to its bound (`activity.read.get-embeds-its-own-query`).
    return await asyncio.to_thread(
        search_claims_semantic_impl,
        db=db,
        q=q,
        claim_type=claim_type,
        curation_state=curation_state,
        limit=limit,
    )


@router.get("/{claim_id}/similar", response_model=KGGraphListResponse, dependencies=[Depends(whole_library_reader_only)])
async def find_similar_claims(
    claim_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    """Find claims similar to a given claim (excludes the claim itself)."""
    from fichero_server.knowledge.trash_visibility import visible_claims  # on first use: off the app import (#7225)
    # The database and LanceDB reads run in a thread (#5843): they wait on the transaction gate and the lancedb import.
    # A GET never runs a model (`activity.read.get-runs-no-model`): the claim's own STORED vector is the probe.
    def prepare():
        found = db.get(KnowledgeClaim, claim_id)
        return found, (db.stored_vector(KG_CLAIM_EMBEDDINGS_TABLE, claim_id) if found is not None else None)

    claim, query_vector = await asyncio.to_thread(prepare)
    if claim is None:
        raise HTTPException(status_code=404, detail=f"Claim not found: {claim_id}")
    if query_vector is None:
        raise HTTPException(status_code=503, detail="This claim isn't embedded yet.")

    def search():
        found = [r for r in db.search_vectors(KG_CLAIM_EMBEDDINGS_TABLE, query_vector, limit=limit + 1)
                 if r["id"] != claim_id]
        wanted = {r["id"] for r in found}
        return found, {c.id: c for c in visible_claims(db, [c for c in db.all(KnowledgeClaim) if c.id in wanted])}

    results, claim_map = await asyncio.to_thread(search)
    ids = [r["id"] for r in results]
    score_map = {r["id"]: _vector_similarity(r) for r in results}
    items = [
        {**claim_map[rid].model_dump(), "similarity_score": score_map.get(rid, 0.0)}
        for rid in ids
        if rid in claim_map
    ][:limit]
    return KGGraphListResponse(items=items, count=len(items))
