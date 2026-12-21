"""`etp.extract.gold-set-spans-domains-and-languages` (#7943): the gold set's coverage reader. It reads each page's
record (never its statements, so a held-out page's content is not read) and says, in words, where the set falls short
of the line: documentary genres for at least half, the other genres beside them, the six languages, a script that is
neither Latin nor Arabic, each page's source, licence and transcriber, a held-out third, living people only on invented
pages, and the credit and citation of machine-read archive pages. Only public-domain, invented and expressly permitted
pages may go to a cloud model."""
from __future__ import annotations

from fichero_server.knowledge.statements_scorer import (
    DOCUMENTARY_GENRES, MACHINE_READ_CREDIT, MACHINE_READ_LABEL, OTHER_GENRES, gold_set_coverage, may_send_to_cloud)

LANGS = [("es", "Latn"), ("en", "Latn"), ("fr", "Latn"), ("pt", "Latn"), ("ar", "Arab"), ("la", "Latn"),
         ("el", "Grek")]


def _page(genre: str, language: str = "es", script: str = "Latn", **extra: object) -> dict:
    return {"genre": genre, "language": language, "script": script, "source": "a public edition",
            "licence": "public-domain", "transcribed_by": "the editor", "held_out": False, **extra}


def _full_set() -> dict:
    genres = list(DOCUMENTARY_GENRES) + list(OTHER_GENRES)
    pages = {}
    for i, genre in enumerate(genres):
        language, script = LANGS[i % len(LANGS)]
        pages[f"p{i}"] = _page(genre, language, script, held_out=i % 3 == 0)
    return pages


def test_a_set_that_meets_the_line_has_nothing_missing():
    assert gold_set_coverage(_full_set()) == []


def test_documentary_genres_must_be_at_least_half():
    pages = _full_set()
    for i in range(5):
        pages[f"x{i}"] = _page("letter", held_out=i < 2)
    assert any("half" in gap for gap in gold_set_coverage(pages))


def test_each_other_genre_and_language_must_be_present():
    pages = {k: v for k, v in _full_set().items() if v["genre"] != "interview" and v["language"] != "ar"}
    gaps = gold_set_coverage(pages)
    assert any("interview" in gap for gap in gaps)
    assert any("'ar'" in gap for gap in gaps)


def test_a_script_neither_latin_nor_arabic_is_needed():
    pages = {k: {**v, "script": "Latn" if v["script"] == "Grek" else v["script"]} for k, v in _full_set().items()}
    assert any("neither Latin nor Arabic" in gap for gap in gold_set_coverage(pages))


def test_every_page_records_its_source_licence_and_transcriber():
    pages = _full_set()
    pages["p1"] = {**pages["p1"], "licence": ""}
    assert any("p1" in gap and "licence" in gap for gap in gold_set_coverage(pages))


def test_a_third_is_held_out():
    pages = {k: {**v, "held_out": False} for k, v in _full_set().items()}
    assert any("held out" in gap for gap in gold_set_coverage(pages))


def test_living_people_only_on_invented_pages():
    pages = _full_set()
    pages["p1"] = {**pages["p1"], "living_people": True}
    assert any("p1" in gap and "invented" in gap for gap in gold_set_coverage(pages))
    pages["p1"]["invented"] = True
    assert gold_set_coverage(pages) == []


def test_a_machine_read_archive_page_carries_its_label_credit_and_citation():
    pages = _full_set()
    pages["p1"] = {**pages["p1"], "transcribed_by": MACHINE_READ_CREDIT, "label": MACHINE_READ_LABEL,
                   "citation": {"archive": "an archive", "series": "a series", "signature": "SC.1", "folio": "1r"}}
    assert gold_set_coverage(pages) == []
    pages["p1"] = {**pages["p1"], "label": "", "citation": {"archive": "an archive"}}
    gaps = [gap for gap in gold_set_coverage(pages) if "p1" in gap]
    assert any(MACHINE_READ_LABEL in gap for gap in gaps)
    assert any("folio" in gap for gap in gaps)


def test_only_public_domain_invented_or_permitted_pages_go_to_a_cloud_model():
    assert may_send_to_cloud(_page("will"))
    assert may_send_to_cloud(_page("will", licence="all rights reserved", invented=True))
    assert may_send_to_cloud(_page("will", licence="all rights reserved", permission="the archive, by letter"))
    assert not may_send_to_cloud(_page("will", licence="all rights reserved"))
