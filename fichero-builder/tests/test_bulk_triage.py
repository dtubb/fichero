"""local.triage.bulk (master plan section 11.1): classes with evidence, batches of 50, a tenth reviewed by a second model, undo."""
from __future__ import annotations

import json

from fichero_builder import bulk_triage as bt
from fichero_builder import closure, journal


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
    assert d[4]["class"] == "spec-ok" and "x.y [OK]" in d[4]["evidence"] and d[4]["action"] == "keep", "spec-ok alone never closes: the judge reads it"
    assert d[5]["class"] == "keep" and d[6]["class"] == "question" and d[8]["class"] == "keep", "a PARTIAL line closes nothing"


def test_a_leading_fix_or_bug_prefix_does_not_make_a_title_new():
    d = bt.classify([issue(2, "fix: Reader shows the wrong page")], [issue(99, "reader shows the wrong page")], fixes={}, residue=set(), cites={})
    assert d[0]["class"] == "duplicate" and "#99" in d[0]["evidence"]


def test_a_spec_line_closes_only_the_issue_in_its_own_leading_parenthesis(tmp_path, monkeypatch):
    from fichero_builder import triage
    s = tmp_path / "s.md"
    s.write_text("- `a.b` [OK] (#10; built 2026-11-01) — does it.\n- `c.d` [OK] (owner 2026-11-02) — every fix has an issue, as #11 did.\n")
    monkeypatch.setattr(triage, "spec_files", lambda root: [s])
    assert closure.owning(tmp_path) == {10: [("a.b", "[OK]")]}, "#8414: closure.owning is the one reader of the owning bullets"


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


def _repo(tmp_path):
    import subprocess
    r = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "integration", str(r)], check=True)
    run = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, check=True)  # noqa: E731
    (r / "a").write_text("x")
    run("add", "a")
    run("commit", "-q", "-m", "feat: the thing\n\nFixes #10")
    sha = run("rev-parse", "HEAD").stdout.strip()
    run("update-ref", "refs/remotes/origin/integration", sha)
    (tmp_path / "harness.toml").write_text(f'[check]\nengine_repo = "{r}"\n[land]\nbranch = "integration"\n')
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "s.md").write_text("- `x.y` [OK] (#1) — it.\n- `z.w` [PARTIAL] — half.\nModes are gone (owner 2026-09-18: nodes, not modes).\n")
    return sha


