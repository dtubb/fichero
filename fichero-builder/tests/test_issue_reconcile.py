"""The issue/spec reconcile's pure decision logic (parse, classify, TSV round trip) is self-checking."""

import json

from fichero_builder import issue_reconcile


def _load():
    return issue_reconcile


def test_self_test_passes():
    assert _load().self_test() == 0


SPEC = """# S
> Milestone: m1

- `a.done` — **[BUILT]** (#1) pinned by `test_one`
- `a.half` — **[PARTIAL]** (#2) not all built, `test_two`
- `a.bug-done` — **[OK]** (#3) pinned by `test_three`
- `a.bug-notest` — **[OK]** (#4) works
"""

FAKE_GH = r"""#!/usr/bin/env python3
import json, sys, os
d = os.environ["FAKE_GH_DIR"]
a = sys.argv[1:]
open(d + "/calls", "a").write(" ".join(a) + "\n")
issues = json.load(open(d + "/issues.json"))
if a[:2] == ["issue", "view"]:
    n = a[2]
    if n not in issues:
        sys.exit(1)
    if "comments" in a:
        print("\n".join(issues[n].get("comments", [])))
    elif ".labels[].name" in a:
        print("\n".join(issues[n]["labels"]))
    else:
        print(json.dumps({"state": issues[n]["state"], "labels": [{"name": x} for x in issues[n]["labels"]]}))
elif a[:2] == ["issue", "comment"]:
    issues[a[2]].setdefault("comments", []).append(sys.stdin.read())
    json.dump(issues, open(d + "/issues.json", "w"))
elif a[:2] == ["issue", "close"]:
    issues[a[2]]["state"] = "CLOSED"
    json.dump(issues, open(d + "/issues.json", "w"))
elif a[:2] == ["issue", "list"]:
    print(json.dumps([{"number": int(n), "labels": [{"name": x} for x in i["labels"]]}
                      for n, i in issues.items() if i["state"] == "OPEN"]))
"""


def _fake(tmp_path, monkeypatch, issues):
    mod = _load()
    gh = tmp_path / "gh"
    gh.write_text(FAKE_GH)
    gh.chmod(0o755)
    (tmp_path / "issues.json").write_text(json.dumps(issues))
    monkeypatch.setenv("FAKE_GH_DIR", str(tmp_path))
    monkeypatch.setattr(mod, "GH", str(gh))
    monkeypatch.setattr(mod, "ensure_ref", lambda ref: None)  # the ref is a stand-in: no git repo is read
    monkeypatch.setattr(mod, "load_specs", lambda ref: [("docs/s.md", SPEC)])
    monkeypatch.setattr(mod, "load_fixes", lambda ref: {4: ["fff111222"]})
    monkeypatch.setattr(mod, "test_missing_on_ref", lambda ref, names: set())
    monkeypatch.setattr(mod, "built_in", lambda ref, tests: f"Built in 1234567 (feat: x); test t.py::{tests[0]}.")
    return mod, lambda: json.loads((tmp_path / "issues.json").read_text())


def _issues(*spec):
    return {str(n): {"state": "OPEN", "labels": lb} for n, lb in spec}


def test_after_a_landing_done_issues_close_with_the_sha_bullets_and_tests_and_kept_ones_get_one_comment(tmp_path, monkeypatch):
    mod, state = _fake(tmp_path, monkeypatch, _issues((1, []), (2, []), (3, ["type:bug"]), (4, ["type:bug"]), (5, [])))
    out = {r["issue"]: r for r in mod.after_landing([1, 2, 3, 4, 5, 6], "HEAD", "abcdef123456789")}
    s = state()
    assert [out[n]["cls"] for n in (1, 2, 3, 4, 5)] == ["CLOSE-A", "KEEP", "CLOSE-A", "KEEP", "NO-SPEC"]
    assert out[6]["cls"] == "UNREAD", "an issue gh cannot read is said, never a traceback"
    assert s["1"]["state"] == "CLOSED" and s["3"]["state"] == "CLOSED"
    c = s["1"]["comments"][0]
    assert "abcdef123" in c and "a.done" in c and "`test_one`" in c
    assert s["2"]["state"] == "OPEN" and len(s["2"]["comments"]) == 1 and "a.half [PARTIAL]" in s["2"]["comments"][0]
    assert s["4"]["state"] == "OPEN" and "never closed without" in s["4"]["comments"][0], "a type:bug with no test is never closed (and a fix commit does not change that)"
    assert s["5"]["state"] == "OPEN"
    mod.after_landing([2], "HEAD", "abcdef123456789")
    assert len(state()["2"]["comments"]) == 1, "the same 'what is left' is not commented twice"


