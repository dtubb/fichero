"""`etp.extract.statements-are-scored-part-by-part` (#7943): one scorer compares a system's statements for a page with
the gold ones and reports, by language and by genre, statements found and missed, each part of a found statement right
or wrong, spans refused by the gate, cost and time per page, and says in words when a cell rests on fewer than ten
pages."""
from __future__ import annotations

from fichero_server.knowledge.statements_scorer import PARTS, score_by_part


def _st(verb: str = "sold", **parts: object) -> dict:
    return {"subject": (0, 4), "verb": verb, "object": (10, 14), **parts}


def _gold() -> dict:
    return {
        "p1": [_st(polarity="affirmed", modality="asserted", date="1790", place="Lima"),
               _st("bought", subject=(20, 24), object=(30, 34))],
        "p2": [_st(speaker="the notary", amount=(40, "pesos"))],
    }


PAGES = {"p1": {"language": "es", "genre": "deed"}, "p2": {"language": "la", "genre": "deed"}}


def test_found_missed_and_each_part_right_or_wrong_by_language_and_genre():
    predicted = {
        "p1": [_st(polarity="denied", modality="asserted", date="1790", place="Cuzco")],
        "p2": [_st(speaker="the notary", amount=(40, "pesos"))],
    }
    runs = {"p1": {"refused": 2, "cost": 0.02, "seconds": 3.0}, "p2": {"refused": 0, "cost": 0.04, "seconds": 5.0}}
    out = score_by_part(_gold(), predicted, pages=PAGES, runs=runs)

    es = out["by_language"]["es"]
    assert (es["found"], es["missed"], es["pages"]) == (1, 1, 1)
    assert es["parts"]["polarity"] == {"right": 0, "wrong": 1}
    assert es["parts"]["modality"] == {"right": 1, "wrong": 0}
    assert es["parts"]["date"] == {"right": 1, "wrong": 0}
    assert es["parts"]["place"] == {"right": 0, "wrong": 1}
    assert "speaker" not in es["parts"]  # a part neither side states is not judged
    assert es["refused"] == 2
    assert es["cost_per_page"] == 0.02 and es["seconds_per_page"] == 3.0

    la = out["by_language"]["la"]
    assert (la["found"], la["missed"]) == (1, 0)
    assert la["parts"]["speaker"] == {"right": 1, "wrong": 0}
    assert la["parts"]["amount"] == {"right": 1, "wrong": 0}

    deed = out["by_genre"]["deed"]
    assert (deed["found"], deed["missed"], deed["pages"], deed["refused"]) == (2, 1, 2, 2)
    assert abs(deed["cost_per_page"] - 0.03) < 1e-9 and deed["seconds_per_page"] == 4.0
    assert out["total"]["found"] == 2 and out["total"]["missed"] == 1


def test_entity_link_is_a_part():
    gold = {"p1": [_st(subject_entity="e1", object_entity="e2")]}
    predicted = {"p1": [_st(subject_entity="e1", object_entity="e9")]}
    out = score_by_part(gold, predicted, pages={"p1": {"language": "en", "genre": "letter"}})
    assert out["total"]["parts"]["entity_link"] == {"right": 0, "wrong": 1}


def test_a_part_stated_on_one_side_only_is_wrong():
    gold = {"p1": [_st(date="1790")]}
    predicted = {"p1": [_st()]}
    out = score_by_part(gold, predicted, pages={"p1": {"language": "en", "genre": "letter"}})
    assert out["total"]["parts"]["date"] == {"right": 0, "wrong": 1}


def test_a_cell_on_fewer_than_ten_pages_says_so_in_words():
    out = score_by_part(_gold(), {}, pages=PAGES)
    assert out["by_language"]["es"]["note"] == "rests on 1 page, fewer than ten"
    assert out["by_genre"]["deed"]["note"] == "rests on 2 pages, fewer than ten"
    assert out["total"]["found"] == 0 and out["total"]["missed"] == 3

    ten = {f"p{i}": [_st()] for i in range(10)}
    out = score_by_part(ten, ten, pages={p: {"language": "en", "genre": "letter"} for p in ten})
    assert out["by_language"]["en"]["note"] is None


def test_without_a_run_record_cost_and_time_are_not_reported():
    out = score_by_part(_gold(), {}, pages=PAGES)
    assert out["total"]["cost_per_page"] is None and out["total"]["seconds_per_page"] is None


def test_the_parts_are_the_spec_lines_list():
    assert PARTS == ("roles", "speaker", "modality", "polarity", "date", "place", "amount", "entity_link")
