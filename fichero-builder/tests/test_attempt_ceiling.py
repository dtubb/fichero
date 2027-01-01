"""#9263: a step's attempts are counted across retries and restarts; past [loop].max_attempts, or when the same finding comes back
(queue.same_blocker), no fix is sent and one alert carries every finding."""
from __future__ import annotations


from fichero_builder import __main__ as cli
from fichero_builder import attempts, journal, queue
from test_loop import _open_alerts, state  # noqa: F401 - the fixture
from test_queue_verb import Fake, lane, steps


def _run(fake):
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)


def test_attempts_survive_a_managers_retry_and_past_the_ceiling_no_fix_is_sent(state, monkeypatch):  # noqa: F811
    lane(state)
    monkeypatch.setattr(queue, "ROUNDS", 1)
    monkeypatch.setattr(queue, "MAX_ROUNDS", [99])  # the per-cycle cap never trips: only the lifetime ceiling can
    monkeypatch.setattr(attempts, "MAX", [3])
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": f"red {n}", "findings": f"finding-{n} failed", "evidence": "/x/l.log"} for n in range(1, 20)]})
    for _ in range(6):
        _run(fake)
        alerts = _open_alerts()
        if not alerts or steps()["1.1"]["state"] == "parked":
            break
        assert cli.main(["alert", alerts[0]["id"], "retry", "--state", str(state / "s")]) == 0
    s = steps()["1.1"]
    assert s["state"] == "parked" and s["attempts"] >= 3, "the count is the step's, kept across the answers that clear rounds"
    sent = [t for t in fake.sent if "finding-" in t]
    assert len(sent) + len([x for x in fake.starts if x[1] == "1.1"]) <= 4, "no fix round past the ceiling"
    (b,) = _open_alerts()
    assert "attempts spent" in b["what"]
    text = open(b["evidence"]).read()
    assert all(f"finding-{n}" in text for n in (1, 3, 5, 6)), "one alert carries every round and the last red"
    assert cli.main(["alert", b["id"], "retry", "--state", str(state / "s")]) == 0
    assert steps()["1.1"]["attempts"] >= 3, "an answer never clears the lifetime count"


def test_the_same_finding_again_is_not_sent_and_escalates_once(state, monkeypatch):  # noqa: F811
    lane(state)
    monkeypatch.setattr(queue, "ROUNDS", 3)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": f"red {n}", "findings": f"tests/test_a.py::t fails ({n})", "evidence": ""} for n in range(1, 8)]})
    _run(fake)
    s = steps()["1.1"]
    assert s["state"] == "parked" and s["fix_rounds"] == 1, "the first finding went to the worker once; its repeat did not"
    (a,) = _open_alerts()
    assert "same finding" in a["what"]
    assert len([t for t in fake.sent if "test_a.py" in t]) == 1
    assert [r["rule"] for r in journal.read() if r.get("event") == "auto" and r.get("rule") == "repeat-finding-escalates"] == ["repeat-finding-escalates"]