def test_a_workers_proposals_stand_only_on_evidence_the_code_finds(tmp_path, monkeypatch):
    """local.triage.judged (#7120): every class's evidence is verified; what does not verify is a question."""
    from fichero_builder import triage
    sha = _repo(tmp_path)
    monkeypatch.setattr(triage, "spec_files", lambda root: [tmp_path / "docs" / "s.md"])
    i = lambda n, t="An issue title here": {"number": n, "title": t, "body": "Please make the page show only its own lines, and add a menu toggle."}  # noqa: E731
    v = lambda n, o: bt.verify(tmp_path, i(n), o, "integration", exists=lambda m: m < 100)  # noqa: E731
    both = [{"ask": "make the page show only its own lines", "sha": sha}, {"ask": "add a menu toggle", "file": "a"}]
    r = v(10, {"class": "fixed", "asks": both})
    assert r["action"] == "close" and sha[:10] in r["evidence"] and "menu toggle" in r["evidence"]
    whole_ask = "Please make the page show only its own lines, and add a menu toggle."
    assert whole_ask in v(10, {"class": "fixed", "asks": [{"ask": whole_ask, "sha": sha}]})["evidence"], "review 2026-11-28 (#5975): never cut an ask"
    assert v(10, {"class": "fixed", "sha": sha})["class"] == "question", "review 2026-11-28 (#7105): a sha alone is not every ask done"
    assert v(10, {"class": "fixed", "asks": [both[0], {"ask": "add a menu toggle", "sha": "0" * 40}]})["class"] == "question"
    assert v(10, {"class": "fixed", "asks": [{"ask": "words the issue never says", "sha": sha}]})["class"] == "question"
    assert v(20, {"class": "duplicate", "of": 5})["action"] == "close"
    assert v(20, {"class": "duplicate", "of": 30})["class"] == v(200, {"class": "duplicate", "of": 150})["class"] == "question", "newer, or missing"
    whole = {"class": "spec-ok", "spec_id": "x.y", "ask": "make the page show only its own lines", "line": "[OK] (#1) — it.", "covers": "whole"}
    assert v(21, {**whole, "line": "`x.y` [OK] (#1) — it."})["action"] == "close"
    assert v(21, {**whole, "covers": "part"})["class"] == "question", "manager 2026-11-28: only a line covering the WHOLE issue closes it"
    assert v(21, {**whole, "ask": "a sentence that the issue never says"})["class"] == "question"
    assert v(21, {**whole, "line": "words this line never says at all"})["class"] == "question"
    assert v(21, {**whole, "spec_id": "z.w"})["class"] == "question", "a PARTIAL line is not [OK]"
    ok = v(22, {"class": "obsolete", "file": "docs/s.md", "quote": "Modes are gone (owner 2026-09-18: nodes, not modes)"})
    assert ok["action"] == "close" and "2026-09-18" in ok["evidence"]
    assert v(22, {"class": "obsolete", "file": "docs/s.md", "quote": "Modes are gone, no date in this quote"})["class"] == "question"
    assert v(22, {"class": "obsolete", "file": "../harness.toml", "quote": "check engine_repo 2026-01-01 xx"})["class"] == "question", "a spec under docs/ only"
    left = {"class": "residue", "title": "Only the export part is left", "done": "the import half is built"}
    r = v(23, {**left, "sha": sha})
    assert (r["action"], r["new_title"]) == ("retitle", "Only the export part is left") and sha[:10] in r["evidence"] and "import half" in r["evidence"]
    assert v(23, {**left, "file": "a"})["action"] == "retitle", "a repo file that does the done part"
    long = v(23, {**left, "file": "a", "title": "x" * 121})
    assert long["class"] == "question" and "121 characters" in long["evidence"], "review 2026-11-28 (#6664): never cut a title"
    full = v(23, {**left, "file": "a", "left": "the export to PDF, and the export to ODT, and the third behaviour"})
    assert "third behaviour" in full["evidence"] and full["new_title"] == left["title"], "the whole of what is left goes in the comment"
    assert v(23, left)["class"] == v(23, {**left, "sha": "0" * 40})["class"] == v(23, {**left, "file": "../harness.toml"})["class"] == "question", \
        "review 2026-11-28: 'part done' with nothing shown is no evidence"
    assert v(24, None)["class"] == "question" and v(25, {"class": "keep"})["action"] == "keep"


def test_judge_reads_the_codes_leftovers_in_batches_records_each_cost_and_projects_the_rest(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    _repo(tmp_path)
    dec = [{"issue": n, "title": f"t{n}", "class": "question", "evidence": "?", "action": "keep"} for n in range(1, 121)]
    dec.append({"issue": 500, "title": "o", "class": "keep", "evidence": "labelled needs-your-test: on the owner's test list", "action": "keep"})
    bt.plan_path().write_text(json.dumps({"decisions": dec}))
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: json.dumps({"number": int(a[2]), "title": f"t{a[2]}", "body": "b", "milestone": None}))
    prompts = []

    def ask(p):
        prompts.append(p)
        nums = [int(x) for x in __import__("re").findall(r"^#(\d+) ", p, __import__("re").M)]
        return "\n".join(json.dumps({"issue": n, "class": "residue", "title": f"What is left of {n}", "done": "the first half is built", "file": "a"}) for n in nums), 0.8
    r = bt.judge(tmp_path, batches=2, ask=ask, newest=True)
    assert "#120 " in prompts[0] and "#1 " not in prompts[0] and "#21 " in prompts[1], "newest first"
    assert len(prompts) == 2 and r["judged"] == 100 and r["usd"] == 1.6 and r["left"] == 20 and r["projected_usd"] == 0.8
    p = json.loads(bt.plan_path().read_text())["decisions"]
    assert sum(1 for d in p if d.get("judged") and d["action"] == "retitle") == 100 and p[-1]["issue"] == 500 and not p[-1].get("judged")
    assert not any(d.get("judged") for d in p if d["issue"] <= 20), "the oldest 20 are left"
    assert [x["usd"] for x in journal.read() if x.get("what") == "judged"] == [0.8, 0.8]
    calls = []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or '{"body": "b"}')
    out = bt.apply(tmp_path, ask=lambda q: "AGREE\nok")
    assert out["closed"] == 50 and any(a[:2] == ("issue", "edit") and "--title" in a for a in calls) and not any(a[:2] == ("issue", "close") for a in calls)
    assert bt.undo(tmp_path, out["batch"]) == 50 and any(a[-1] == "t21" for a in calls if a[:2] == ("issue", "edit")), "undo restores the old title"


