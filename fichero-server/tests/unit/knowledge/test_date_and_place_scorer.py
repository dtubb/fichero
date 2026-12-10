from __future__ import annotations

from fichero_server.knowledge.date_and_place import WrittenDocument, score_date_and_place


def _doc(i, year, place, proposed_year, proposed_place):
    return WrittenDocument(document_id=i, written_year=year, written_place=place,
                           proposed_year=proposed_year, proposed_place=proposed_place)


def test_year_error_median_and_shares_within_five_and_twenty_five():
    docs = [_doc("a", 1600, None, 1600, None), _doc("b", 1600, None, 1605, None),
            _doc("c", 1600, None, 1590, None), _doc("d", 1600, None, 1640, None)]
    r = score_date_and_place(docs, "m", "1")
    assert r["date"]["scored"] == 4
    assert r["date"]["median_error_years"] == 7.5  # errors 0, 5, 10, 40
    assert r["date"]["share_within_5"] == 0.5
    assert r["date"]["share_within_25"] == 0.75
    assert (r["method"], r["version"]) == ("m", "1")


def test_no_proposal_counts_as_unproposed_not_as_an_error():
    r = score_date_and_place([_doc("a", 1600, None, None, None), _doc("b", 1600, None, 1600, None)], "m", "1")
    assert r["date"]["scored"] == 1 and r["date"]["unproposed"] == 1
    assert r["date"]["share_within_5"] == 1.0


def test_place_is_right_at_the_level_of_the_written_place():
    # places are gazetteer paths, widest first; the written place fixes the level.
    docs = [_doc("a", None, ("FR", "Ile-de-France", "Paris"), None, ("FR", "Ile-de-France", "Paris")),
            _doc("b", None, ("FR", "Ile-de-France", "Paris"), None, ("FR", "Ile-de-France", "Versailles")),
            _doc("c", None, ("FR", "Ile-de-France"), None, ("FR", "Ile-de-France", "Versailles")),
            _doc("d", None, ("FR", "Ile-de-France"), None, ("DE", "Bavaria"))]
    r = score_date_and_place(docs, "m", "1")
    assert r["place"]["scored"] == 4
    assert r["place"]["share_right_at_level"] == 0.5  # a and c
    assert r["place"]["by_level"] == {3: {"scored": 2, "right": 1}, 2: {"scored": 2, "right": 1}}


def test_a_proposal_shallower_than_the_written_place_is_wrong():
    r = score_date_and_place([_doc("a", None, ("FR", "Paris"), None, ("FR",))], "m", "1")
    assert r["place"]["share_right_at_level"] == 0.0


def test_empty_input_gives_none_figures():
    r = score_date_and_place([], "m", "1")
    assert r["date"]["median_error_years"] is None and r["place"]["share_right_at_level"] is None
