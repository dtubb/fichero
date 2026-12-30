"""local.review.issues-fetched-and-applied-by-the-builder: the builder fetches a named milestone's issues into the brief, applies the
worker's `_issue-actions/<spec>.txt` with gh after the commit lands, and refuses a bad line with a row. A fake gh throughout."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from fichero_builder import issue_actions, journal, queue

SPEC = """# Widgets

> **Status: APPROVED**
> Milestone: widgets

## Build order

### Stage 1

#### Step 1.1 — Index
- Behaviours: `a.b`
- Tests: `t.py`
- Size: S
"""


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    yield tmp_path
    _wait_steps()  # a landing's steps sync never writes into the next test's journal


def fake_gh(tmp_path):
    """Records each call as one JSON line; answers the lists, the label list and the milestones."""
    log = tmp_path / "gh.jsonl"
    gh = tmp_path / "gh"
    gh.write_text(f"""#!/bin/sh
'''exec' "{sys.executable}" "$0" "$@"
' '''
import json, sys
a = sys.argv[1:]
open({str(log)!r}, "a").write(json.dumps(a) + "\\n")
if a[:2] == ["issue", "list"]:
    if "closed" in a:
        print(json.dumps([{{"number": 3, "title": "old widget thing"}}]))
    elif "--search" in a:
        print(json.dumps([{{"number": 40, "title": "widgets are slow", "milestone": {{"title": "Next"}}}},
                          {{"number": 41, "title": "unrelated", "milestone": None}},
                          {{"number": 12, "title": "widgets in the milestone", "milestone": {{"title": "widgets"}}}}]))
    elif "--milestone" in a:
        print(json.dumps([{{"number": 12, "title": "widgets in the milestone", "body": "x" * 500, "labels": [{{"name": "bug"}}]}}]))
    else:
        print("[]")
elif a[:2] == ["label", "list"]:
    print("[]")
elif a[0] == "api" and a[1].startswith("repos/{{owner}}/{{repo}}/milestones?") and "--paginate" in a:
    print(json.dumps([{{"number": 9, "title": "widgets", "open_issues": 1, "closed_issues": 0}}]))
elif a[:2] == ["issue", "view"]:
    print(json.dumps({{"state": "OPEN", "labels": [], "title": "t"}}))
elif a[:2] == ["issue", "create"]:
    print("https://example.invalid/o/r/issues/77")
""")
    gh.chmod(0o755)
    return str(gh), log


def calls(log):
    return [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []


def test_the_fetch_puts_open_closed_and_elsewhere_issues_in_the_brief(tmp_path):
    gh, log = fake_gh(tmp_path)
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "widgets.md").write_text(SPEC)
    text = issue_actions.brief_block("Step: do it\nSpec: specs/widgets.md\n", tmp_path, gh=gh)
    assert "## Issues of milestone `widgets`" in text
    assert "- #12 widgets in the milestone [bug]: " + "x" * issue_actions.BODY_CHARS in text and "x" * (issue_actions.BODY_CHARS + 1) not in text
    assert "- #3 old widget thing" in text
    assert "- #40 widgets are slow (Next)" in text and "#41" not in text and text.count("#12") == 1
    assert "map #N Step N.M" in text  # the worker is told the action-file format
    assert issue_actions.brief_block("x\n" + text, tmp_path, gh=gh) == ""  # once only
    assert issue_actions.brief_block("no milestone named", tmp_path, gh=gh) == ""
    assert any("--milestone" in c and "open" in c for c in calls(log))


def test_a_milestone_flag_names_the_milestone_too(tmp_path):
    gh, _ = fake_gh(tmp_path)
    assert "`widgets`" in issue_actions.brief_block("run `builder milestone --milestone widgets`", tmp_path, gh=gh)


def test_the_brief_block_is_not_scanned_but_text_after_it_still_is():
    block = f"## Issues of milestone `m`\n- #1 x: gh issue close 4\n{issue_actions.END}\n"
    assert queue.brief_preflight("Do it.\n\n" + block, "lane") == []
    assert queue.brief_preflight("Run gh issue list yourself.\n\n" + block, "lane")  # the ask above is scanned
    assert queue.brief_preflight("Do it.\n\n" + block + "\nNote: run gh issue close 5\n", "lane")  # a note after it is scanned


def test_each_line_kind_parses_and_a_bad_line_is_refused():
    acts, bad = issue_actions.parse("""map #5 Step 1.2
