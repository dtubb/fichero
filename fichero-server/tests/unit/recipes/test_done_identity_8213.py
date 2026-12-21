"""processing.chain.a-hop-reads-the-hop-before / recipes-run.steps (#8213): a translation is done for its target language
only, so English never satisfies French and a rerun of what is done adds nothing."""
from __future__ import annotations

from fichero_server.models import Artifact, DocType, Document
from fichero_server.recipes import answers, done
from tests.fixture_paths import sample_file


def _page(db):
    doc = Document(name="folio", doc_type=DocType.file, path=str(sample_file("sample.jpg")))
    db.save(doc)
    return doc.id


def _card(language, model="claude-x"):
    return {"steps": ["n"], "job": "translate-transliterate-normalise", "card": "workflow", "workflow_id": "w",
            "provider_override": "anthropic", "model_override": model,
            "tool_config": {"analyze": {"reading_kind": "translation", "reading_level": None, "target_language": language}}}


def _made(db, page, language, card):
    db.save(Artifact(document_id=page, artifact_type="translation", content=f"in {language}", model=done.effective_model(db, card),
                     data={"target_language": language}))


def test_english_does_not_satisfy_french(db):
    page = _page(db)
    _made(db, page, "en", _card("en"))
    assert done.split_done(db, _card("en"), [page])[0] == []
    assert done.split_done(db, _card("fr"), [page])[0] == [page]
    assert done.is_done(db, _card("en"), page) and not done.is_done(db, _card("fr"), page)


def test_resuming_after_english_asks_only_for_french_and_a_rerun_asks_for_nothing(db):
    page = _page(db)
    _made(db, page, "en", _card("en"))
    assert [c for c in ("en", "fr") if done.split_done(db, _card(c), [page])[0]] == ["fr"]
    _made(db, page, "fr", _card("fr"))
    assert [c for c in ("en", "fr") if done.split_done(db, _card(c), [page])[0]] == []


def test_a_translation_names_its_target_language_and_a_level_names_none():
    asked, _ = answers.normalise_levels(["regularised", "translation:en", "translation:fr"])
    assert [answers.target_language(t) for t in asked] == [None, "en", "fr"]
