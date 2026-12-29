"""`designer.rank.reasons-in-words` and the silent-failure rule (#6733 item 4): a Read try that made no reading on any
page is a failure that says so, never "done"."""
from __future__ import annotations

from fichero_server.recipes.samples import nothing_made


def _page(readings):
    return {"id": "p", "readings": readings, "segments": {}, "statements": []}


def test_a_read_try_with_no_reading_on_any_page_says_so():
    said = nothing_made("read", {"per_page": [_page([]), _page([])], "names": []})
    assert said and "read nothing" in said


def test_a_read_try_with_a_reading_is_not_failed():
    assert nothing_made("read", {"per_page": [_page([]), _page([{"text": "x"}])], "names": []}) is None


def test_other_stages_are_not_judged_by_their_readings():
    assert nothing_made("find-lines", {"per_page": [_page([])], "names": []}) is None


# --- #8594: an empty read names its cause, keeps the raw answer and shows the cost ---------------------------------


def _made(answers, lines=2):
    return {"per_page": [_page([])], "names": [], "answers": answers, "lines": lines}


def test_an_empty_model_answer_is_no_text_from_model_with_its_cost():
    from fichero_server.recipes.samples import empty_read

    got = empty_read("read", _made([""]), {"cost_usd": 0.03})
    assert got["cause"] == "no_text_from_model" and got["cost_usd"] == 0.03 and got["raw_answers"] == [""]


def test_an_answer_with_text_that_made_no_reading_is_unparseable_and_keeps_the_answer():
    from fichero_server.recipes.samples import empty_read

    got = empty_read("read", _made(["```json {broken"]), {"cost_usd": 0.03})
    assert got["cause"] == "unparseable_answer" and got["raw_answers"] == ["```json {broken"]


def test_a_page_with_no_lines_is_no_lines():
    from fichero_server.recipes.samples import empty_read

    assert empty_read("read", _made([], lines=0), None)["cause"] == "no_lines"


def test_a_read_that_made_a_reading_has_no_empty_cause():
    from fichero_server.recipes.samples import empty_read

    made = {"per_page": [_page([{"text": "x"}])], "names": [], "answers": ["x"], "lines": 1}
    assert empty_read("read", made, None) is None
