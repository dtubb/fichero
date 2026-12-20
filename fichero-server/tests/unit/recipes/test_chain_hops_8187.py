"""A chained hop reads the hop before it as a person corrected it, goes out of date when that changes, and is held when
its predecessor fails the page (`processing.chain.a-hop-reads-the-hop-before`, owner rulings of 2026-12-19, #8187)."""
from __future__ import annotations

import asyncio

import pytest

from fichero_server.models import Artifact, DocType, Document
from fichero_server.recipes import answers, chain, done, runner, start
from tests.fixture_paths import sample_file


def _page(db, name="folio"):
    doc = Document(name=name, doc_type=DocType.file, path=str(sample_file("sample.jpg")))
    db.save(doc)
    return doc.id


def _reading(db, page, kind, content, **data):
    art = Artifact(document_id=page, artifact_type=kind, content=content, data=data or None, model="m")
    db.save(art)
    return art


# -- finding 1: only independent outputs share a request ----------------------------------------------------------------

def test_a_translation_is_never_asked_with_the_levels_before_it():
    group = start.together_for(["expanded", "modernised", "translation:en"])
    assert [g["key"] for g in group] == ["expanded", "modernised"]
    assert start.together_for(["modernised", "translation:en"]) is None
    assert start.together_for(["translation:en", "translation:fr"]) is None


def test_a_translation_follows_the_last_level_asked():
    assert answers.predecessor_level(["expanded", "modernised", "translation:en"], "translation:en") == "modernised"
    assert answers.predecessor_level(["expanded", "modernised", "translation:en"], "modernised") is None
    assert answers.predecessor_level(["translation:en"], "translation:en") is None


def test_the_translation_run_names_its_predecessor(client, db, with_material):
    from fichero_server.recipes.answers import normalise_levels

    asked, _ = normalise_levels(["modernised", "translation:en"])
    assert answers.predecessor_level(asked, asked[-1]) == asked[0]


def test_the_translation_prompt_carries_the_corrected_modernised_word(db, test_package, monkeypatch):
    from fichero_server.llm import LLMConfig
    from fichero_server.workflows.tools.analyze import analyze

    page = _page(db)
    modern = _reading(db, page, "modernised", "the hovse stood")
    chain.corrected(db, modern, "the house stood")
    modern.content = "the house stood"
    db.save(modern)
    prompts: list[str] = []

    async def seen(images, prompt, config, **kwargs):
        prompts.append(prompt)
        return "la casa estaba"

    monkeypatch.setattr("fichero_server.llm.vision", seen)
    image = str(sample_file("sample.jpg"))
    inputs = {"files": [image], "documents": [{"id": page, "name": "folio", "path": image}], "save_to_db": True,
              "skip_if_artifact_exists": False, "reading_kind": "translation", "after": "modernised",
              "prompt": start._level_prompt("translation:en")}
    result = asyncio.run(analyze(inputs, {"library_path": str(test_package)}, LLMConfig(provider="mock", model="mock")))
    assert not result.get("error"), result
    assert "the house stood" in prompts[0] and "hovse" not in prompts[0]
    made = [a for a in db.query(Artifact, document_id=page, artifact_type="translation")]
    assert made and made[0].data["derived_from"] == {"artifact_id": modern.id, "revision": 1}


def test_a_hop_whose_predecessor_is_missing_fails_the_page(db, test_package):
    from fichero_server.llm import LLMConfig
    from fichero_server.workflows.tools.analyze import analyze

    page = _page(db)
    image = str(sample_file("sample.jpg"))
    inputs = {"files": [image], "documents": [{"id": page, "name": "folio", "path": image}], "save_to_db": False,
              "reading_kind": "translation", "after": "modernised", "prompt": "Translate."}
    with pytest.raises(ValueError, match="modernised"):
        asyncio.run(analyze(inputs, {"library_path": str(test_package)}, LLMConfig(provider="mock", model="mock")))


# -- finding 2: a correction marks what was made from it out of date, transitively -------------------------------------

