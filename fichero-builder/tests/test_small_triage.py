"""#9267: a small model's triage is a proposal only. Its output is schema-checked and its reference validated; it may propose retry,
send back, park, dismiss or escalate, never approve; low confidence escalates; frontier-only topics escalate."""
from fichero_builder import small_triage as st

REFS = {"wave-1 1.1", "alert a-7"}


def p(**kw):
    return {"action": "park", "ref": "wave-1 1.1", "confidence": 0.9, "why": "the brief failed preflight", "topic": "brief", **kw}


def test_a_valid_proposal_is_kept():
    assert st.decide(p(), REFS)["action"] == "park"


def test_approve_is_never_allowed_and_escalates():
    d = st.decide(p(action="approve"), REFS)
    assert d["action"] == "escalate" and "approve" in d["why"]


def test_a_missing_field_escalates_the_schema_check():
    bad = {k: v for k, v in p().items() if k != "confidence"}
    assert st.decide(bad, REFS)["action"] == "escalate"


def test_a_reference_that_is_not_in_the_records_escalates():
    assert st.decide(p(ref="wave-9 9.9"), REFS)["action"] == "escalate"


def test_low_confidence_escalates():
    d = st.decide(p(confidence=0.5), REFS)
    assert d["action"] == "escalate" and "confidence" in d["why"]


def test_frontier_only_topics_always_escalate():
    for topic in ("check", "guard", "pinned", "harness", "release", "data-risk"):
        assert st.decide(p(topic=topic), REFS)["action"] == "escalate", topic


def test_dismiss_and_retry_and_send_back_are_allowed():
    for action in ("retry", "send_back", "dismiss"):
        assert st.decide(p(action=action), REFS)["action"] == action


def test_a_non_string_ref_action_or_topic_escalates_and_never_crashes():
    for field, value in (("ref", ["wave-1 1.1"]), ("ref", {"a": 1}), ("action", ["park"]), ("topic", {"t": "brief"})):
        d = st.decide(p(**{field: value}), REFS)
        assert d["action"] == "escalate", (field, value)


def test_a_boolean_is_not_a_confidence():
    assert st.decide(p(confidence=True), REFS)["action"] == "escalate"


def test_nan_infinity_and_a_confidence_above_one_escalate():
    for conf in (float("nan"), float("inf"), 1.5):
        assert st.decide(p(confidence=conf), REFS)["action"] == "escalate", conf