def test_the_judging_worker_is_the_jailed_user_in_the_engine_repo_with_read_only_tools_and_its_cost(tmp_path, monkeypatch):
    import types

    from fichero_builder import jail
    _repo(tmp_path)
    seen = {}
    j = types.SimpleNamespace(user="fichero-worker", workroot=str(tmp_path), mkdtemp=lambda p: str(tmp_path),
                              argv=lambda argv, cwd=None: seen.update(argv=argv, cwd=cwd) or ["true"])
    monkeypatch.setattr(jail, "load", lambda root: j)
    monkeypatch.setattr(bt.subprocess, "run", lambda argv, **k: bt.subprocess.CompletedProcess(argv, 0, json.dumps({"result": "{}", "total_cost_usd": 0.42}), ""))
    (tmp_path / "bin").mkdir(exist_ok=True)
    (tmp_path / "bin" / "claude").write_text("")
    assert bt.ask_worker(tmp_path, "p", "sonnet") == ("{}", 0.42)
    sh = seen["argv"][-1]
    assert f"exec {tmp_path}/bin/claude " in sh
    assert '"$(cat ' in sh and "--model sonnet" in sh and "Bash(git log:*)" in sh and "Edit" not in sh and "Write" not in sh
    assert seen["cwd"].endswith("repo"), "it reads the engine repo"


def test_a_held_issue_is_applied_again_only_once_the_judge_has_read_it(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "harness.toml").write_text("")
    journal.append("triage-bulk", what="held", batch="tb-1-1", issue=1, cls="spec-ok")
    calls = []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or '{"body": "b"}')
    d = {"issue": 1, "title": "t", "class": "spec-ok", "evidence": "e", "action": "close"}
    bt.plan_path().write_text(json.dumps({"decisions": [d]}))
    assert bt.apply(tmp_path, ask=lambda q: "AGREE\nok")["closed"] == 0, "held, and not read again: left alone"
    bt.plan_path().write_text(json.dumps({"decisions": [{**d, "judged": "2000-01-01T00:00:00"}]}))
    assert bt.apply(tmp_path, ask=lambda q: "AGREE\nok")["closed"] == 0, "judged before it was held: the same decision, never retaken"
    bt.plan_path().write_text(json.dumps({"decisions": [{**d, "judged": "2999-01-01T00:00:00"}]}))
    assert bt.apply(tmp_path, ask=lambda q: "AGREE\nok")["closed"] == 1, "judged after it was held: a new decision"
    journal.append("triage-bulk", what="held", batch="tb-2-2", issue=2, cls="fixed")
    bt.plan_path().write_text(json.dumps({"decisions": [{**d, "issue": 2, "judged": "2000-01-01T00:00:00"}]}))
    asked = []
    for _ in range(3):
        bt.apply(tmp_path, ask=lambda q: asked.append(q) or "DISAGREE\nno")
    assert asked == [], "2026-11-28: a held batch is never reviewed again on each apply"


