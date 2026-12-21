"""`distill.loop.one-answer-per-step` (#8125), the two pilot steps: the engine answers, for one recipe step, whether it
can be trained (readiness), how it is scored, by what method, and why not where it cannot. Different step ids answer
independently; a step with no contract says it cannot be trained."""
from __future__ import annotations

NAMES = "find-names-tag-words"
MODERNIZE = "translate-transliterate-normalise"


def test_different_steps_return_independent_answers():
    from fichero_server.training import start_sheet

    names = start_sheet.step_answer(NAMES)
    modernize = start_sheet.step_answer(MODERNIZE)
    assert names["step"] == NAMES and modernize["step"] == MODERNIZE
    assert names["readiness"] == "ready" and names["refusal"] is None
    assert modernize["readiness"] == "not-ready"
    assert "no text-model trainer" in modernize["refusal"]
    assert names["score"] != modernize["score"] and names["method"] != modernize["method"]


def test_a_step_with_no_contract_cannot_be_trained_and_says_why():
    from fichero_server.training import start_sheet

    answer = start_sheet.step_answer("find-statements")
    assert answer["readiness"] == "cannot-be-trained"
    assert answer["score"] is None and answer["method"] is None
    assert answer["refusal"]


def test_the_route_serves_one_answer_per_step(client):
    names = client.get("/api/training/step-answer", params={"step": NAMES})
    modernize = client.get("/api/training/step-answer", params={"step": MODERNIZE})
    assert names.status_code == 200 and modernize.status_code == 200
    assert names.json()["readiness"] == "ready"
    assert modernize.json()["readiness"] == "not-ready"
    assert client.get("/api/training/step-answer", params={"step": "no-such-job"}).json()["readiness"] == "cannot-be-trained"