def test_an_already_closed_issue_is_left_alone(tmp_path, monkeypatch):
    mod, state = _fake(tmp_path, monkeypatch, {"1": {"state": "CLOSED", "labels": []}})
    assert mod.after_landing([1], "HEAD", "abc") == []
    assert "comments" not in state()["1"]


def test_nightly_writes_the_tsv_and_one_summary_and_closes_only_the_done(tmp_path, monkeypatch):
    mod, state = _fake(tmp_path, monkeypatch, _issues((1, []), (2, []), (4, ["type:bug"]), (7, [])))
    tsv = tmp_path / "out.tsv"
    summary = mod.nightly("HEAD", str(tsv))
    assert summary["open"] == 4 and summary["CLOSE-A"] == 1 and summary["KEEP"] == 2 and summary["NO-SPEC"] == 1 and summary["closed"] == 1
    assert [r.cls for r in mod.read_tsv(str(tsv))] == ["CLOSE-A", "KEEP", "KEEP", "NO-SPEC"]
    s = state()
    assert [s[n]["state"] for n in ("1", "2", "4", "7")] == ["CLOSED", "OPEN", "OPEN", "OPEN"]
    assert "comments" not in s["2"], "the nightly comments only on a close"


def test_only_the_cited_issues_tests_are_looked_up_and_in_one_git_grep(tmp_path, monkeypatch):
    mod, _ = _fake(tmp_path, monkeypatch, _issues((1, []), (3, ["type:bug"])))
    seen = []
    monkeypatch.setattr(mod, "test_missing_on_ref", lambda ref, names: (seen.append(set(names)), set())[1])
    mod.reconcile({1: False}, "HEAD")
    assert seen == [{"test_one"}], "the other bullets' tests are not read"
    calls = []
    monkeypatch.undo()
    monkeypatch.setattr(mod.subprocess, "run", lambda argv, **k: (calls.append(argv), mod.subprocess.CompletedProcess(argv, 1, "def test_n3\n", ""))[1])
    missing = mod.test_missing_on_ref("HEAD", {f"test_n{i}" for i in range(450)})
    assert len(calls) == 2 and calls[1][:2] == ["git", "ls-tree"] and "test_n3" not in missing and len(missing) == 449, \
        "450 names: one grep and one tree listing (for names that are a test file's stem), not 450"


def _git_in(cwd, *a):
    import subprocess
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, check=True).stdout.strip()


def test_a_landing_whose_sha_is_only_on_the_remote_is_fetched_and_read(tmp_path, monkeypatch):
    """#6848: the reconcile ran `git ls-tree <sha>` in a clone without the landed sha and exited 128; it fetches first."""
    remote, other, clone = tmp_path / "remote.git", tmp_path / "other", tmp_path / "clone"
    _git_in(tmp_path, "init", "--bare", "-b", "main", str(remote))
    _git_in(tmp_path, "clone", "-q", str(remote), str(clone))
    (clone / "a.txt").write_text("1")
    _git_in(clone, "add", "."), _git_in(clone, "commit", "-qm", "one"), _git_in(clone, "push", "-q", "origin", "main")
    _git_in(tmp_path, "clone", "-q", str(remote), str(other))
    (other / "spec.md").write_text("2")
    _git_in(other, "add", "."), _git_in(other, "commit", "-qm", "landed"), _git_in(other, "push", "-q", "origin", "main")
    sha = _git_in(other, "rev-parse", "HEAD")
    monkeypatch.chdir(clone)
    mod = issue_reconcile
    import subprocess

    import pytest

    with pytest.raises(subprocess.CalledProcessError):
        mod._git("ls-tree", "-r", "--name-only", sha)  # the failure the audit saw
    mod.ensure_ref(sha)
    assert "spec.md" in mod._git("ls-tree", "-r", "--name-only", sha)