def test_no_model_text_is_ever_cut_on_its_way_to_github_or_the_journal(tmp_path, monkeypatch):
    """Manager 2026-11-28, after the third cut bug (a title at 200, then asks at 80): a 500-character ask, done part, left list,
    quote and review reason pass whole through verify, the plan, the apply comment and the rows; a long title is refused, not cut."""
    from fichero_builder import triage
    sha = _repo(tmp_path)
    monkeypatch.setattr(journal, "STATE", tmp_path)
    long = lambda w: (w + " ") * (500 // (len(w) + 1)) + "end"  # noqa: E731
    ask, done, left = long("ask"), long("done"), long("left")
    quote = "Modes are gone (owner 2026-09-18: nodes, not modes). " + long("q")
    (tmp_path / "docs" / "s.md").write_text(f"- `x.y` [OK] (#1) — {long('line')}.\n{quote}\n")
    monkeypatch.setattr(triage, "spec_files", lambda root: [tmp_path / "docs" / "s.md"])
    i = {"number": 10, "title": "A title", "body": f"Please: {ask}. And {long('line')}"}
    v = lambda o: bt.verify(tmp_path, i, o, "integration", exists=lambda m: True)  # noqa: E731
    fx = v({"class": "fixed", "asks": [{"ask": ask, "sha": sha}]})
    rs = v({"class": "residue", "title": "What is left, in short", "left": left, "done": done, "sha": sha})
    ob = v({"class": "obsolete", "file": "docs/s.md", "quote": quote})
    so = v({"class": "spec-ok", "spec_id": "x.y", "ask": ask, "line": long("line"), "covers": "whole"})
    assert ask in fx["evidence"] and done in rs["evidence"] and left in rs["evidence"] and quote in ob["evidence"] and ask in so["evidence"]
    assert ask in v({"class": "fixed", "asks": [{"ask": ask, "sha": "0" * 40}]})["evidence"], "a question's reason too"
    why = long("because")
    assert v({"class": "question", "why": why})["evidence"] == why
    t500 = v({"class": "residue", "title": long("t"), "left": left, "done": done, "sha": sha})
    assert t500["class"] == "question" and "characters" in t500["evidence"], "a long title is refused, never cut"
    bt.plan_path().write_text(json.dumps({"decisions": [fx, rs, ob]}))
    calls = []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or '{"body": "b"}')
    reason = long("reason")
    out = bt.apply(tmp_path, ask=lambda q: f"AGREE\n{reason}\nand a third line")
    assert out["closed"] == 3
    text = "\n".join(str(x) for a in calls for x in a)
    assert ask in text and done in text and left in text and quote in text, "the comments carry them whole"
    rows = journal.read()
    assert any(r.get("why") == f"{reason} and a third line" for r in rows if r.get("what") == "reviewed"), "the review's reason, whole"


def test_the_judge_reads_each_issue_body_whole_and_one_over_the_limit_is_a_question(tmp_path):
    """Manager 2026-11-28: the body went to the judge cut at 800, so it could not list asks past that (#6311, #1646)."""
    _repo(tmp_path)
    tail = "and the last ask, far down the body"
    seen = []
    issues = [{"number": 1, "title": "t", "body": "x " * 2000 + tail}, {"number": 2, "title": "u", "body": "y" * (bt.BODY_MAX + 1)}]
    out, usd = bt.judge_batch(tmp_path, issues, "integration", lambda p: seen.append(p) or ("", 0.5))
    assert tail in seen[0] and "y" * 100 not in seen[0], "the whole body is sent; the one over the limit is not sent at all"
    d = {x["issue"]: x for x in out}
    assert d[2]["class"] == "question" and str(bt.BODY_MAX) in d[2]["evidence"] and d[1]["class"] == "question"
    assert bt.judge_batch(tmp_path, issues[1:], "integration", lambda p: seen.append(p) or ("", 9.0))[1] == 0.0, "no call when none fits"