def test_correcting_hop_one_of_three_marks_hops_two_and_three_and_no_other_page(db):
    one, other = _page(db, "one"), _page(db, "other")
    h1 = _reading(db, one, "expanded", "a")
    h2 = _reading(db, one, "modernised", "b", derived_from={"artifact_id": h1.id, "revision": 0})
    h3 = _reading(db, one, "translation", "c", derived_from={"artifact_id": h2.id, "revision": 0})
    o1 = _reading(db, other, "expanded", "x")
    o2 = _reading(db, other, "modernised", "y", derived_from={"artifact_id": o1.id, "revision": 0})
    marked = chain.corrected(db, h1, "a2")
    assert sorted(marked) == sorted([h2.id, h3.id])
    assert h1.data["revision"] == 1
    assert chain.is_stale(db.get(Artifact, h2.id)) and chain.is_stale(db.get(Artifact, h3.id))
    assert not chain.is_stale(db.get(Artifact, o2.id)) and db.get(Artifact, h3.id).content == "c"  # kept for inspection


def test_editing_an_artifacts_text_marks_what_came_from_it(db):
    from fichero_server.api.routes.document.artifacts import ArtifactUpdate, _update_artifact_impl

    page = _page(db)
    h1 = _reading(db, page, "modernised", "the hovse")
    h2 = _reading(db, page, "translation", "la casa", derived_from={"artifact_id": h1.id, "revision": 0})
    _update_artifact_impl(db, h1.id, ArtifactUpdate(content="the house"))
    assert chain.revision_of(db.get(Artifact, h1.id)) == 1 and chain.is_stale(db.get(Artifact, h2.id))
    _update_artifact_impl(db, h1.id, ArtifactUpdate(content="the house"))  # no change, no new revision
    assert chain.revision_of(db.get(Artifact, h1.id)) == 1


CARD = {"steps": ["n"], "job": "translate-transliterate-normalise", "card": "workflow", "workflow_id": "w",
        "provider_override": "anthropic", "model_override": "claude-x",
        "tool_config": {"analyze": {"reading_kind": "translation", "reading_level": None}}}


def test_a_stale_output_is_not_done_and_is_offered_again(db):
    page = _page(db)
    _reading(db, page, "translation", "old", stale={"because": "x", "revision": 1}).model = "anthropic/claude-x"
    assert done.split_done(db, CARD, [page])[0] == [page]
    fresh = _reading(db, page, "translation", "new")
    fresh.model = done.effective_model(db, CARD)
    db.save(fresh)
    assert done.split_done(db, CARD, [page])[0] == []


# -- finding 4: a mandatory predecessor holds only the page it failed -------------------------------------------------

READ = {"card": "workflow", "job": "read-a-line", "steps": ["read"], "takes": ["lines"], "gives": ["line_readings"]}
FIX = {"card": "workflow", "job": "correct", "steps": ["correct"], "takes": ["line_readings"], "gives": ["line_readings"]}
HOP = {"card": "workflow", "job": "translate-transliterate-normalise", "steps": ["n"], "takes": ["line_readings"],
       "gives": ["line_readings"]}
NAMES = {"card": "workflow", "job": "find-names-tag-words", "steps": ["names"], "takes": ["line_readings|page_reading"],
         "gives": ["mentions"]}


def test_a_hop_is_held_on_the_page_its_predecessor_failed_though_an_earlier_step_gave_the_input():
    steps = [{"state": "done"}, {"state": "partial", "failed_ids": ["b"]}, {"state": "waiting"}]
    assert runner._held_for_inputs([READ, FIX, HOP], steps, 2, ["a", "b", "c"]) == (["a", "c"], {"b": "correct"})


def test_a_retry_releases_only_the_page_that_was_held():
    steps = [{"state": "done"}, {"state": "done"}, {"state": "waiting"}]
    assert runner._held_for_inputs([READ, FIX, HOP], steps, 2, ["b"]) == (["b"], {})


def test_a_step_that_is_not_a_hop_still_reads_any_giver():
    steps = [{"state": "done"}, {"state": "failed", "failed_ids": ["b"]}, {"state": "waiting"}]
    assert runner._held_for_inputs([READ, FIX, NAMES], steps, 2, ["b"]) == (["b"], {})