def test_after_landing_fetches_the_sha_before_it_reads_and_a_sha_nobody_has_is_said_per_issue(tmp_path, monkeypatch):
    mod, state = _fake(tmp_path, monkeypatch, _issues((1, []), (3, ["type:bug"])))
    seen = []
    monkeypatch.setattr(mod, "ensure_ref", lambda ref: seen.append(ref))
    assert mod.after_landing([1], "abc123", "abc123")[0]["cls"] == "CLOSE-A" and seen == ["abc123"]
    import subprocess

    def boom(ref):
        raise subprocess.CalledProcessError(128, ["git", "fetch"], "", "no such sha")
    monkeypatch.setattr(mod, "ensure_ref", boom)
    out = mod.after_landing([3], "abc123", "abc123")
    assert out[0]["issue"] == 3 and out[0]["cls"] == "UNREAD" and "reconcile failed" in out[0]["note"]


def _git(d, *a):
    import subprocess
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout


def test_a_test_named_by_its_file_stem_is_present_and_the_evidence_names_the_commit_that_added_it(tmp_path, monkeypatch):
    """2026-11-27: 43 issues stayed MISSING-TEST because their [OK] bullets name a test file by its stem."""
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "t@t"), _git(tmp_path, "config", "user.name", "t")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_paragraph_selection.py").write_text("def test_picks():\n    pass\n")
    _git(tmp_path, "add", "."), _git(tmp_path, "commit", "-qm", "feat: paragraph selection")
    sha = _git(tmp_path, "rev-parse", "--short=7", "HEAD").strip()
    monkeypatch.chdir(tmp_path)
    mod = _load()
    assert mod.test_missing_on_ref("HEAD", {"test_paragraph_selection", "test_picks", "test_absent"}) == {"test_absent"}
    assert mod.built_in("HEAD", ["test_paragraph_selection"]) == f"Built in {sha} (feat: paragraph selection); test tests/test_paragraph_selection.py."
    assert mod.built_in("HEAD", ["test_picks"]) == f"Built in {sha} (feat: paragraph selection); test tests/test_paragraph_selection.py::test_picks."


def test_apply_partly_closes_the_done_comments_only_a_partly_built_row_and_moves_no_milestone(tmp_path, monkeypatch):
    mod, state = _fake(tmp_path, monkeypatch, _issues((1, []), (2, []), (7, [])))
    rows = [mod.Row(1, "CLOSE-A", ["a.done [BUILT] (docs/s.md)"], tests=["test_one"]),
            mod.Row(2, "KEEP", ["a.ok [OK] (docs/s.md)", "a.half [PARTIAL] (docs/s.md)"], "m1", left=["a.half [PARTIAL] (docs/s.md)"]),
            mod.Row(7, "KEEP", ["a.gap [GAP] (docs/s.md)"], "m1", left=["a.gap [GAP] (docs/s.md)"])]
    counts = mod.apply_rows(rows, milestones=False, keep_comments=True, ref="HEAD", partly_only=True)
    s = state()
    assert s["1"]["state"] == "CLOSED" and s["1"]["comments"][0].startswith("Built in 1234567 (feat: x); test t.py::test_one.")
    assert "Partly built" in s["2"]["comments"][0] and s["2"]["state"] == "OPEN"
    assert "comments" not in s["7"], "nothing built: no comment"
    assert counts == {"closed": 1, "kept-milestone": 0, "kept-commented": 1, "errors": 0}
    assert "milestone" not in (tmp_path / "calls").read_text()


LIST_GH = """#!/usr/bin/env python3
import json, sys
if "--state" in sys.argv and sys.argv[sys.argv.index("--state") + 1] == "open":
    print(json.dumps([
        {"number": 2, "title": "t", "body": "", "labels": [{"name": "type:bug"}], "milestone": {"title": "m2"}},
        {"number": 9, "title": "t", "body": "", "labels": [], "milestone": None}]))
else:
    sys.exit(3)
"""


def _list_gh(tmp_path):
    gh = tmp_path / "gh"
    gh.write_text(LIST_GH)
    gh.chmod(0o755)
    return str(gh)