close #6 done : the code does it
close #7 duplicate #5 : same
move #8 to-milestone Next release
file "A new thing" Step 1.3 : do the thing
milestone-description : the widgets work

close #9 duplicate : no number
close #9 done #5 : a done has no #M
close #5 duplicate #5 : itself
shrug #1
""")
    assert [a["kind"] for a in acts] == ["map", "close", "close", "move", "file", "milestone-description"]
    assert bad == ["close #9 duplicate : no number", "close #9 done #5 : a done has no #M", "close #5 duplicate #5 : itself", "shrug #1"]


def landed_repo(tmp_path, actions):
    wt = tmp_path / "wt"
    subprocess.run(["git", "init", "-q", str(wt)], check=True)
    sp = wt / "docs/contributor_manual/specs/harness"
    (sp).mkdir(parents=True)
    (sp / "widgets.md").write_text(SPEC)
    d = wt / issue_actions.DIR
    d.mkdir(parents=True)
    (d / "widgets.txt").write_text(actions)
    g = ["git", "-C", str(wt), "-c", "user.name=T", "-c", "user.email=t@t"]
    subprocess.run([*g, "add", "-A"], check=True)
    subprocess.run([*g, "commit", "-q", "-m", "x"], check=True)
    return wt, subprocess.run([*g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def test_landing_applies_each_kind_with_the_right_gh_call_and_deletes_the_file(state):
    gh, log = fake_gh(state)
    wt, head = landed_repo(state, """map #5 Step 1.1
