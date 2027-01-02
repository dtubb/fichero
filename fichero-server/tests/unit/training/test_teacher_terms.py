"""`distill.licence.teacher-terms` (#5337): a teacher whose recorded terms forbid training on its outputs is refused
as a source of training labels, with the reason shown. Through the real start route."""
from __future__ import annotations

import pytest

from fichero_server.training import teacher_terms
from tests.unit.jobs.test_training_on_this_mac import mac, notebook  # noqa: F401  (fixtures)
from tests.unit.training.test_kraken_training_set import TEACHER


def test_a_teacher_whose_terms_forbid_training_is_refused_with_the_reason(db, client, notebook, mac):  # noqa: F811
    folder, held = notebook
    teacher_terms.record(db, TEACHER, teacher_terms.NOT_ALLOWED)
    r = client.post("/api/training/kraken/here", json={"scope_ids": [folder.id], "teacher": TEACHER,
                                                       "held_out_ids": [held.id], "name": "t", "epochs": 1})
    assert r.status_code == 422
    assert TEACHER in r.json()["detail"] and "forbid" in r.json()["detail"]


def test_an_allowed_teacher_and_the_person_are_not_refused(db):
    teacher_terms.record(db, TEACHER, teacher_terms.ALLOWED)
    teacher_terms.refuse_if_forbidden(db, TEACHER)
    teacher_terms.refuse_if_forbidden(db, "person")
    assert teacher_terms.terms_of(db, "never-recorded") == teacher_terms.UNKNOWN


def test_recording_a_word_that_is_not_a_verdict_is_refused(db):
    with pytest.raises(ValueError):
        teacher_terms.record(db, TEACHER, "maybe")
