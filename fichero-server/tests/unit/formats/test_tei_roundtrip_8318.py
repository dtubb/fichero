"""TEI round trip on a rich synthetic probe: what is kept, and what is named lost (#8318)."""

from __future__ import annotations

from pathlib import Path

import pytest

from fichero_server.formats import read_page, write_page
from fichero_server.formats.tei import read_pages

pytestmark = pytest.mark.source_model

PROBE = (Path(__file__).parent / "fixtures" / "probe_rich.tei.xml").read_bytes()


def _texts(page):
    return [r[1] for s in page.segments for r in s.readings[:1]]


def test_a_marginal_note_on_its_own_zone_is_a_segment_with_its_text():
    (page,) = read_pages(PROBE)
    note = [s for s in page.segments if s.readings and s.readings[0][1] == "nota bene"]
    assert note, _texts(page)
    assert note[0].rect is not None


def test_the_marginal_note_survives_a_round_trip():
    page = read_page("tei", PROBE)
    data, _ = write_page("tei", page)
    assert "nota bene" in _texts(read_page("tei", data))


def test_a_deletion_and_its_correction_are_marked_not_only_merged():
    (page,) = read_pages(PROBE)
    line = next(s for s in page.segments if "falsch" in (s.readings[0][1] if s.readings else ""))
    text = line.readings[0][1]
    marks = {m["tag"]: m for m in line.foreign["tei:marks"]}
    assert text[marks["del"]["start"]:marks["del"]["end"]].strip() == "falsch"
    assert text[marks["add"]["start"]:marks["add"]["end"]].strip() == "recht"
    assert marks["add"]["attrs"]["place"] == "above"
    assert marks["gap"]["attrs"] == {"reason": "illegible", "quantity": "3", "unit": "chars"}


def test_the_root_language_and_the_header_responsibility_are_read():
    (page,) = read_pages(PROBE)
    assert page.language == "Latin"
    assert "Probe Person" in page.producer


def test_the_root_language_is_written_back():
    data, _ = write_page("tei", read_page("tei", PROBE))
    assert read_page("tei", data).language == "Latin"


def test_the_expansion_of_an_abbreviation_is_kept_on_read_and_named_lost_on_write():
    page = read_page("tei", PROBE)
    line = next(s for s in page.segments if s.foreign.get("tei-choice"))
    assert line.foreign["tei-choice"][0]["expan"] == "Dominus"
    _, report = write_page("tei", page)
    assert report.losses, "the export must say what it did not write"


def test_entities_and_inline_markup_are_recorded_not_silently_absorbed():
    page = read_page("tei", PROBE)
    inline = {t for s in page.segments for t in s.foreign.get("tei-inline", [])}
    assert {"persName", "placeName", "date", "hi", "foreign", "sic", "gap"} <= inline
