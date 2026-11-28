"""local.triage.bulk (master plan section 11.1): classes with evidence, batches of 50, a tenth reviewed by a second model, undo."""
from __future__ import annotations

import json

from fichero_builder import bulk_triage as bt
from fichero_builder import journal


def issue(n, title, labels=(), milestone=""):
    return {"number": n, "title": title, "labels": list(labels), "milestone": milestone}


def test_each_class_needs_its_evidence_and_a_residue_or_an_owner_test_is_never_closed():
    open_ = [issue(1, "Fix the thing that breaks"), issue(2, "Reader shows the wrong page today"), issue(3, "Old residue item here", milestone="m"),
             issue(4, "A spec line answers this one"), issue(5, "Waiting for the owner", labels=["needs-your-test"]), issue(6, "Nothing at all"),
             issue(7, "Fixed but left open", milestone="m"), issue(8, "Somewhere in a milestone", milestone="m")]
    closed = [issue(99, "reader shows the WRONG page, today!")]
    d = {x["issue"]: x for x in bt.classify(open_, closed, fixes={1: "a" * 40, 7: "b" * 40}, residue={3, 7}, cites={4: [("x.y", "OK")], 8: [("z", "PARTIAL")]})}
    assert (d[1]["class"], d[1]["action"]) == ("fixed", "close") and "aaaaaaaaaa" in d[1]["evidence"]
    assert d[2]["class"] == "duplicate" and "#99" in d[2]["evidence"], "the closed one with the same title, punctuation and case aside"
    assert d[3]["class"] == d[7]["class"] == "residue" and d[3]["action"] == d[7]["action"] == "keep", "a landing left it open: never closed"
    assert d[4]["class"] == "spec-ok" and "x.y [OK]" in d[4]["evidence"]
    assert d[5]["class"] == "keep" and d[6]["class"] == "question" and d[8]["class"] == "keep", "a PARTIAL line closes nothing"


def test_a_spec_line_closes_only_the_issue_in_its_own_leading_parenthesis(tmp_path, monkeypatch):
    from fichero_builder import triage
    s = tmp_path / "s.md"
    s.write_text("- `a.b` [OK] (#10; built 2026-11-01) — does it.\n- `c.d` [OK] (owner 2026-11-02) — every fix has an issue, as #11 did.\n")
    monkeypatch.setattr(triage, "spec_files", lambda root: [s])
    assert bt.spec_citations(tmp_path) == {10: [("a.b", "OK")]}


def test_apply_closes_a_batch_holds_a_disputed_class_and_undo_reopens(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "harness.toml").write_text('[models]\nreviewer_fast = { provider = "claude-code", model = "sonnet" }\n')
    dec = [{"issue": n, "title": f"t{n}", "class": "fixed" if n < 60 else "duplicate", "evidence": f"e{n}", "action": "close"} for n in range(1, 70)]
    dec.append({"issue": 500, "title": "q", "class": "question", "evidence": "?", "action": "keep"})
    bt.plan_path().write_text(json.dumps({"decisions": dec}))
    calls = []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or ('{"body": "b"}' if a[:2] == ("issue", "view") else ""))
    r = bt.apply(tmp_path, ask=lambda p: "AGREE\nthe sha names it")
    closes = [a for a in calls if a[:2] == ("issue", "close")]
    assert r["closed"] == 50 == len(closes) and r["reviewed"] == 5 and r["held"] == 0, "50 a batch; a tenth reviewed"
    assert "Closed by the backlog triage (fixed): e1." in closes[0][-1] and closes[0][4] == "completed"
    r2 = bt.apply(tmp_path, ask=lambda p: "AGREE\nok" if "as `fixed`" in p else "DISAGREE\nnot enough")  # 9 fixed, 10 duplicate left
    sampled = {x["cls"] for x in journal.read() if x.get("what") == "reviewed" and x.get("batch") == r2["batch"]}
    assert r2["batch"] != r["batch"] and r2["held"] + r2["closed"] == 19 and r2["reviewed"] == 2
    assert sampled == {"duplicate"}, "seed 0 reads two of the ten duplicates"
    assert r2["disputed"] == ["duplicate"] and r2["held"] == 10 and r2["closed"] == 9, "a disputed class is held whole in its batch"
    assert {x["cls"] for x in journal.read() if x.get("what") == "held"} == {"duplicate"}
    assert bt.undo(tmp_path, r["batch"]) == 50 and bt.undo(tmp_path, r["batch"]) == 0, "undo once; a second undo reopens nothing"
    assert sum(1 for a in calls if a[:2] == ("issue", "reopen")) == 50
    assert bt.apply(tmp_path, ask=lambda p: "AGREE") == {"batch": "", "closed": 0, "held": 0}, "a question never closes"


def test_the_review_runs_as_the_jailed_worker_and_its_own_shell_reads_the_token(tmp_path, monkeypatch):
    import types

    from fichero_builder import jail
    seen = {}
    j = types.SimpleNamespace(user="fichero-worker", workroot=str(tmp_path), mkdtemp=lambda p: str(tmp_path),
                              argv=lambda argv, cwd=None: seen.update(argv=argv, cwd=cwd) or ["true"])
    monkeypatch.setattr(jail, "load", lambda root: j)
    monkeypatch.setattr(bt.subprocess, "run", lambda argv, **k: bt.subprocess.CompletedProcess(argv, 0, "AGREE\nfine", ""))
    import pytest
    with pytest.raises(RuntimeError, match="the worker has no claude"):
        bt.ask_model(tmp_path, "the prompt", "sonnet")
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "claude").write_text("")
    assert bt.ask_model(tmp_path, "the prompt", "sonnet").startswith("AGREE")
    sh = seen["argv"][-1]
    assert '"$(cat ' in sh and ".claude-token" in sh and "-p --model sonnet <" in sh and seen["cwd"] == "/tmp"
    assert f"exec {tmp_path}/bin/claude " in sh, "the worker's own copy, never the manager's claude from PATH"
    assert (tmp_path / "prompt.txt").read_text() == "the prompt", "the prompt goes by file, never on the command line"