def test_recheck_reads_every_held_fixed_and_closes_only_those_the_review_agrees_with(tmp_path, monkeypatch):
    """Manager 2026-11-28: one bad sample held good closes; the held ones are each read, once."""
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "harness.toml").write_text("")
    dec = [{"issue": n, "title": f"t{n}", "class": "fixed", "evidence": f"e{n}", "action": "close", "judged": "2000-01-01T00:00:00"} for n in (1, 2, 3)]
    dec.append({"issue": 4, "title": "t4", "class": "residue", "evidence": "e4", "action": "retitle", "new_title": "left of 4"})
    bt.plan_path().write_text(json.dumps({"decisions": dec}))
    for n, c in ((1, "fixed"), (2, "fixed"), (3, "fixed"), (4, "residue")):
        journal.append("triage-bulk", what="held", batch="tb-1-4", issue=n, cls=c)
    journal.append("triage-bulk", what="closed", batch="tb-x", issue=3, cls="fixed")  # closed since: never read again
    calls, asked = [], []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or '{"body": "b"}')
    r = bt.recheck(tmp_path, ask=lambda q: asked.append(q) or ("AGREE\nshown" if "#1 " in q else "DISAGREE\nnot shown"))
    assert (r["closed"], r["kept"]) == (1, 1) and len(asked) == 2, "every held fixed read, one by one; the residue is not a fixed"
    assert [a[2] for a in calls if a[:2] == ("issue", "close")] == ["1"]
    assert bt.recheck(tmp_path, ask=lambda q: asked.append(q) or "AGREE") == {"batch": "", "closed": 0, "kept": 0} and len(asked) == 2, "read once"
    assert bt.undo(tmp_path, r["batch"]) == 1
    r2 = bt.recheck(tmp_path, cls="residue", ask=lambda q: "AGREE\nleft is shown")
    assert r2["closed"] == 1 and ("issue", "edit", "4", "--title", "left of 4") in calls and not any(a[:3] == ("issue", "close", "4") for a in calls)
    assert bt.undo(tmp_path, r2["batch"]) == 1 and ("issue", "edit", "4", "--title", "t4") in calls, "undo restores the title"


def test_the_sweep_of_part_of_issues_plans_only_the_named_ones_and_applies_only_fixed_by_kind(tmp_path, monkeypatch):
    """#8090: `plan --only` keeps the named numbers; `apply --only-class fixed` closes an internal issue and labels the one the person sees."""
    from fichero_builder import landed
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "harness.toml").write_text('[models]\nreviewer_fast = { provider = "claude-code", model = "sonnet" }\n')
    dec = [{"issue": 1, "title": "t1", "class": "fixed", "evidence": "e1", "action": "close"},
           {"issue": 2, "title": "t2", "class": "fixed", "evidence": "e2", "action": "close"},
           {"issue": 3, "title": "t3", "class": "duplicate", "evidence": "e3", "action": "close"}]
    bt.plan_path().write_text(json.dumps({"decisions": dec}))
    calls = []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or ('{"body": "b"}' if a[:2] == ("issue", "view") else ""))
    monkeypatch.setattr(landed, "visible_issues", lambda gh, numbers, files: {2})
    r = bt.apply(tmp_path, ask=lambda p: "AGREE\nok", only_class="fixed")
    assert r["closed"] == 2 and not [a for a in calls if a[:3] == ("issue", "close", "3")], "only the fixed class"
    assert [a for a in calls if a[:2] == ("issue", "close")][0][2] == "1"
    assert ("issue", "edit", "2", "--add-label", closure.HOLD_LABEL) in calls and not [a for a in calls if a[:3] == ("issue", "close", "2")]
    assert any(x.get("what") == "labelled" and x["issue"] == 2 for x in journal.read())


def test_a_labelled_issue_is_not_taken_again_by_the_next_apply_and_undo_removes_the_label(tmp_path, monkeypatch):
    from fichero_builder import landed
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "harness.toml").write_text('[models]\nreviewer_fast = { provider = "claude-code", model = "sonnet" }\n')
    bt.plan_path().write_text(json.dumps({"decisions": [{"issue": 2, "title": "t2", "class": "fixed", "evidence": "e2", "action": "close"}]}))
    calls = []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or ('{"body": "b"}' if a[:2] == ("issue", "view") else ""))
    monkeypatch.setattr(landed, "visible_issues", lambda gh, numbers, files: {2})
    r = bt.apply(tmp_path, ask=lambda p: "AGREE\nok", only_class="fixed")
    assert bt.apply(tmp_path, ask=lambda p: "AGREE\nok", only_class="fixed")["batch"] == "", "the second apply has nothing left"
    assert len([a for a in calls if a[:2] == ("issue", "comment")]) == 0
    assert bt.undo(tmp_path, r["batch"]) == 1 and ("issue", "edit", "2", "--remove-label", closure.HOLD_LABEL) in calls


