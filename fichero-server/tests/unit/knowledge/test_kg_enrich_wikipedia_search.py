"""A Wikipedia search offers the Wikidata item each article is about, with the article as its evidence (#7819).

WHY: people know the Wikipedia article, not the Q-number. An article is only an identity through the
Wikidata item it is attached to, so a hit becomes a Wikidata candidate whose description is the
article's opening and whose source is the article's address; an article with no item is not offered
(nothing could be linked to it). If this regresses, a person links a name to a string no one can resolve.
"""

from __future__ import annotations

import pytest

from fichero_server.api.routes.kg import entity_curation as curation
from fichero_server.models.knowledge import LibrarySetting


async def _fake_json(name, url, params):
    assert "wikipedia.org" in url and params["generator"] == "search"
    return {"query": {"pages": {
        "1": {"title": "Douglas Adams", "index": 1, "extract": "English author of The Hitchhiker's Guide.",
              "fullurl": "https://en.wikipedia.org/wiki/Douglas_Adams", "pageprops": {"wikibase_item": "Q42"}},
        "2": {"title": "Adams (disambiguation)", "index": 2, "extract": "Adams may refer to",
              "fullurl": "https://en.wikipedia.org/wiki/Adams"},
    }}}


@pytest.mark.asyncio
async def test_a_wikipedia_hit_is_a_wikidata_candidate_with_the_article_as_evidence(monkeypatch):
    monkeypatch.setattr(curation, "_authority_json", _fake_json)
    found = await curation._fetch_authority_snapshots("Douglas Adams", 5, ["wikipedia"])
    assert [(s.authority, s.authority_id, s.label) for s in found] == [("wikidata", "Q42", "Douglas Adams")]
    assert found[0].source_url == "https://en.wikipedia.org/wiki/Douglas_Adams"
    assert found[0].description.startswith("English author")


@pytest.mark.asyncio
async def test_the_refresh_route_accepts_wikipedia_and_stays_opt_in(tmp_path, monkeypatch):
    from fichero_server.db import Database

    db = Database(path=tmp_path / "lib" / "fichero.duckdb")
    try:
        body = curation.AuthorityRefreshRequest(query="Douglas Adams", authorities=["wikipedia"])
        with pytest.raises(Exception, match="disabled"):
            await curation.refresh_external_authority(body, db)
        db.save(LibrarySetting(id="external_authority_enabled", value="true"))
        monkeypatch.setattr(curation, "_authority_json", _fake_json)
        result = await curation.refresh_external_authority(body, db)
        assert result.count == 1 and result.items[0]["authority_id"] == "Q42"
    finally:
        db.conn.close()


@pytest.mark.asyncio
async def test_the_same_item_from_wikidata_and_wikipedia_is_one_candidate(monkeypatch):
    from fichero_server.models.knowledge import AuthoritySnapshot

    async def wikidata(query, limit):
        return [AuthoritySnapshot(authority="wikidata", authority_id="Q42", label="Douglas Adams",
                                  aliases=["DNA"], type="human", source_url="https://www.wikidata.org/wiki/Q42")]

    async def wikipedia(query, limit):
        return [AuthoritySnapshot(authority="wikidata", authority_id="Q42", label="Douglas Adams",
                                  description="English author.", source_url="https://en.wikipedia.org/wiki/Douglas_Adams")]

    monkeypatch.setattr(curation, "_fetch_wikidata_snapshots", wikidata)
    monkeypatch.setattr(curation, "_fetch_wikipedia_snapshots", wikipedia)
    found = await curation._fetch_authority_snapshots("Douglas Adams", 5, ["wikidata", "wikipedia"])
    assert len(found) == 1
    assert found[0].aliases == ["DNA"] and found[0].type == "human"
    assert found[0].source_url == "https://www.wikidata.org/wiki/Q42"
    assert found[0].description == "English author."
