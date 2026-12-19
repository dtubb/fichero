"""NetworkX-backed KG analytics routes (#376).

Exposes the ``fichero_server.knowledge.graph`` module as HTTP endpoints:

- ``GET /api/kg/graph/centrality`` — top-k most central entities,
  optionally filtered by entity type.
- ``GET /api/kg/graph/cooccurrence/{entity_id}`` — neighbours of an
  entity in the co-occurrence graph, sorted by edge weight.
- ``GET /api/kg/graph/path?source=X&target=Y`` — shortest path
  between two entities through the directed claim graph.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from fichero_server.knowledge._common import stated_confidence, statement_band
from fichero_server.api.library_header import optional_library_path
from fichero_server.api.main import document_reader, entity_visible, get_library_database, whole_library_reader_only
from fichero_server.db import Database
from fichero_server.models import KGGraphListResponse
from fichero_server.models.knowledge import KnowledgeEntity
from fichero_server.core.off_loop import off_loop

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/kg/graph")


class CentralityRow(BaseModel):
    """One entity in the centrality ranking."""
    entity_id: str
    canonical_name: str
    degree: int
    betweenness: float
    eigenvector: float


@router.get(
    "/centrality",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=KGGraphListResponse,
    summary="Top-k entities by composite centrality",
    description=(
        "Ranks entities by degree + betweenness + eigenvector "
        "centrality (z-score normalised). Optionally filter to one "
        "EntityType to ask 'who is most central among the people' "
        "vs 'which places connect the most claims'. (#376)"
    ),
)
async def centrality(
    top_k: int = Query(default=20, ge=1, le=200),
    entity_type: str | None = Query(
        default=None,
        description="Filter to one EntityType (person/location/...).",
    ),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    from fichero_server.knowledge.graph import build_full_cooccurrence, centrality as compute_centrality

    g = build_full_cooccurrence(db)
    scores = compute_centrality(g, top_k=top_k, only_type=entity_type)
    rows = [
        CentralityRow(
            entity_id=s.entity_id,
            canonical_name=s.canonical_name,
            degree=s.degree,
            betweenness=s.betweenness,
            eigenvector=s.eigenvector,
        )
        for s in scores
    ]
    return KGGraphListResponse(items=rows, count=len(rows))


class CooccurrenceNeighbour(BaseModel):
    """One entity adjacent to the query entity in the co-occurrence graph."""
    entity_id: str
    canonical_name: str
    entity_type: str
    weight: int  # number of shared source documents


@router.get(
    "/cooccurrence/{entity_id}",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=KGGraphListResponse,
    summary="Co-occurrence neighbours of an entity",
    description=(
        "Returns every other entity that shares a source document "
        "with the target, sorted by descending co-occurrence count. "
        "Use case: 'who appears alongside Eugenio Córdoba in the "
        "archive?' (#376)"
    ),
)
async def cooccurrence_neighbours(
    entity_id: str,
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    from fichero_server.knowledge.graph import build_full_cooccurrence, NODE_NAME, NODE_TYPE

    g = build_full_cooccurrence(db)
    if entity_id not in g:
        raise HTTPException(status_code=404, detail=f"Entity not found in graph: {entity_id}")

    rows = []
    for other in g.neighbors(entity_id):
        attrs = g.nodes[other]
        rows.append(CooccurrenceNeighbour(
            entity_id=other,
            canonical_name=attrs.get(NODE_NAME, ""),
            entity_type=attrs.get(NODE_TYPE, ""),
            weight=g[entity_id][other]["weight"],
        ))
    rows.sort(key=lambda r: -r.weight)
    return KGGraphListResponse(items=rows, count=len(rows))


class PathResponse(BaseModel):
    """Shortest path between two entities as a list of entity IDs."""
    source_id: str
    target_id: str
    path: list[str]
    length: int  # path length in edges; 0 means no path


class GraphMetricsResponse(BaseModel):
    """Library-wide KG counts + averages. Drives the inspector summary."""
    entity_count: int
    claim_count: int
    annotation_count: int
    note_count: int
    interpretation_count: int
    document_citation_count: int
    project_count: int
    avg_claims_per_entity: float
    avg_entities_per_claim: float


@router.get(
    "/metrics",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=GraphMetricsResponse,
    summary="Library-wide KG metrics (counts + averages)",
    description=(
        "One-call summary for the KG sidebar overview. Ported from "
        "the now-deprecated /api/graph/metrics into the canonical "
        "/api/kg namespace with the modern model shapes. (#919 5b)"
    ),
)
@off_loop
def metrics(
    db: Database = Depends(get_library_database),
) -> GraphMetricsResponse:
    from fichero_server.models.hermeneutics import Interpretation
    from fichero_server.models.knowledge import (
        Annotation,
        DocumentCitation,
        KnowledgeClaim,
        KnowledgeEntity,
        Note,
        Project,
    )

    from fichero_server.knowledge.trash_visibility import (
        trashed_document_ids,
        visible_annotations,
        visible_claims,
        visible_entities,
        visible_notes,
    )

    trashed = trashed_document_ids(db)
    every_claim = db.query(KnowledgeClaim)
    entities = visible_entities(db, db.query(KnowledgeEntity), trashed, every_claim)
    claims = visible_claims(db, every_claim, trashed)

    total_claim_links_per_entity = sum(1 for c in claims for _ in (c.entity_ids or []))
    avg_cpe = (
        (total_claim_links_per_entity / len(entities)) if entities else 0.0
    )
    avg_epc = (
        (total_claim_links_per_entity / len(claims)) if claims else 0.0
    )

    return GraphMetricsResponse(
        entity_count=len(entities),
        claim_count=len(claims),
        annotation_count=len(visible_annotations(db, db.query(Annotation), trashed)),
        note_count=len(visible_notes(db, db.query(Note), trashed)),
        interpretation_count=len(db.query(Interpretation)),
        document_citation_count=len(db.query(DocumentCitation)),
        project_count=len(db.query(Project)),
        avg_claims_per_entity=round(avg_cpe, 2),
        avg_entities_per_claim=round(avg_epc, 2),
    )


class TraverseNode(BaseModel):
    id: str
    type: str  # "entity" or "claim"
    label: str
    depth: int
    metadata: dict | None = None


class TraverseEdge(BaseModel):
    source: str
    target: str
    type: str
    depth: int


class TraverseResponse(BaseModel):
    entity_id: str
    nodes: list[TraverseNode]
    edges: list[TraverseEdge]
    max_depth: int
    truncated: bool = False  # True when the walk stopped at TRAVERSE_NODE_LIMIT nodes


#: The most nodes one traversal returns; a walk that meets more stops and sets `truncated`.
TRAVERSE_NODE_LIMIT = 5000


@router.get(
    "/traverse/{entity_id}",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=TraverseResponse,
    summary="BFS traversal — entity neighbourhood",
    description=(
        "Breadth-first walk from the entity through its claims and "
        "claim-linked relations, up to ``max_depth`` hops. Use for the "
        "SwiftUI force-directed neighbourhood view (#902). Ported "
        "from the now-deprecated /api/graph/traverse — same shape, "
        "lives under the canonical /api/kg/graph namespace. (#919 5b)"
    ),
)
@off_loop
def traverse(
    entity_id: str,
    max_depth: int = Query(default=2, ge=1, le=5),
    include_claims: bool = Query(default=True),
    db: Database = Depends(get_library_database),
) -> TraverseResponse:
    from fichero_server.knowledge.trash_visibility import live_claims
    from fichero_server.models.knowledge import (
        KnowledgeClaim,
        KnowledgeClaimLink,
        KnowledgeEntity,
    )

    root = db.get(KnowledgeEntity, entity_id)
    if root is None:
        raise HTTPException(404, f"Entity not found: {entity_id}")

    visited: set[str] = {entity_id}
    nodes: list[TraverseNode] = [
        TraverseNode(
            id=root.id, type="entity", label=root.canonical_name,
            depth=0,
            metadata={
                "entity_type": (
                    root.entity_type.value
                    if hasattr(root.entity_type, "value")
                    else str(root.entity_type)
                ),
                "aliases": root.aliases or [],
            },
        )
    ]
    edges: list[TraverseEdge] = []
    # Breadth first, one depth at a time: the links of a whole depth's nodes and the statements they point at are read in two
    # queries, and only a NAME is asked for the statements mentioning it (a statement's id is never a name's, so asking for
    # each statement was an empty query a node: 1,841 queries for a busy name at depth 2, perf-optimize 2026-11-27).
    frontier: list[str] = [entity_id]  # only the root, at depth 0, is a name

    cut = False
    for current_depth in range(max_depth):
        if not frontier or cut:
            break
        links_of: dict[str, list[KnowledgeClaimLink]] = {}
        for link in db.query_in(KnowledgeClaimLink, "claim_id", frontier):
            links_of.setdefault(link.claim_id, []).append(link)
        targets = {
            c.id: c for c in live_claims(db.query_in(KnowledgeClaim, "id", [link.related_claim_id for links in links_of.values() for link in links]))
        }
        next_frontier: list[str] = []
        for current_id in frontier:
            if cut:
                break
            if include_claims and current_depth == 0:
                room = max(TRAVERSE_NODE_LIMIT - len(nodes), 0)
                claim_ids = db.claim_ids_mentioning([current_id], room + 1)
                if len(claim_ids) > room:
                    cut = True
                    claim_ids = claim_ids[:room]
                position = {cid: i for i, cid in enumerate(claim_ids)}
                for claim in sorted(live_claims(db.query_in(KnowledgeClaim, "id", claim_ids)), key=lambda c: position[c.id]):
                    if claim.id not in visited:
                        visited.add(claim.id)
                        nodes.append(TraverseNode(
                            id=claim.id, type="claim", label=claim.text[:120],
                            depth=current_depth + 1,
                            metadata={
                                "epistemic_status": (
                                    claim.epistemic_status.value
                                    if claim.epistemic_status
                                    else None
                                ),
                            },
                        ))
                        next_frontier.append(claim.id)
                    edges.append(TraverseEdge(
                        source=current_id, target=claim.id,
                        type="mentioned_in", depth=current_depth + 1,
                    ))

            # Walk claim-to-claim links one hop further.
            for link in links_of.get(current_id, []):
                if link.related_claim_id in visited:
                    continue
                if len(nodes) >= TRAVERSE_NODE_LIMIT:
                    cut = True
                    break
                target = targets.get(link.related_claim_id)
                if target is None:
                    continue
                visited.add(target.id)
                nodes.append(TraverseNode(
                    id=target.id, type="claim", label=target.text[:120],
                    depth=current_depth + 1,
                    metadata={
                        "relation": link.relation_type.value,
                    },
                ))
                next_frontier.append(target.id)
                edges.append(TraverseEdge(
                    source=current_id, target=target.id,
                    type=link.relation_type.value,
                    depth=current_depth + 1,
                ))
        frontier = next_frontier

    return TraverseResponse(
        entity_id=entity_id, nodes=nodes, edges=edges, max_depth=max_depth, truncated=cut,
    )


@router.get(
    "/path",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=PathResponse,
    summary="Shortest path between two entities",
    description=(
        "Finds the shortest sequence of claim edges connecting "
        "source → target. Returns an empty path with length 0 "
        "when no connection exists. (#376)"
    ),
)
async def shortest_path(
    source: str = Query(..., description="Source entity ID"),
    target: str = Query(..., description="Target entity ID"),
    db: Database = Depends(get_library_database),
) -> PathResponse:
    from fichero_server.knowledge.graph import build_full_graph, shortest_path_entities

    g = build_full_graph(db)
    path = shortest_path_entities(g, source, target)
    return PathResponse(
        source_id=source,
        target_id=target,
        path=path,
        length=max(0, len(path) - 1),
    )


# ---------------------------------------------------------------------------
# GET /api/kg/graph/neighborhood/{entity_id} — focus-neighborhood viz feed
# ---------------------------------------------------------------------------
#
# Returns a focus entity + its k-hop neighbor entities + the SVO-labeled
# claim edges connecting them. Each edge carries the verb/object as the
# predicate, plus full source provenance (source_document_id +
# source_page_label + source_char_start/end + source_excerpt) so the
# SwiftUI focus-neighborhood view (#976) can render "open source"
# affordances per edge. (#983 / #987)


class NeighborEntity(BaseModel):
    """A neighbor entity surfaced in the focus-neighborhood view."""
    id: str
    canonical_name: str
    entity_type: str | None = None
    aliases: list[str] = []
    description: str | None = None
    hop: int  # 1 = direct neighbor, 2 = neighbor-of-neighbor, …


class NeighborhoodEdge(BaseModel):
    """One SVO-labeled edge between two entities. Carries the predicate
    (verb) + the full source provenance so the UI can navigate to the
    exact span in the source document."""
    source_id: str
    target_id: str
    target_label: str  # canonical_name if target_id is an entity; literal object phrase otherwise
    target_is_entity: bool
    predicate: str  # verb from claim.metadata, or "mentions" fallback
    claim_id: str
    claim_text: str
    source_document_id: str
    source_page_label: str | None = None
    source_char_start: int | None = None
    source_char_end: int | None = None
    source_excerpt: str | None = None
    claim_type: str | None = None
    epistemic_status: str | None = None
    confidence: float | None = None
    confidence_band: str | None = None  # low | medium | high, from `statement_band`
    # The statement's when and where (#6773): the claim's normalised span and its free-text place,
    # with the place's entity id when that text is a known name or alias.
    time_start: str | None = None
    time_end: str | None = None
    time_precision: str | None = None
    place: str | None = None
    place_entity_id: str | None = None


class NeighborhoodResponse(BaseModel):
    """Focus entity + neighbors + SVO edges. Bounded by `hops` + `limit`.

    Neighbors are ranked-then-truncated when more than ``limit`` are
    reachable — see the ``rank`` query param. (#993)
    """
    focus_entity_id: str
    focus_canonical_name: str
    focus_entity_type: str | None = None
    focus_description: str | None = None
    focus_aliases: list[str] = []
    neighbors: list[NeighborEntity]
    edges: list[NeighborhoodEdge]
    truncated: bool  # True if `limit` cut off neighbors that would otherwise have been included


#: The most statements one hop of a neighbourhood reads; a walk that meets more says so in `truncated`.
NEIGHBOURHOOD_CLAIM_LIMIT = 20000


def neighborhood_impl(
    db: Database,
    entity_id: str,
    *,
    hops: int = 1,
    limit: int = 50,
    rank: str = "edge_weight",
    may_read=None,
) -> NeighborhoodResponse:
    """Core focus-neighborhood computation shared by the route and the
    ``entity.neighborhood`` action.

    Extracted from the ``GET /api/kg/neighborhood/{entity_id}`` route
    (iterate-not-replace) so BOTH the typed route and the read-only
    ``entity.neighborhood`` action the chat agent calls run the SAME bounded BFS,
    ranking, and truncation. Raises ``HTTPException(404)`` on an unknown entity.
    """
    from fichero_server.knowledge.svo_quality import is_date_only
    from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

    focus = db.get(KnowledgeEntity, entity_id)
    if focus is None:
        raise HTTPException(404, f"Entity not found: {entity_id}")

    # Only the statements of the frontier are read, through `kg_mentions`; only the names on them are hydrated.
    from fichero_server.knowledge.trash_visibility import trashed_document_ids, visible_claims

    trashed = trashed_document_ids(db)  # statements resting only on trashed pages draw no edge
    by_id: dict[str, KnowledgeEntity] = {focus.id: focus}
    name_to_id: dict[str, str] = {}
    cut = False
    candidate_edges: list[NeighborhoodEdge] = []
    candidate_neighbor_ids: dict[str, int] = {}  # entity_id → hop
    frontier: set[str] = {entity_id}
    visited: set[str] = {entity_id}

    for current_hop in range(1, hops + 1):
        next_frontier: set[str] = set()
        claim_ids = db.claim_ids_mentioning(sorted(frontier), NEIGHBOURHOOD_CLAIM_LIMIT + 1)
        if len(claim_ids) > NEIGHBOURHOOD_CLAIM_LIMIT:
            cut = True
            claim_ids = claim_ids[:NEIGHBOURHOOD_CLAIM_LIMIT]
        position = {cid: i for i, cid in enumerate(claim_ids)}
        hop_claims = sorted(db.query_in(KnowledgeClaim, "id", claim_ids), key=lambda c: position[c.id])
        hop_claims = visible_claims(db, hop_claims, trashed)
        if may_read is not None:  # a claim on a page the caller may not read draws no edge (#6320)
            hop_claims = [c for c in hop_claims if not c.source_document_id or may_read(c.source_document_id)]
        texts = {(c.claim_location or "").strip().lower() for c in hop_claims}
        name_to_id.update(db.entity_ids_by_lowered_name(sorted(t for t in texts if t)))
        wanted = {eid for c in hop_claims for eid in (c.entity_ids or [])} | set(name_to_id.values())
        wanted |= {c.object_entity_id for c in hop_claims if c.object_entity_id}
        for ent in db.query_in(KnowledgeEntity, "id", sorted(wanted - by_id.keys())):
            by_id[ent.id] = ent
        for claim in hop_claims:
            cl_entities = list(claim.entity_ids or [])
            if not any(eid in frontier for eid in cl_entities):
                continue
            meta = claim.metadata or {}
            verb = (meta.get("verb") or "").strip() or "mentions"
            obj_text = (meta.get("object") or "").strip()
            object_entity_id = claim.object_entity_id if claim.object_entity_id in by_id else None

            for source_id in cl_entities:
                if source_id not in frontier:
                    continue
                # Edge 1: subject → object-entity (when the object
                # resolves to a known entity).
                if object_entity_id and object_entity_id != source_id:
                    if object_entity_id not in visited:
                        candidate_neighbor_ids[object_entity_id] = current_hop
                        visited.add(object_entity_id)
                        next_frontier.add(object_entity_id)
                    candidate_edges.append(_make_edge(
                        source_id=source_id,
                        target_id=object_entity_id,
                        target_label=by_id[object_entity_id].canonical_name
                        if object_entity_id in by_id else obj_text,
                        target_is_entity=True,
                        predicate=verb,
                        claim=claim,
                        name_to_id=name_to_id,
                    ))
                # Edge 2: subject → other-entity-in-same-claim (when
                # the claim mentions multiple entities and the object
                # didn't resolve). Treats the claim as a hyperedge.
                if not object_entity_id:
                    for other in cl_entities:
                        if other == source_id or other not in by_id:
                            continue
                        if other not in visited:
                            candidate_neighbor_ids[other] = current_hop
                            visited.add(other)
                            next_frontier.add(other)
                        candidate_edges.append(_make_edge(
                            source_id=source_id,
                            target_id=other,
                            target_label=by_id[other].canonical_name,
                            target_is_entity=True,
                            predicate=verb,
                            claim=claim,
                            name_to_id=name_to_id,
                        ))
                    # If the claim had ONLY this entity and a literal
                    # object, emit an edge to the literal so the viz
                    # can still show "X — verb — <object phrase>".
                    # An object that is only a date is the statement's own date, never a node.
                    if obj_text and not is_date_only(obj_text) and not any(
                        o for o in cl_entities if o != source_id and o in by_id
                    ):
                        candidate_edges.append(_make_edge(
                            source_id=source_id,
                            target_id=f"literal:{obj_text}",
                            target_label=obj_text,
                            target_is_entity=False,
                            predicate=verb,
                            claim=claim,
                            name_to_id=name_to_id,
                        ))
        frontier = next_frontier
        if not frontier:
            break

    # Rank + truncate. (#993)
    #
    # edge_weight (default): count how many edges touch each candidate
    # neighbor in this neighborhood. Most-connected neighbors keep their
    # context; least-connected drop off when the cap bites.
    #
    # degree: secondary tiebreaker / alternative ordering — total claim
    # mentions for the neighbor across the whole library, so visually
    # important "hub" entities are preserved.
    #
    # name: alphabetical, used by tests + screenshots that want stable
    # output regardless of corpus state.
    edge_count_by_neighbor: dict[str, int] = {}
    for edge in candidate_edges:
        # Count the endpoint that ISN'T the focus.
        endpoint = edge.target_id if edge.source_id == entity_id else edge.source_id
        if endpoint == entity_id:
            continue
        edge_count_by_neighbor[endpoint] = edge_count_by_neighbor.get(endpoint, 0) + 1

    degree_by_entity: dict[str, int] = {}
    if rank == "degree":
        # Statements per candidate from `kg_mentions`, leaving out those on trashed pages.
        degree_by_entity = db.entity_mention_counts(list(candidate_neighbor_ids), outside_documents=sorted(trashed))

    def neighbor_sort_key(nid: str) -> tuple:
        if rank == "edge_weight":
            # negate count so higher counts sort first under ascending sort
            return (-edge_count_by_neighbor.get(nid, 0),
                    by_id[nid].canonical_name if nid in by_id else nid)
        if rank == "degree":
            return (-degree_by_entity.get(nid, 0),
                    by_id[nid].canonical_name if nid in by_id else nid)
        # rank == "name"
        return (by_id[nid].canonical_name if nid in by_id else nid,)

    ordered_ids = sorted(candidate_neighbor_ids.keys(), key=neighbor_sort_key)
    kept_ids = ordered_ids[:limit]
    kept_set: set[str] = set(kept_ids)
    truncated = len(ordered_ids) > limit or cut

    # Re-build neighbor_ids preserving the original hop annotation, and
    # filter edges down to those that touch at least one kept neighbor
    # (or the focus). Literal nodes survive — they're cheap and visually
    # informative even when truncation bites.
    neighbor_ids: dict[str, int] = {
        nid: candidate_neighbor_ids[nid] for nid in kept_ids
    }
    edges: list[NeighborhoodEdge] = [
        e for e in candidate_edges
        if (
            e.source_id == entity_id
            or e.source_id in kept_set
            or (e.target_is_entity and e.target_id in kept_set)
            or not e.target_is_entity  # always keep literal-object edges
        )
    ]

    neighbors = [
        NeighborEntity(
            id=eid,
            canonical_name=by_id[eid].canonical_name,
            entity_type=(
                by_id[eid].entity_type.value
                if by_id[eid].entity_type and hasattr(by_id[eid].entity_type, "value")
                else str(by_id[eid].entity_type) if by_id[eid].entity_type else None
            ),
            aliases=list(by_id[eid].aliases or []),
            description=by_id[eid].description,
            hop=hop,
        )
        for eid, hop in neighbor_ids.items()
        if eid in by_id
    ]

    return NeighborhoodResponse(
        focus_entity_id=focus.id,
        focus_canonical_name=focus.canonical_name,
        focus_entity_type=(
            focus.entity_type.value
            if focus.entity_type and hasattr(focus.entity_type, "value")
            else str(focus.entity_type) if focus.entity_type else None
        ),
        focus_description=focus.description,
        focus_aliases=list(focus.aliases or []),
        neighbors=neighbors,
        edges=edges,
        truncated=truncated,
    )


@router.get(
    "/neighborhood/{entity_id}",
    response_model=NeighborhoodResponse,
    summary="Focus entity + k-hop neighbors + SVO edges",
    description=(
        "Returns the focus entity, its k-hop neighbor entities, and the "
        "SVO-labeled claim edges connecting them. Predicate = the claim's "
        "verb from metadata; target = an entity when the object resolves "
        "to a known canonical_name/alias, else the literal object phrase. "
        "Backs the SwiftUI focus-neighborhood viz (#976). Bounded — "
        "the focus + ~50 neighbors at the default settings, never the "
        "whole library."
    ),
)
async def neighborhood(
    request: Request,
    entity_id: str,
    hops: int = Query(default=1, ge=1, le=3),
    limit: int = Query(default=50, ge=1, le=500),
    rank: str = Query(
        default="edge_weight",
        pattern="^(edge_weight|degree|name)$",
        description=(
            "How to rank neighbors when more than `limit` are reachable. "
            "edge_weight (default): most edges to the focus first. "
            "degree: highest total-degree neighbors first. "
            "name: alphabetical (stable for tests + screenshots)."
        ),
    ),
    db: Database = Depends(get_library_database),
) -> NeighborhoodResponse:
    may_read = document_reader(request, optional_library_path(request))
    focus = db.get(KnowledgeEntity, entity_id)
    if focus is not None and not entity_visible(may_read, focus):
        raise HTTPException(403, "You may not read the pages this entity rests on")
    return neighborhood_impl(db, entity_id, hops=hops, limit=limit, rank=rank, may_read=may_read)


# ---------------------------------------------------------------------------
# Algorithm cluster — PageRank / communities / similarity / components /
# triangles / clustering. All networkx-backed; each endpoint is small.
# (#987 / #983 Stage 1)
# ---------------------------------------------------------------------------


class PageRankRow(BaseModel):
    entity_id: str
    canonical_name: str
    entity_type: str | None = None
    pagerank: float


@router.get(
    "/pagerank",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=KGGraphListResponse,
    summary="Top-k entities by PageRank",
    description=(
        "PageRank over the directed claim graph (entity → entity via "
        "SVO predicate edges). Returns the top-k entities by their PR "
        "score — the heuristic 'most-cited' entities in the corpus. "
        "(#987)"
    ),
)
@off_loop
def pagerank(
    top_k: int = Query(default=20, ge=1, le=500),
    entity_type: str | None = Query(default=None),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    import networkx as nx
    from fichero_server.knowledge.graph import build_full_graph
    from fichero_server.knowledge.trash_visibility import visible_entities
    from fichero_server.models.knowledge import KnowledgeEntity

    g = build_full_graph(db)
    if g.number_of_nodes() == 0:
        return KGGraphListResponse(items=[], count=0)
    scores = nx.pagerank(g)
    entities_by_id: dict[str, KnowledgeEntity] = {
        ent.id: ent for ent in visible_entities(db, db.query(KnowledgeEntity))
    }

    rows: list[PageRankRow] = []
    for node_id, score in scores.items():
        ent = entities_by_id.get(node_id)
        if ent is None:
            continue  # skip literal / object nodes synthesized by build_graph
        kind = (
            ent.entity_type.value if ent.entity_type
            and hasattr(ent.entity_type, "value") else None
        )
        if entity_type and kind != entity_type:
            continue
        rows.append(PageRankRow(
            entity_id=ent.id,
            canonical_name=ent.canonical_name,
            entity_type=kind,
            pagerank=float(score),
        ))
    rows.sort(key=lambda r: r.pagerank, reverse=True)
    rows = rows[:top_k]
    return KGGraphListResponse(items=rows, count=len(rows))


class CommunityRow(BaseModel):
    entity_id: str
    canonical_name: str
    entity_type: str | None = None
    community_id: int


@router.get(
    "/communities",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=KGGraphListResponse,
    summary="Cluster entities into communities (Louvain / label propagation)",
    description=(
        "Returns one row per entity with a stable community_id. "
        "method=louvain (default) uses modularity-maximising Louvain; "
        "method=label_propagation uses fast label propagation. "
        "Both produce non-overlapping clusters. Backs the future "
        "zoom-out cluster-map view. (#987)"
    ),
)
@off_loop
def communities(
    method: str = Query(default="louvain", pattern="^(louvain|label_propagation)$"),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    import networkx as nx
    from fichero_server.knowledge.graph import build_full_cooccurrence
    from fichero_server.knowledge.trash_visibility import visible_entities
    from fichero_server.models.knowledge import KnowledgeEntity

    # Use the undirected co-occurrence graph — community detection
    # algorithms expect undirected input. The directed claim graph would
    # need conversion anyway.
    g = build_full_cooccurrence(db)
    if g.number_of_nodes() == 0:
        return KGGraphListResponse(items=[], count=0)

    if method == "louvain":
        partition = nx.community.louvain_communities(g, seed=42)
    else:
        partition = list(nx.community.label_propagation_communities(g))

    entity_to_cid: dict[str, int] = {}
    for cid, members in enumerate(partition):
        for node_id in members:
            entity_to_cid[node_id] = cid

    entities = visible_entities(db, db.query(KnowledgeEntity))
    rows = [
        CommunityRow(
            entity_id=ent.id,
            canonical_name=ent.canonical_name,
            entity_type=(
                ent.entity_type.value if ent.entity_type
                and hasattr(ent.entity_type, "value") else None
            ),
            community_id=entity_to_cid.get(ent.id, -1),
        )
        for ent in entities
        if ent.id in entity_to_cid
    ]
    return KGGraphListResponse(items=rows, count=len(rows))


class SimilarEntityRow(BaseModel):
    entity_id: str
    canonical_name: str
    entity_type: str | None = None
    score: float


@router.get(
    "/similar/{entity_id}",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=KGGraphListResponse,
    summary="Structurally-similar entities (Jaccard / Adamic-Adar / preferential attachment)",
    description=(
        "Ranks other entities by neighborhood overlap with the focus "
        "entity. method=jaccard (default) — |N(u) ∩ N(v)| / |N(u) ∪ N(v)|. "
        "method=adamic_adar — sum of 1/log(degree) over common neighbors. "
        "method=preferential_attachment — |N(u)| × |N(v)|. "
        "Different from vector similarity (semantic) — this is *graph-"
        "structural* similarity. (#987)"
    ),
)
@off_loop
def similar(
    entity_id: str,
    method: str = Query(
        default="jaccard",
        pattern="^(jaccard|adamic_adar|preferential_attachment)$",
    ),
    top_k: int = Query(default=20, ge=1, le=200),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    import networkx as nx
    from fichero_server.knowledge.graph import build_full_cooccurrence
    from fichero_server.knowledge.trash_visibility import visible_entities
    from fichero_server.models.knowledge import KnowledgeEntity

    focus = db.get(KnowledgeEntity, entity_id)
    if focus is None:
        raise HTTPException(404, f"Entity not found: {entity_id}")
    g = build_full_cooccurrence(db)
    if entity_id not in g:
        return KGGraphListResponse(items=[], count=0)

    candidate_pairs = [(entity_id, other) for other in g.nodes() if other != entity_id]
    if method == "jaccard":
        scored = nx.jaccard_coefficient(g, candidate_pairs)
    elif method == "adamic_adar":
        scored = nx.adamic_adar_index(g, candidate_pairs)
    else:
        scored = nx.preferential_attachment(g, candidate_pairs)

    entities_by_id: dict[str, KnowledgeEntity] = {
        ent.id: ent for ent in visible_entities(db, db.query(KnowledgeEntity))
    }
    rows: list[SimilarEntityRow] = []
    for _, other_id, score in scored:
        if score <= 0:
            continue
        ent = entities_by_id.get(other_id)
        if ent is None:
            continue
        rows.append(SimilarEntityRow(
            entity_id=other_id,
            canonical_name=ent.canonical_name,
            entity_type=(
                ent.entity_type.value if ent.entity_type
                and hasattr(ent.entity_type, "value") else None
            ),
            score=float(score),
        ))
    rows.sort(key=lambda r: r.score, reverse=True)
    rows = rows[:top_k]
    return KGGraphListResponse(items=rows, count=len(rows))


class ComponentRow(BaseModel):
    component_id: int
    size: int
    entity_ids: list[str]


@router.get(
    "/components",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=KGGraphListResponse,
    summary="Connected components of the entity graph",
    description=(
        "Returns one row per connected component over the undirected "
        "co-occurrence graph. Useful for spotting isolated entity "
        "clusters that aren't tied into the main KG. (#987)"
    ),
)
async def components(
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    import networkx as nx
    from fichero_server.knowledge.graph import build_full_cooccurrence

    g = build_full_cooccurrence(db)
    if g.number_of_nodes() == 0:
        return KGGraphListResponse(items=[], count=0)
    comps = sorted(nx.connected_components(g), key=len, reverse=True)
    rows = [
        ComponentRow(
            component_id=cid,
            size=len(members),
            entity_ids=sorted(members),
        )
        for cid, members in enumerate(comps)
    ]
    return KGGraphListResponse(items=rows, count=len(rows))


class TriangleRow(BaseModel):
    entity_id: str
    canonical_name: str
    triangle_count: int


@router.get(
    "/triangles/{entity_id}",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=TriangleRow,
    summary="Triangle count for an entity",
    description=(
        "Number of triangles the entity participates in (tightly-coupled "
        "triads in the co-occurrence graph). High triangle count = "
        "this entity sits in a dense local cluster. (#987)"
    ),
)
@off_loop
def triangles(
    entity_id: str,
    db: Database = Depends(get_library_database),
) -> TriangleRow:
    import networkx as nx
    from fichero_server.knowledge.graph import build_full_cooccurrence
    from fichero_server.models.knowledge import KnowledgeEntity

    focus = db.get(KnowledgeEntity, entity_id)
    if focus is None:
        raise HTTPException(404, f"Entity not found: {entity_id}")
    g = build_full_cooccurrence(db)
    if entity_id not in g:
        return TriangleRow(
            entity_id=entity_id,
            canonical_name=focus.canonical_name,
            triangle_count=0,
        )
    tri = nx.triangles(g, entity_id)
    return TriangleRow(
        entity_id=entity_id,
        canonical_name=focus.canonical_name,
        triangle_count=int(tri),
    )


class ClusteringRow(BaseModel):
    entity_id: str
    canonical_name: str
    clustering_coefficient: float


@router.get(
    "/clustering",
    dependencies=[Depends(whole_library_reader_only)],
    response_model=KGGraphListResponse,
    summary="Clustering coefficient per entity",
    description=(
        "Per-entity local clustering coefficient — fraction of an "
        "entity's neighbors that are also connected to each other. "
        "High coefficient = neighbors form a tight clique; low = "
        "neighbors are independent. (#987)"
    ),
)
@off_loop
def clustering(
    top_k: int = Query(default=50, ge=1, le=500),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    import networkx as nx
    from fichero_server.knowledge.graph import build_full_cooccurrence
    from fichero_server.knowledge.trash_visibility import visible_entities
    from fichero_server.models.knowledge import KnowledgeEntity

    g = build_full_cooccurrence(db)
    if g.number_of_nodes() == 0:
        return KGGraphListResponse(items=[], count=0)
    cc = nx.clustering(g)
    entities_by_id: dict[str, KnowledgeEntity] = {
        ent.id: ent for ent in visible_entities(db, db.query(KnowledgeEntity))
    }
    rows = [
        ClusteringRow(
            entity_id=node_id,
            canonical_name=ent.canonical_name,
            clustering_coefficient=float(score),
        )
        for node_id, score in cc.items()
        if (ent := entities_by_id.get(node_id)) is not None
    ]
    rows.sort(key=lambda r: r.clustering_coefficient, reverse=True)
    rows = rows[:top_k]
    return KGGraphListResponse(items=rows, count=len(rows))


def _make_edge(
    *,
    source_id: str,
    target_id: str,
    target_label: str,
    target_is_entity: bool,
    predicate: str,
    claim,
    name_to_id: dict[str, str],
) -> NeighborhoodEdge:
    """Build a NeighborhoodEdge from a claim row, copying source provenance, when and where."""
    place = (claim.claim_location or "").strip() or None
    stated = stated_confidence(claim.confidence, claim.confidence_source)
    return NeighborhoodEdge(
        source_id=source_id,
        target_id=target_id,
        target_label=target_label,
        target_is_entity=target_is_entity,
        predicate=predicate,
        claim_id=claim.id,
        claim_text=claim.text,
        source_document_id=claim.source_document_id,
        source_page_label=claim.source_page_label,
        source_char_start=claim.source_char_start,
        source_char_end=claim.source_char_end,
        source_excerpt=claim.source_excerpt,
        claim_type=(
            claim.claim_type.value if claim.claim_type
            and hasattr(claim.claim_type, "value")
            else str(claim.claim_type) if claim.claim_type else None
        ),
        epistemic_status=(
            claim.epistemic_status.value if claim.epistemic_status
            and hasattr(claim.epistemic_status, "value")
            else str(claim.epistemic_status) if claim.epistemic_status else None
        ),
        confidence=stated,
        confidence_band=statement_band(stated),
        time_start=claim.time_start,
        time_end=claim.time_end,
        time_precision=claim.time_precision,
        place=place,
        place_entity_id=name_to_id.get(place.lower()) if place else None,
    )
