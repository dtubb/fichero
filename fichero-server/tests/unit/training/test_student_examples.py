"""`distill.loop.teacher-any-step`, `distill.train.card-names-teacher` (#8125): teacher outputs become attributed examples."""
from fichero_server.training import student_examples as se

TEXT = "Juan de Mena lived in Toledo."
NAME = {"char_start": 0, "char_end": 12, "entity_type": "person", "excerpt": "Juan de Mena"}


def _names(page="p1", teacher="cloud/big", mentions=None, text=TEXT):
    return {"page_id": page, "teacher": teacher, "text": text, "mentions": [NAME] if mentions is None else mentions}


def test_names_example_keeps_teacher_and_spans():
    mention = NAME
    rows, left = se.names_examples([_names(mentions=[mention])], is_held_out=lambda p: False)
    assert left == {}
    assert (rows[0].teacher, rows[0].answer, rows[0].origin) == ("cloud/big", ((0, 12, "person"),), "teacher")


def test_held_out_pages_are_excluded():
    rows, left = se.names_examples([_names("p1"), _names("p2")], is_held_out=lambda p: p == "p2")
    assert [r.page_id for r in rows] == ["p1"]
    assert left == {"held_out": 1}


def test_a_fabricated_span_leaves_the_page_out():
    bad = {**NAME, "excerpt": "Juan de Vega"}
    outside = {**NAME, "char_start": 20, "char_end": 99, "excerpt": "x"}
    rows, left = se.names_examples([_names(mentions=[bad]), _names("p2", mentions=[outside])], is_held_out=lambda p: False)
    assert rows == [] and left == {"fabricated_span": 2}


def test_a_mention_without_an_entity_type_is_a_fabricated_span():
    untyped = {k: v for k, v in NAME.items() if k != "entity_type"}
    rows, left = se.names_examples([_names(mentions=[untyped])], is_held_out=lambda p: False)
    assert rows == [] and left == {"fabricated_span": 1}


def test_modernize_example_keeps_teacher_and_target():
    rec = {"page_id": "p1", "teacher": "cloud/big", "target": "modern Spanish", "text": "fazer", "output": "hacer"}
    rows, left = se.modernize_examples([rec, {**rec, "page_id": "p2", "output": " "}], is_held_out=lambda p: False)
    assert [(r.teacher, r.target, r.source, r.answer) for r in rows] == [("cloud/big", "modern Spanish", "fazer", "hacer")]
    assert left == {"empty_answer": 1}


def test_a_record_without_a_teacher_is_refused():
    rows, left = se.names_examples([_names(teacher="")], is_held_out=lambda p: False)
    assert rows == [] and left == {"no_teacher": 1}
