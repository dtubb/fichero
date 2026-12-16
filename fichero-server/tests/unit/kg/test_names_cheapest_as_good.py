"""`kg.teach.cheapest-as-good-is-offered` (#5941): a tagger within the noise band of a hosted model is offered; one
outside it is listed, not offered."""
from __future__ import annotations

from fichero_server.knowledge.names_scorer import offer

HOSTED = {"card": "hosted", "name": "the hosted model", "f1": 0.60, "seconds_per_page": 10.0, "memory_gb": None,
          "cost_usd": 4.0, "local": False, "runs_on": "a cloud service"}


def _tagger(f1):
    return {"card": "tagger", "name": "the trained tagger", "f1": f1, "seconds_per_page": 0.02, "memory_gb": 0.6,
            "cost_usd": 0.0, "local": True, "runs_on": "this Mac"}


def test_a_tagger_within_the_band_is_offered_with_its_sentence():
    result = offer([HOSTED, _tagger(0.57)], pages=40, noise=0.04, mac_memory_gb=24)
    assert result["offered"] == "tagger"
    assert "as good as the hosted model on 40 pages" in result["sentence"]
    assert "free" in result["sentence"] and "0.02 s a page" in result["sentence"]
    assert {c["card"] for c in result["candidates"]} == {"hosted", "tagger"}


def test_a_tagger_outside_the_band_is_listed_not_offered():
    result = offer([HOSTED, _tagger(0.40)], pages=40, noise=0.04, mac_memory_gb=24)
    assert result["offered"] == "hosted"
    assert [c["offered"] for c in result["candidates"] if c["card"] == "tagger"] == [False]


def test_a_candidate_with_no_score_is_listed_never_offered():
    result = offer([HOSTED, _tagger(None)], pages=40, noise=0.04, mac_memory_gb=24)
    assert result["offered"] == "hosted"