def test_visible_fixed_work_goes_through_the_closure_decision_label_test_no_comment_no_close(tmp_path, monkeypatch):
    """#8414 rule (3): the backlog triage asks closure.decide for work the person sees (--only-class fixed): complete, it gets
    needs-your-test and no comment; an unfinished owning bullet or a needs-your-test label holds it with nothing written."""
    from fichero_builder import landed
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "harness.toml").write_text('[models]\nreviewer_fast = { provider = "claude-code", model = "sonnet" }\n')
    bt.plan_path().write_text(json.dumps({"decisions": [{"issue": n, "title": f"t{n}", "class": "fixed", "evidence": f"e{n}", "action": "close"} for n in (2, 5, 6)]}))
    calls = []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or (("needs-your-test" if a[2] == "6" else "") if "labels" in a else '{"body": "b"}'))
    monkeypatch.setattr(landed, "visible_issues", lambda gh, numbers, files: {2, 5, 6})
    monkeypatch.setattr(closure, "owning", lambda root=None, flipped=(): {5: [("a.b", "[GAP]")]})
    r = bt.apply(tmp_path, ask=lambda p: "AGREE\nok", only_class="fixed")
    writes = [a for a in calls if a[:2] != ("issue", "view")]
    assert writes == [("issue", "edit", "2", "--add-label", closure.HOLD_LABEL)], "one label, no comment, no close, nothing on 5 or 6"
    assert (r["closed"], r["held"]) == (1, 2)
    assert bt.undo(tmp_path, r["batch"]) == 1 and calls[-1] == ("issue", "edit", "2", "--remove-label", closure.HOLD_LABEL), "undo removes it, no comment"


def test_undo_reaches_an_old_batch_beyond_the_journal_row_caps(tmp_path, monkeypatch):
    """#8550: the loop's row caps must not cut the history undo, apply and recheck read: an old batch is still undone."""
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(journal, "ROWS_CAP", 20)
    monkeypatch.setattr(journal, "KEY_CAP", 20)
    monkeypatch.setattr(journal, "HARD_CAP", 30)
    journal._CACHED.clear()
    journal.append("triage-bulk", what="closed", batch="tb-old", issue=7, cls="fixed")
    journal.append("triage-bulk", what="retitled", batch="tb-old", issue=8, was="old title")
    for i in range(100):
        journal.append("triage-bulk", what="held", batch=f"tb-{i}", issue=1000 + i, cls="fixed")
        journal.append("check", state=f"x{i}")
    calls = []
    monkeypatch.setattr(bt, "_gh", lambda gh, root, *a: calls.append(a) or "")
    assert bt.undo(tmp_path, "tb-old") == 2 and ("issue", "reopen", "7", "--comment", "Reopened: batch tb-old of the backlog triage was undone.") in calls
    assert bt.undo(tmp_path, "tb-old") == 0, "undone once"


def test_a_turn_limit_is_passed_to_the_claude_call(tmp_path, monkeypatch):
    import types

    from fichero_builder import jail
    seen = {}
    j = types.SimpleNamespace(user="fichero-worker", workroot=str(tmp_path), mkdtemp=lambda p: str(tmp_path),
                              argv=lambda argv, cwd=None: argv)
    monkeypatch.setattr(jail, "load", lambda root: j)
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "claude").write_text("")
    monkeypatch.setattr(bt.subprocess, "run", lambda argv, **k: seen.update(argv=argv) or bt.subprocess.CompletedProcess(argv, 0, "AGREE", ""))
    bt.ask_model(tmp_path, "the prompt", "sonnet", max_turns=1)
    assert "--max-turns 1 --tools '' " in seen["argv"][-1], "a turn limit comes with every tool off"
