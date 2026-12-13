"""`models.search.reaches-online-for-the-words` (#6588; owner 2026-12-13: "search should search the internet and show
results based on whatever we search for"): the words typed in the Models window's search reach Hugging Face, asked
first, as their own search job; a search for words adds to what is kept and never drops the project's own finds."""
from __future__ import annotations

from fichero_server.recipes import discovery
from fichero_server.recipes.discovery import Card
from tests.unit.recipes.test_hub_discovery_quality_5594 import _candidates, _wait_for, hub, store  # noqa: F401, F811  (fixtures)

DE = frozenset({"de"})


def test_a_search_for_words_is_its_own_job_and_reads_its_words_back():
    subject = discovery._subject(DE, None, "  Qwen  VL ")
    assert subject == "words:qwen vl;languages:de"
    assert discovery._words_of(subject) == "qwen vl" and discovery._languages_of(subject) == DE
    assert discovery._job_of(subject) is None
    assert discovery._subject(DE) == "languages:de" and discovery._words_of("languages:de") == ""


def test_the_typed_words_are_asked_of_hugging_face_first(monkeypatch):
    import asyncio

    asked: list[str] = []

    async def fetch(task=None, search=None, sort="downloads", limit=20, offset=0, library=None, tags=None):
        if search:
            asked.append(search)
        return []

    monkeypatch.setattr("fichero_server.api.routes.ai.models._fetch_hf_models", fetch)
    asyncio.run(discovery.search_hugging_face(DE, words="qwen vl"))
    assert asked and asked[0] == "qwen vl"
    assert asked.count("qwen vl") == 2  # once per reader task it is asked under, never twice for the same task


def test_a_search_for_words_keeps_what_the_projects_search_found(store):  # noqa: F811
    def card(repo: str) -> Card:
        return Card(id=f"mlx:hf/{repo}@main", pin={"hf": repo, "revision": "main"}, jobs=discovery.READER_JOBS,
                    languages=DE, scripts=None, material=frozenset(), source="hugging-face", note=repo, size_gb=1.0)

    discovery.keep_hub([card("acme/project-reader")], DE)
    discovery.keep_hub([card("acme/qwen-reader")], DE, prune=False)
    assert {"acme/project-reader", "acme/qwen-reader"} <= set(discovery.cached_hub())
    discovery.keep_hub([card("acme/other")], DE)  # the project's own search still replaces what it found before
    assert "acme/project-reader" not in discovery.cached_hub()


def test_the_route_queues_a_search_for_the_words_typed(client, db, store, hub):  # noqa: F811
    body = _candidates(client, online="true", q="qwen")
    job = body["search_job"]
    assert job and job["id"]
    from fichero_server.execution import jobs

    assert jobs.job_id_for(db, discovery.SEARCH_KIND, discovery._subject(DE, None, "qwen")) == job["id"]
    _wait_for(db, job["id"])
    assert _candidates(client, online="true")["search_job"]["id"] != job["id"]  # the project's own search is apart