close #6 obsolete : gone
close #7 duplicate #5 : same
move #8 to-milestone Next
file "New" Step 1.1 : body text
milestone-description : the widgets
bad line
""")
    done = issue_actions.apply_landed({"id": "L", "worktree": str(wt)}, head, gh=gh, root=wt)
    _wait_steps()
    c = calls(log)
    assert ["issue", "edit", "5", "--add-label", "step:1.1"] in c
    assert any(x[:3] == ["issue", "close", "6"] and "not planned" in x for x in c)
    assert any(x[:3] == ["issue", "close", "7"] and any("Duplicate of #5" in y or "duplicate of #5" in y for y in x) for x in c)
    assert ["issue", "edit", "8", "--milestone", "Next"] in c
    create = next(x for x in c if x[:2] == ["issue", "create"])
    assert create[create.index("--label") + 1] == "filed-by-claude,step:1.1" and create[create.index("--milestone") + 1] == "widgets"
    assert ["api", "-X", "PATCH", "repos/{owner}/{repo}/milestones/9", "-f", "description=the widgets"] in c
    assert any(x[:2] == ["issue", "list"] and "--milestone" in x and "widgets" in x for x in c)  # builder steps looked for the step issue
    rows = [r for r in journal.read() if r["event"] == "issue-action"]
    assert [r["kind"] for r in rows if r["applied"]].count("steps") == 1
    assert [r["kind"] for r in rows if not r["applied"]] == ["refused"] and rows[0]["line"] == "bad line"
    assert sum(r["applied"] for r in rows) == 7  # six action lines + builder steps
    assert done == [issue_actions.DIR + "widgets.txt"] and not (wt / done[0]).exists()
    again = subprocess.run(["git", "-C", str(wt), "log", "-1", "--format=%B"], capture_output=True, text=True).stdout
    assert "Written-By:" in again


def test_a_gh_failure_keeps_the_file_and_a_second_landing_skips_the_applied_lines(state):
    gh, log = fake_gh(state)
    wt, head = landed_repo(state, "map #5 Step 1.1\nmilestone-description : x\n")
    bad = state / "gh-bad"
    bad.write_text("#!/bin/sh\nexit 1\n")
    bad.chmod(0o755)
    assert issue_actions.apply_landed({"id": "L", "worktree": str(wt)}, head, gh=str(bad), root=wt) == []
    assert (wt / issue_actions.DIR / "widgets.txt").exists()
    assert not any(r["applied"] for r in journal.read() if r["event"] == "issue-action")
    journal.append("issue-action", lane="L", spec="widgets", line="map #5 Step 1.1", kind="map", applied=True, detail="")
    issue_actions.apply_landed({"id": "L", "worktree": str(wt)}, head, gh=gh, root=wt)
    assert not any(x[:2] == ["issue", "edit"] and "5" in x for x in calls(log))  # already applied: not again


def test_the_deletion_commits_only_its_own_path(state):
    gh, _ = fake_gh(state)
    wt, head = landed_repo(state, "map #5 Step 1.1\n")
    (wt / "other.txt").write_text("staged by someone else")
    subprocess.run(["git", "-C", str(wt), "add", "other.txt"], check=True)
    issue_actions.apply_landed({"id": "L", "worktree": str(wt)}, head, gh=gh, root=wt)
    shown = subprocess.run(["git", "-C", str(wt), "show", "--name-only", "--format=", "HEAD"], capture_output=True, text=True).stdout.split()
    assert shown == [issue_actions.DIR + "widgets.txt"]
    assert "other.txt" in subprocess.run(["git", "-C", str(wt), "diff", "--cached", "--name-only"], capture_output=True, text=True).stdout


def _wait_steps():
    """Until the steps-sync thread has ended: a thread left running writes its row into the next test's journal (the base canary, under load,
    outran the 30 s join this had). A hung thread fails here instead of leaking."""
    t = issue_actions.WORKER
    if t:
        t.join(600)
        assert not t.is_alive(), "the steps-sync thread still runs after 600 s"


def test_the_steps_sync_runs_off_the_caller_one_thread_and_a_failure_is_one_row(state, monkeypatch):
    """#7723/#7724: the caller (the loop's tick) returns while the sync runs; requests made meanwhile wait for the one thread, the same spec
    twice is one run; a sync that fails (a milestone gh will not create) is ONE row, not one per step."""
    import threading
    from fichero_builder import steps
    gate, ran, started = threading.Event(), [], threading.Event()

    def fake_run(spec, **kw):
        started.set()
        gate.wait(10)
        ran.append(spec)
        if spec == "bad.md":
            raise steps.Refused("the milestone bad is missing and could not be created")
    monkeypatch.setattr(steps, "run", fake_run)
    monkeypatch.setattr(steps, "link", lambda spec, **kw: {})  # #8651: the link step has its own tests (test_plan_sync.py)
    kw = {"gh": "gh", "cwd": str(state), "lane_id": "L"}
    issue_actions.sync_steps("a.md", "x", stem="a", **kw)
    assert issue_actions.WORKER.is_alive() and ran == []  # returned before the sync finished
    first = issue_actions.WORKER
    assert started.wait(10), "the worker holds a.md"  # #8091: else it could pop bad.md first and run it twice (a Linux run did)
    issue_actions.sync_steps("bad.md", "x", stem="bad", **kw)
    issue_actions.sync_steps("bad.md", "y", stem="bad", **kw)
    assert issue_actions.WORKER is first  # never a second thread
    gate.set()
    _wait_steps()
    assert sorted(ran) == ["a.md", "bad.md"] and issue_actions.WORKER is None
    rows = [r for r in journal.read() if r["event"] == "issue-action" and r["kind"] == "steps"]
    assert sorted((r["spec"], r["applied"]) for r in rows) == [("a", True), ("bad", False)]