def test_issue_rows_gives_label_names_and_the_milestone_title_and_raises_when_gh_fails(tmp_path):
    gh = _list_gh(tmp_path)
    rows = issue_reconcile.issue_rows("open", "number,title,body,labels,milestone", 10, gh=gh)
    assert [(r["number"], r["labels"], r["milestone"]) for r in rows] == [(2, ["type:bug"], "m2"), (9, [], "")]
    import pytest
    with pytest.raises(RuntimeError, match="gh issue list failed"):
        issue_reconcile.issue_rows("closed", "number", 10, gh=gh)


def test_link_audit_reads_issues_through_issue_data_and_compares_the_milestone_title(tmp_path, monkeypatch):
    mod = issue_reconcile
    monkeypatch.setattr(mod, "GH", _list_gh(tmp_path))
    monkeypatch.setattr(mod, "load_specs", lambda ref: [("docs/s.md", SPEC)])
    monkeypatch.setattr(mod, "_git", lambda *a: "")
    monkeypatch.setattr(mod, "milestone_data", lambda: {"m1": {"title": "m1", "number": 1, "open_issues": 1, "closed_issues": 0}})
    assert list(mod.issue_data()) == [2, 9] and mod.issue_data()[2]["milestone"] == "m2"
    a = mod.link_audit("HEAD")
    assert a["1-no-spec-link"] == [9], "#2 is owned by a.half; #9 is owned by nothing"
    assert [(r["number"], r["have"], r["want"]) for r in a["3-milestone-mismatch"]] == [(2, "m2", ["m1"])]
    assert [r["id"] for r in a["2-nonok-no-open-issue"]] == []
    assert a["4-spec-milestone"] == []


def test_nightly_says_each_action_and_comments_a_partly_done_issue_once(tmp_path, monkeypatch):
    """#8622: bullets flipped by earlier landings close their issue in the nightly; a partly done issue gets one 'what is left' comment
    (never twice); every close or comment is named in the summary the queue journals; needs-your-test holds."""
    mod, state = _fake(tmp_path, monkeypatch, _issues((1, []), (8, []), (9, ["needs-your-test"])))
    spec = "# S\n> Milestone: m1\n\n- `a.done` — **[OK]** (#1) pinned by `test_one`\n- `a.x` — **[OK]** (#8) pinned by `test_one`\n" \
           "- `a.y` — **[GAP]** (#8) not built\n- `a.z` — **[OK]** (#9) pinned by `test_one`\n"
    monkeypatch.setattr(mod, "load_specs", lambda ref: [("docs/s.md", spec)])
    first = mod.nightly("HEAD", str(tmp_path / "o.tsv"))
    s = state()
    assert s["1"]["state"] == "CLOSED" and s["9"]["state"] == "OPEN" and "comments" not in s["9"]
    assert s["8"]["state"] == "OPEN" and len(s["8"]["comments"]) == 1 and "a.y" in s["8"]["comments"][0]
    assert sorted((a["issue"], a["action"]) for a in first["actions"]) == [(1, "closed"), (8, "commented")]
    again = mod.nightly("HEAD", str(tmp_path / "o.tsv"))
    assert len(state()["8"]["comments"]) == 1 and again["actions"] == []


def test_nightly_comments_no_partly_done_issue_labelled_needs_your_test_and_none_with_nothing_left(tmp_path, monkeypatch):
    """#8622 review: the KEEP branch reads the labels like the CLOSE branch; a partly done needs-your-test issue gets no comment."""
    mod, state = _fake(tmp_path, monkeypatch, _issues((8, []), (10, ["needs-your-test"])))
    spec = "# S\n> Milestone: m1\n\n- `a.x` — **[OK]** (#8) pinned by `test_one`\n- `a.y` — **[GAP]** (#8) not built\n" \
           "- `a.p` — **[OK]** (#10) pinned by `test_one`\n- `a.q` — **[GAP]** (#10) not built\n"
    monkeypatch.setattr(mod, "load_specs", lambda ref: [("docs/s.md", spec)])
    got = mod.nightly("HEAD", str(tmp_path / "o.tsv"))
    s = state()
    assert len(s["8"]["comments"]) == 1 and "comments" not in s["10"], "the labelled one is held, the other is told"
    assert [(a["issue"], a["action"]) for a in got["actions"]] == [(8, "commented")]
    views = [c for c in (tmp_path / "calls").read_text().splitlines() if "issue view" in c and "labels" in c]
    assert not any(c.split()[2] in ("8", "10") for c in views), "the KEEP rows read the labels the one list call returned"
