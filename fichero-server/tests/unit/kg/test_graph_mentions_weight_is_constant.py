"""An unmeasured claim must not outrank a measured one in graph reasoning (#6761).

networkx reads a missing edge weight as 1.0, so mentions edges carry one
constant weight whatever the claim's confidence.
"""

import pytest

nx = pytest.importorskip("networkx")

from fichero_server.knowledge.graph_reasoning import AlgorithmType, NetworkXReasoner  # noqa: E402
from fichero_server.models.knowledge import EntityType, EpistemicStatus, KnowledgeClaim, KnowledgeEntity  # noqa: E402


def _claim(text, entity_ids, confidence=None, source=None):
    return KnowledgeClaim(
        text=text,
        source_document_id="doc",
        confidence=confidence,
        confidence_source=source,
        epistemic_status=EpistemicStatus.confirmed,
        entity_ids=entity_ids,
    )


def _setup():
    e1 = KnowledgeEntity(canonical_name="A", entity_type=EntityType.person)
    e2 = KnowledgeEntity(canonical_name="B", entity_type=EntityType.person)
    measured = _claim("measured", [e1.id], 0.9, "measured")
    unmeasured = _claim("unmeasured", [e2.id])
    return [e1, e2], [measured, unmeasured], measured, unmeasured


def test_every_mentions_edge_has_the_same_weight():
    entities, claims, measured, unmeasured = _setup()
    G = NetworkXReasoner()._build_graph(entities, claims, [])
    weights = {d["weight"] for _, _, d in G.edges(data=True) if d["relation"] == "mentions"}
    assert weights == {1.0}


def test_measured_claim_does_not_rank_below_unmeasured_in_pagerank():
    entities, claims, measured, unmeasured = _setup()
    resp = NetworkXReasoner().calculate_centrality(AlgorithmType.pagerank, entities, claims, [])
    score = {r.node_id: r.score for r in resp.results}
    assert score[measured.id] >= score[unmeasured.id] - 1e-9
