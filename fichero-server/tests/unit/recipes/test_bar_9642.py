"""`agent-setup.measure.bar` (#9642): the project's bar per kind is proposed by Fichero and stored as a person's once
changed; every yardstick measurement answers met, not met or not measured per part, with its figure and item count."""
from __future__ import annotations

import pytest

from fichero_server.recipes import bar
from fichero_server.recipes.bakeoff import MIN_LINES

READING_OK = {"cer": 0.015, "invented_text": 0, "figures_and_dates_wrong": 0}


def test_a_result_says_met_or_not_against_the_bar(db):
    proposed = bar.current(db, "reading")
    assert proposed["set_by"] == "fichero" and proposed["limits"]["cer"] == {"at_most": 0.02}

    met = bar.judge(db, "reading", {"pages": 3, "items": MIN_LINES, "parts": READING_OK})
    assert met["verdict"] == "met" and {p["part"]: p["verdict"] for p in met["parts"]} == dict.fromkeys(READING_OK, "met")
    assert all(p["items"] == MIN_LINES for p in met["parts"])
    assert "wide" in met["note"]  # 3 pages: the figure is wide, and the answer says so

    worse = bar.judge(db, "reading", {"pages": 3, "items": MIN_LINES, "parts": {**READING_OK, "cer": 0.05}})
    assert worse["verdict"] == "not met"
    assert {p["part"]: p["verdict"] for p in worse["parts"]}["cer"] == "not met"

    # too few items: not measured, never a verdict, with how many more are needed
    few = bar.judge(db, "reading", {"pages": 3, "items": MIN_LINES - 1, "parts": READING_OK})
    assert few["verdict"] == "not measured" and {p["verdict"] for p in few["parts"]} == {"not measured"}
    assert "1 more" in few["note"]
    # a part not measured is not met by being left out
    assert bar.judge(db, "reading", {"pages": 3, "items": MIN_LINES, "parts": {"cer": 0.01}})["verdict"] == "not measured"

    extraction = bar.judge(db, "extraction", {"pages": 4, "items": 60, "parts": {
        "quotes_found": 1.0, "invented_statements": 0, "precision": 0.96, "recall": 0.80,
        "dates_complete": 1.0, "joins_not_accepted": 0}})
    assert extraction["verdict"] == "not met"
    assert [p["part"] for p in extraction["parts"] if p["verdict"] == "not met"] == ["recall"]


def test_the_bar_is_changed_only_by_a_person_and_kept(db):
    with pytest.raises(ValueError, match="person"):
        bar.store(db, "reading", {"cer": {"at_most": 0.05}}, person="")
    with pytest.raises(ValueError, match="no part"):
        bar.store(db, "reading", {"vibes": {"at_most": 1}}, person="historian")
    bar.store(db, "reading", {"cer": {"at_most": 0.05}}, person="historian")
    kept = bar.current(db, "reading")
    assert kept["set_by"] == "historian" and kept["limits"]["cer"] == {"at_most": 0.05}
    assert kept["limits"]["invented_text"] == {"at_most": 0}  # the other parts stay as proposed
    assert bar.current(db, "extraction")["set_by"] == "fichero"
    with pytest.raises(ValueError, match="kind"):
        bar.current(db, "audio")
