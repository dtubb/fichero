"""dev-workflows.tool.milestone: a milestone's issues under the spec's steps, briefs in build order, questions never guesses."""
from __future__ import annotations

import json
import os
import re
import shlex
import stat
import sys
import types
from pathlib import Path

from fichero_builder import __main__ as cli
from fichero_builder import brief_tool, milestone

SPEC = """# A spec

> Milestone: m1
> **Status: APPROVED by the owner**

## Build order

### Stage 1 — first

#### Step 1.1 — the base
- Behaviours: `a.b.one`
- Tests: t/test_one.py
- Size: S

#### Step 1.2 — on top (#8, #10)
- Behaviours: `a.b.two`
- Tests: t/test_two.py
- Depends on: 1.1
- Size: S
"""
ISSUES = [{"number": 7, "title": "m1 Step 1.1: the base", "body": ""},
          {"number": 8, "title": "on top", "body": "Step: 1.2\nmore"},
          {"number": 9, "title": "a stray bug", "body": "no step here"}]


def test_steps_come_from_the_guards_parser_and_issues_name_their_step(tmp_path):
    (tmp_path / "spec.md").write_text(SPEC)
    steps = milestone.build_order(tmp_path / "spec.md")
    assert [s["number"] for s in steps] == ["1.1", "1.2"] and steps[1]["depends_on"] == ["1.1"]
    assert milestone.spec_slug(tmp_path / "spec.md") == "m1"
    assert [milestone.step_of(i, "m1") for i in ISSUES] == ["1.1", "1.2", None]
    assert milestone.step_of({"number": 1, "title": "pipeline Step 1.1: x", "body": ""}, "m1") is None, "another spec's step"


def test_plan_orders_clusters_and_asks_instead_of_guessing(tmp_path):
    (tmp_path / "spec.md").write_text(SPEC)
    steps = milestone.build_order(tmp_path / "spec.md")
    p = milestone.plan(ISSUES, steps, "m1")
    assert [(c["step"], c["waits"]) for c in p["clusters"]] == [("1.1", []), ("1.2", ["1.1"])], "1.2 waits on 1.1, which still has an open issue"
    assert any("#9" in q and "no build-order step" in q for q in p["questions"])
    waits = [q for q in p["questions"] if "wait" in q]
    assert len(waits) == 1 and "1.2 (after 1.1)" in waits[0], "one line for every wait, not one per step"
    p2 = milestone.plan([i for i in ISSUES if i["number"] == 8], steps, "m1")
    assert [(c["step"], c["waits"]) for c in p2["clusters"]] == [("1.2", [])] and not p2["questions"], "1.1 landed: 1.2 runs"
    assert "does not have" in milestone.plan([{"number": 1, "title": "m1 Step 9.9: x", "body": ""}], steps, "m1")["questions"][0]


def _fake_gh(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (tmp_path / "issues.json").write_text(json.dumps(ISSUES))
    gh = bin_ / "gh"
    gh.write_text(f'''#!/bin/sh
case "$*" in
  "issue list"*) cat {tmp_path}/issues.json ;;
  "repo view"*) echo o/r ;;
  *comments*) echo "[]" ;;
  *issues/7*) echo '[{{"number": 7, "title": "m1 Step 1.1: the base", "body": "do the base", "user": {{"login": "u"}}, "author_association": "OWNER"}}]' ;;
  *issues/8*) echo '[{{"number": 8, "title": "on top", "body": "Step: 1.2", "user": {{"login": "u"}}, "author_association": "OWNER"}}]' ;;
  *) echo "unexpected: $*" >&2; exit 1 ;;
esac
''')
    gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
    return str(gh)


def test_the_verb_writes_one_brief_per_cluster_and_prints_the_questions(tmp_path, capsys):
    (tmp_path / "spec.md").write_text(SPEC)
    (tmp_path / "harness.toml").write_text('[brief]\nrules = "Rule one."\n')
    gh = _fake_gh(tmp_path)
    rc = cli.main(["milestone", "m1", "--spec", str(tmp_path / "spec.md"), "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out"),
                   "--base", "abc1234", "--gh", gh])
    out, err = capsys.readouterr()
    assert rc == 2 and "Step 1.1: #7 ->" in out and "Step 1.2: #8 ->" in out and err.count("QUESTION:") == 2
    brief = (tmp_path / "out" / "brief-step-1.1.txt").read_text()
    assert "Branch step-1.1" in brief and "base abc1234" in brief and "Rule one." in brief and "do the base" in brief
    assert sorted(os.listdir(tmp_path / "out")) == ["brief-step-1.1.txt", "brief-step-1.2.txt"], "a waiting step's brief is written too (the queue runs it after)"


def test_enqueue_puts_each_step_brief_in_the_milestones_lane_in_build_order(tmp_path, monkeypatch):
    from fichero_builder import journal, queue

    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "spec.md").write_text(SPEC)
    (tmp_path / "harness.toml").write_text('[brief]\nrules = "Rule one."\n[jail]\nworkroot = "/wr"\n')
    gh = _fake_gh(tmp_path)
    assert cli.main(["milestone", "m1", "--spec", str(tmp_path / "spec.md"), "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out"),
                     "--base", "abc1234", "--gh", gh, "--enqueue", "--state", str(tmp_path / "s")]) == 2
    lane = queue.load()[0]
    assert lane["id"] == "m1" and lane["worktree"] == "/wr/wt-m1" and lane["cursor"] == 0
    assert [(s["step"], s["issues"], s["waits"]) for s in lane["steps"]] == [("1.1", [7], []), ("1.2", [8], ["1.1"])]
    assert lane["steps"][1]["brief"].endswith("brief-step-1.2.txt")
    brief = (tmp_path / "out" / "brief-step-1.2.txt").read_text()
    assert "Branch lane-m1" in brief and "step-1.2" not in brief.split("\n")[0] and "abc1234" not in brief.split("\n")[0], \
        "a lane works on its own branch and each step starts from what the last one landed"


def test_the_step_label_is_read_first_and_the_title_shape_only_for_an_issue_with_no_step_label():
    """Item 8: `step:N.M` is the key; the title shape and the body line are the fallback for unlabelled issues."""
    labelled = {"number": 9, "title": "a plain title", "body": "", "labels": [{"name": "spec:m1"}, {"name": "step:2.1"}]}
    assert milestone.step_of(labelled, "m1") == "2.1"
    mislabelled_title = {"number": 10, "title": "m1 Step 1.1: old shape", "body": "", "labels": [{"name": "step:1.2"}]}
    assert milestone.step_of(mislabelled_title, "m1") == "1.2", "the label wins over the title"
    assert milestone.step_of({"number": 11, "title": "m1 Step 1.1: x", "body": "", "labels": []}, "m1") == "1.1"


def test_list_issues_asks_gh_for_the_labels(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(milestone.subprocess, "run", lambda argv, **kw: (seen.append(argv), types.SimpleNamespace(returncode=0, stdout="[]", stderr=""))[1])
    assert milestone.list_issues("m1", gh="gh") == []
    assert "number,title,body,labels" in seen[0]


def test_no_name_takes_the_first_ordered_milestone_with_open_issues_and_its_spec(tmp_path, capsys):
    """Rule 5 (issues-and-labels): `builder milestone` with no name reads specs/milestones.txt: the first milestone in build
    order that still has open issues, and the spec whose `> Milestone:` line names it; no file is a refusal."""
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt, not the old build order file.
    specs = tmp_path / "docs" / "contributor_manual" / "specs" / "h"
    specs.mkdir(parents=True)
    (specs / "m1.md").write_text(SPEC)
    (tmp_path / "harness.toml").write_text('[brief]\nrules = "Rule one."\n')
    gh = _fake_gh(tmp_path)
    rc = cli.main(["milestone", "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out"), "--base", "abc1234", "--gh", gh])
    assert rc == 1 and "no milestones file" in capsys.readouterr().out
    (specs.parent / "milestones.txt").write_text("# the order\nm1\n")
    rc = cli.main(["milestone", "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out"), "--base", "abc1234", "--gh", gh])
    out, _ = capsys.readouterr()
    assert rc == 2 and "milestone m1 (first in milestones.txt)" in out and "Step 1.1: #7 ->" in out


def _repo(tmp_path):
    import subprocess

    repo = tmp_path / "repo"
    (repo / "pkg" / "readers").mkdir(parents=True)
    (repo / "docs").mkdir()
    (repo / "pkg" / "readers" / "runner.py").write_text("def run_enhancement():\n    pass\n\nclass Other:\n    pass\n")
    (repo / "pkg" / "other.py").write_text("nothing here\n")
    (repo / "docs" / "spec.md").write_text(SPEC.replace("## Build order", "## The design\n\nNew modules live under `pkg/readers/` beside `pkg/readers/runner.py`.\n\n## Build order"))
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    return repo


def test_the_where_list_is_the_spec_the_designs_directory_and_the_files_found_by_the_steps_words_with_their_outlines(tmp_path):
    """Defect 3 made concrete: no index, so grep; the worker gets a map, each file with its outline, and reads less."""
    repo = _repo(tmp_path)
    where = milestone.where_map(repo / "docs" / "spec.md", "1.1", str(repo), "", [{"body": "Where: pkg/readers/runner.py"}])
    assert where == ["pkg/readers/ (the directory the spec's design names)",
                     "pkg/readers/runner.py: run_enhancement (1), Other (4)"]
    text = brief_tool.cluster([{"number": 7, "title": "t", "body": "b", "authorAssociation": "OWNER"}], repo=str(repo), branch="b", base="abc", where=where)
    assert "## Where to start (found by the tool; your code tools find the rest)\n- pkg/readers/ (the directory" in text


def test_the_where_list_uses_the_code_map_when_the_repo_is_indexed_and_drops_what_the_tree_lacks(tmp_path):
    repo = _repo(tmp_path)
    (repo / "tests_here").mkdir()
    (repo / "tests_here" / "test_x.py").write_text("def test_x(): pass\n")
    # A shebang cannot hold an interpreter path with a space (the gate disk's), so the server is a sh wrapper around a script.
    script = tmp_path / "server.py"
    server = tmp_path / "server"
    server.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(script))}\n")
    script.write_text("""import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    if m["method"] == "initialize":
        result = {}
    else:
        name, args = m["params"]["name"], m["params"]["arguments"]
        data = {"resolve_repo": {"indexed": True, "repo": "r"},
                "get_file_outline": {"results": [{"file": "pkg/other.py", "symbols": [{"name": "helper", "line": 3}]},
                                                  {"file": "pkg/readers/runner.py", "symbols": [{"name": "run_enhancement", "line": 1}]},
                                                  {"file": "tests_here/test_x.py", "symbols": [{"name": "test_x", "line": 1}]},
                                                  {"file": "docs/spec.md", "symbols": []}]}}[name]
        result = {"content": [{"type": "text", "text": json.dumps(data)}]}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": result}), flush=True)
""")
    server.chmod(0o755)
    issues = [{"body": "Where: pkg/other.py, gone/stale.py\nTests: tests_here/test_x.py, pkg/readers/runner.py"}]
    where = milestone.where_map(repo / "docs" / "spec.md", "1.1", str(repo), str(server), issues)
    assert where[1:] == ["pkg/other.py: helper (3)", "tests_here/test_x.py: test_x (1)", "pkg/readers/runner.py: run_enhancement (1)"], \
        "the outlines come from the code map, in the order named; a named file the tree lacks is dropped"


def test_a_server_that_fails_or_finds_nothing_falls_back_to_grep(tmp_path):
    from fichero_builder import codemap

    repo = _repo(tmp_path)
    bad = tmp_path / "bad"
    bad.write_text("#!/bin/sh\nexit 3\n")
    bad.chmod(0o755)
    assert codemap.outlines(str(bad), str(repo), ["pkg/readers/runner.py"]) is None
    assert codemap.outlines(str(tmp_path / "nowhere"), str(repo), ["pkg/readers/runner.py"]) is None
    assert "pkg/readers/runner.py: run_enhancement (1), Other (4)" in milestone.where_map(
        repo / "docs" / "spec.md", "1.1", str(repo), str(bad), [{"body": "Where: pkg/readers/runner.py"}]), "the outline read by regex instead"


def test_a_step_heading_that_names_an_issue_places_it(tmp_path):
    (tmp_path / "spec.md").write_text(SPEC)
    steps = milestone.build_order(tmp_path / "spec.md")
    p = milestone.plan([{"number": 10, "title": "no step in the title", "body": "none in the body either"}], steps, "m1")
    assert [c["step"] for c in p["clusters"]] == ["1.2"] and not p["questions"]


def test_a_repo_dir_that_is_not_a_checkout_refuses_with_a_row_not_a_traceback(tmp_path, capsys):
    """Real use 2026-11-02: --repo-dir without a harness.toml raised FileNotFoundError."""
    from fichero_builder import journal

    (tmp_path / "spec.md").write_text(SPEC)
    rc = cli.main(["milestone", "m1", "--spec", str(tmp_path / "spec.md"), "--repo-dir", str(tmp_path / "nowhere"), "--out", str(tmp_path / "out"),
                   "--base", "abc1234", "--gh", _fake_gh(tmp_path), "--state", str(tmp_path / "s")])
    assert rc == 1 and "REFUSED" in capsys.readouterr().out
    journal.STATE = tmp_path / "s"
    assert [r for r in journal.read() if r["event"] == "milestone" and r.get("refused") == "rules"]


def test_the_where_list_names_only_what_the_step_its_behaviours_and_its_issues_name_plus_importers(tmp_path):
    """Real use 2026-11-02: image-enhancement Step 1.1's map listed LICENSE, agent-work/ drafts, openapi.json and harness
    modules found by the step's words. Now: the files the step's section, its behaviour lines and the issues' Where/Test lines
    name, plus the Python files importing them; never agent-work/ or LICENSE."""
    repo = _repo(tmp_path)
    (repo / "t").mkdir()
    (repo / "t" / "test_one.py").write_text("from pkg.readers import runner\n\ndef test_one():\n    pass\n")
    (repo / "pkg" / "uses.py").write_text("from pkg.readers.runner import run_enhancement\n")
    (repo / "pkg" / "named_by_issue.py").write_text("def where():\n    pass\n")
    (repo / "agent-work").mkdir()
    (repo / "agent-work" / "draft.py").write_text("from pkg.readers import runner\n")
    (repo / "LICENSE").write_text("MIT\n")
    (repo / "pkg" / "enhancement_noise.py").write_text("ENHANCEMENT = 1\n")  # the step's word, named by nothing
    spec = (repo / "docs" / "spec.md")
    spec.write_text(spec.read_text() + "\n## Behaviours\n\n- `a.b.one` [GAP] — the base. Test: `pkg/readers/runner.py`, LICENSE\n")
    import subprocess
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    issues = [{"number": 7, "body": "Where: pkg/named_by_issue.py and agent-work/draft.py\nOther prose naming pkg/other.py\nTest: t/test_new.py"}]
    where = milestone.where_map(spec, "1.1", str(repo), "", issues)
    files = [w.split(":")[0] for w in where if " (the directory" not in w and " goes;" not in w]
    assert not any("(the spec)" in w for w in where), "the spec is named once, under Context"
    assert set(files) == {"t/test_one.py", "pkg/readers/runner.py", "pkg/named_by_issue.py", "pkg/uses.py"}, files
    assert "pkg/readers/runner.py: run_enhancement (1), Other (4)" in where, "each file with its outline"
    assert "t/ (where t/test_new.py goes; it does not exist yet)" in where, "a test the step writes: its directory"
    assert not any("agent-work" in w or "LICENSE" in w or "enhancement_noise" in w or "pkg/other.py" in w for w in where)


def test_the_queue_takes_the_first_ordered_milestone_no_lane_holds_with_its_step_briefs(tmp_path, monkeypatch):
    """The real feed of `builder queue run`: milestones.txt in build order, skipping held milestones and milestones with no spec."""
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt, not the old build order file.
    from fichero_builder import journal, queue

    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    specs = tmp_path / "docs" / "contributor_manual" / "specs" / "h"
    specs.mkdir(parents=True)
    (specs / "m1.md").write_text(SPEC)
    (tmp_path / "harness.toml").write_text('[jail]\nworkroot = "/wr"\n[brief]\nrules = "Rule one."\n')
    (specs.parent / "milestones.txt").write_text("m0\nno-spec\nm1\n")
    gh = _fake_gh(tmp_path)
    lane, worktree, steps = queue.next_in_order(tmp_path, {"m0"}, gh=gh)
    assert (lane, worktree) == ("m1", "/wr/wt-m1")
    assert [(s["step"], s["issues"], s["waits"]) for s in steps] == [("1.1", [7], []), ("1.2", [8], ["1.1"])]
    assert {s["milestone"] for s in steps} == {"m1"}, "the lane learns its milestone (the milestone review names it)"
    assert all(Path(s["brief"]).is_file() and "Rule one." in Path(s["brief"]).read_text() for s in steps)
    assert queue.next_in_order(tmp_path, {"m0", "m1"}, gh=gh) is None, "the order is done"


def test_list_issues_runs_gh_in_the_repo_so_a_launchd_cwd_still_resolves_the_remote(tmp_path, monkeypatch):
    """#6497: the console's LaunchAgent runs in the state dir, where gh says 'not a git repository'; gh runs in the repo given."""
    seen = {}
    monkeypatch.setattr(milestone.subprocess, "run", lambda argv, **k: seen.update(k) or type("R", (), {"returncode": 0, "stdout": "[]", "stderr": ""})())
    assert milestone.list_issues("m1", gh="gh", cwd=str(tmp_path)) == [] and seen["cwd"] == str(tmp_path)


def test_a_brief_for_a_worker_lane_inlines_an_owner_file_and_drops_its_own_done_line_instead_of_blocking(tmp_path):
    """Alert 544 (2026-11-11): a milestone brief named a crash log on the owner's Desktop and ended with `done <lane>`, so the brief
    preflight blocked the step. At generation (and before a start, for briefs written earlier) an owner-path file reference becomes the
    file's contents (an excerpt capped in size, owner paths inside it rewritten); a directory or unreadable path is rewritten to say so;
    a `done <lane>` line for the lane is cut. What a worker can read is left alone."""
    from fichero_builder import brief_tool
    home = tmp_path / "owner"
    (home / "Desktop" / "crash").mkdir(parents=True), (home / "code").mkdir()
    (home / "Desktop" / "crash" / "crash.txt").write_text("Thread 0 crashed\nat /Users/someone/code/x.swift:3\n" + "y" * 10_000)
    text = (f"Read {home}/Desktop/crash/crash.txt as the owner's user.\nAlso see {home}/code (a folder) and /Users/Shared/fichero-worker/notes.txt.\n"
            "Fix it.\nSubmit with done lane-ie\nThen builder done lane-ie too.\n")
    out, notes = brief_tool.for_worker(text, "lane-ie", owner_paths=re.compile(rf"(?<![\w/])(?:~/[\w./-]+|{re.escape(str(home))}/[\w./-]+|/Users/(?!Shared/)[\w./-]+)"),
                                       allow=(home / "Desktop",))
    assert str(home) not in out and "Thread 0 crashed" in out and "at <an owner path>:3" in out, "the file's text is in the brief, owner paths inside it rewritten"
    assert "crash.txt" in out and "truncated to" in out and len(out) < 6_000, "an excerpt, capped"
    assert "not readable by workers; paste the text into the brief: code>" in out and "/Users/Shared/fichero-worker/notes.txt" in out, "a folder is never inlined; the jail's own paths stay"
    assert "done lane-ie" not in out and "Fix it." in out, "its own done line is cut, the rest stays"
    assert notes == ["inlined crash.txt (excerpt)", "rewrote a path workers cannot read: code", "cut 2 `done lane-ie` line(s)"]
    assert brief_tool.for_worker("plain brief\n", "x")[0] == "plain brief\n" and brief_tool.for_worker("plain brief\n", "x")[1] == []


def test_only_an_allowlisted_owner_file_in_a_hand_written_brief_is_inlined_never_a_key_or_a_token_and_never_from_issue_text(tmp_path):
    """Security (ux review of 864a4b5134, 2026-11-11): for_worker inlined ANY owner-readable file a brief named, and a brief can carry a
    worker's own findings or an issue's text, so a jailed worker could have the owner-side loop copy a key or a token into its brief.
    Only a file under the owner's allowlist is inlined, and only when the caller says the text is the owner's own; anything else is
    rewritten to say the path is not readable by workers."""
    from fichero_builder import brief_tool, milestone
    home = tmp_path / "home"
    for rel, body in (("Desktop/crash/app.crash", "Thread 0 crashed"), (".ssh/id_ed25519", "PRIVATE KEY"), (".config/gh/hosts.yml", "oauth_token: ghp_secret")):
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text(body)
    rx = re.compile(rf"(?<![\w/])(?:~/[\w./-]+|{re.escape(str(home))}/[\w./-]+)")
    text = f"Read {home}/Desktop/crash/app.crash. The failing test printed {home}/.ssh/id_ed25519 and {home}/.config/gh/hosts.yml.\n"
    out, notes = brief_tool.for_worker(text, "l", owner_paths=rx, allow=(home / "Desktop" / "crash",))
    assert "Thread 0 crashed" in out and "PRIVATE KEY" not in out and "ghp_secret" not in out
    assert out.count("<an owner path not readable by workers; paste the text into the brief: ") == 2 and str(home) not in out
    assert notes == ["inlined app.crash", "rewrote a path workers cannot read: id_ed25519", "rewrote a path workers cannot read: hosts.yml"]
    out, _ = brief_tool.for_worker(text, "l", owner_paths=rx, allow=())
    assert "Thread 0 crashed" not in out and out.count("not readable by workers") == 3, "no allowlist: nothing is inlined"
    link = home / "Desktop" / "crash" / "link.crash"
    link.symlink_to(home / ".ssh" / "id_ed25519")
    out, _ = brief_tool.for_worker(f"see {link}\n", "l", owner_paths=rx, allow=(home / "Desktop" / "crash",))
    assert "PRIVATE KEY" not in out, "a link out of the allowlisted folder is not followed"
    written = milestone.write_briefs({"clusters": [{"step": "1.1", "issues": [{"number": 7}]}]}, out=tmp_path / "out", repo_dir=str(tmp_path), base="b", rules="",
                                     fetch=lambda n: {"number": n, "title": "t", "body": "see ~/Desktop/crash/app.crash", "comments": []},
                                     cluster=lambda issues, **k: issues[0]["body"] + "\n", lane="l")
    assert "Thread 0 crashed" not in written[0].read_text() and "not readable by workers" in written[0].read_text(), "issue text never inlines a file"


def test_a_step_of_more_than_five_issues_is_split_into_chained_parts_before_it_is_sent():
    """local.speed.big-steps-are-split-before-they-are-sent."""
    big = {"step": "2.1", "title": "t", "issues": [{"number": n} for n in range(1, 12)], "waits": ["1.1"]}
    after = {"step": "2.2", "title": "u", "issues": [{"number": 99}], "waits": ["2.1"]}
    out = milestone.split_big([big, after])
    assert [(c["step"], [i["number"] for i in c["issues"]], c["waits"]) for c in out] == [
        ("2.1.p1", [1, 2, 3, 4], ["1.1"]), ("2.1.p2", [5, 6, 7, 8], ["2.1.p1"]), ("2.1.p3", [9, 10, 11], ["2.1.p2"]), ("2.2", [99], ["2.1.p3"])]
    assert {c["of"] for c in out[:3]} == {"2.1"} and milestone.split_big([after]) == [after]


def test_a_step_whose_issue_text_is_big_is_split_before_it_is_sent_even_with_few_issues():
    """local.speed.big-steps-are-split-before-they-are-sent: four issues of 12,000 bytes each are two parts; four short ones stay one."""
    big = {"step": "3.1", "title": "t", "issues": [{"number": n, "body": "x" * 12000} for n in range(1, 5)], "waits": []}
    small = {"step": "3.2", "title": "u", "issues": [{"number": n, "body": "x"} for n in range(5, 9)], "waits": ["3.1"]}
    out = milestone.split_big([big, small])
    assert [(c["step"], [i["number"] for i in c["issues"]], c["waits"]) for c in out] == [
        ("3.1.p1", [1, 2], []), ("3.1.p2", [3, 4], ["3.1.p1"]), ("3.2", [5, 6, 7, 8], ["3.1.p2"])]
    one = {"step": "4.1", "title": "t", "issues": [{"number": 1, "body": "x" * 50000}], "waits": []}
    assert milestone.split_big([one]) == [one], "one issue cannot be split"


def test_the_code_preamble_does_not_repeat_what_the_standing_prompt_already_says():
    """local.speed.briefs-carry-only-what-the-prompt-does-not: the brief's preamble stays under 850 bytes (it grew with the pinned-approval sentence), not the prompt's test-first and readers rules again."""
    from fichero_builder import brief_tool
    text = "\n".join(brief_tool._CODE_PREAMBLE("#1"))
    common = (Path(__file__).resolve().parents[1] / "agents" / "common" / "common.md").read_text()
    assert len(text) <= 850 and "grep every" not in text and "One commit per issue" not in text
    assert "Test first, then the change" in common and "list every reader" in common, "the prompt still carries them"
    assert "Fixes #N" in text and "Already built: #N" in text and "DONE <short sha" in text


def _thirty(tmp_path, body):
    (tmp_path / "spec.md").write_text(SPEC)
    (tmp_path / "harness.toml").write_text('[brief]\nrules = "Rule one."\n')
    issues = [{"number": n, "title": f"issue {n}", "body": "Step: 1.1\n"} for n in range(1, 31)]
    (tmp_path / "bin").mkdir()
    (tmp_path / "issues.json").write_text(json.dumps(issues))
    gh = tmp_path / "bin" / "gh"
    gh.write_text(f'''#!/bin/sh
case "$*" in
  "issue list"*) cat {tmp_path}/issues.json ;;
  "repo view"*) echo o/r ;;
  *comments*) echo "[]" ;;
  *issues/*) n=$(echo "$*" | sed 's/.*issues\\/\\([0-9]*\\).*/\\1/'); python3 -c "import json,sys; print(json.dumps([{{'number': int(sys.argv[1]), 'title': 't', 'body': sys.argv[2], 'user': {{'login': 'u'}}, 'author_association': 'OWNER'}}]))" "$n" "$(python3 -c "print('\\n'.join('line %d' % i for i in range({body})))")" ;;
  *) exit 1 ;;
esac
''')
    gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
    return str(gh)


def test_a_cluster_over_the_line_cap_is_split_into_smaller_briefs_not_refused(tmp_path, capsys):
    gh = _thirty(tmp_path, 30)  # 5 issues x 30 lines per part is over 120 lines; 2 or 3 issues fit
    rc = cli.main(["milestone", "m1", "--spec", "spec.md", "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out"), "--base", "abc1234", "--gh", gh])
    out = capsys.readouterr().out
    assert rc == 0 and "REFUSED" not in out
    briefs = sorted(os.listdir(tmp_path / "out"))
    assert len(briefs) > 6
    assert all(len((tmp_path / "out" / b).read_text().splitlines()) <= 120 for b in briefs)
    assert sum(out.count(f"#{n}") for n in range(1, 31)) >= 30


def test_one_issue_too_big_for_a_brief_prints_one_refused_line_and_exits_non_zero(tmp_path, capsys):
    gh = _thirty(tmp_path, 200)
    rc = cli.main(["milestone", "m1", "--spec", "spec.md", "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out"), "--base", "abc1234", "--gh", gh])
    out = capsys.readouterr().out
    assert rc == 1 and out.count("REFUSED:") == 1 and "the cap is" in out


def test_a_missing_spec_is_refused_in_a_line(tmp_path, capsys):
    (tmp_path / "harness.toml").write_text("")
    rc = cli.main(["milestone", "m1", "--spec", "nope.md", "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out")])
    assert rc == 1 and "REFUSED:" in capsys.readouterr().out


def test_a_milestone_brief_names_its_context_as_paths_and_stays_under_the_cap_with_a_long_spec(tmp_path, capsys):
    """local.builder.milestone-brief-names-context-by-path: a long spec is read by the worker, never pasted; the brief lists the spec,
    the milestone's place in the one plan, the architecture rules, the landed commits and the sibling steps."""
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt, not the old build order file.
    gh = _thirty(tmp_path, 3)
    (tmp_path / "spec.md").write_text(SPEC + "\n## Design\n" + "\n".join(f"design line {i}" for i in range(400)) + "\n")
    for d in ("docs/contributor_manual/specs", "docs/contributor_manual/architecture"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "docs/contributor_manual/specs/milestones.txt").write_text("m0\nm1\n")
    import subprocess
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "feat: earlier piece (#4)"]):
        subprocess.run(["git", "-C", str(tmp_path), *c], check=True, capture_output=True)
    issues = [{"number": 1, "title": "a", "body": "Step: 1.1\n"}, {"number": 2, "title": "b", "body": "Step: 1.2\n"}]
    (tmp_path / "issues.json").write_text(json.dumps(issues))
    rc = cli.main(["milestone", "m1", "--spec", "spec.md", "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out"), "--base", "abc1234", "--gh", gh])
    assert rc == 2 and "REFUSED" not in capsys.readouterr().out
    text = (tmp_path / "out" / "brief-step-1.1.txt").read_text()
    assert len(text.splitlines()) <= 120 and "design line 399" not in text
    for want in ("spec.md: the milestone spec", "docs/contributor_manual/specs/milestones.txt: your milestone m1 is 2 of 2 in build order",
                 "issue order in the GitHub Project", "docs/contributor_manual/architecture/",
                 "sibling step 1.2 ", "Context to read yourself"):
        assert want in text, want


def test_the_context_lists_at_most_ten_landed_commits_and_the_queued_siblings(tmp_path):
    import subprocess
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True, capture_output=True)
    for n in range(14):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", f"fix: piece {n} (#5)"],
                       check=True, capture_output=True)
    (tmp_path / "s.md").write_text("x")
    out = milestone.context_lines(tmp_path / "s.md", "2.1", str(tmp_path), {"clusters": []}, [5], queued=[("2.2", "train"), ("2.1", "queued")])
    assert len([x for x in out if x.startswith("landed already")]) == 10
    assert any(x.startswith("sibling step 2.2 (train in the queue)") for x in out) and not any("sibling step 2.1" in x for x in out)


def test_enqueue_with_state_reads_the_queued_siblings_from_that_states_queue(tmp_path, monkeypatch):
    """The siblings in a brief come from the queue.json of --state, not of the default state."""
    from fichero_builder import journal, queue

    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    queue.add("m1", "/wr/wt-m1", "9.9", str(tmp_path / "b.txt"), [99])
    monkeypatch.setattr(journal, "STATE", tmp_path / "default")
    (tmp_path / "spec.md").write_text(SPEC)
    (tmp_path / "harness.toml").write_text('[brief]\nrules = "Rule one."\n[jail]\nworkroot = "/wr"\n')
    cli.main(["milestone", "m1", "--spec", str(tmp_path / "spec.md"), "--repo-dir", str(tmp_path), "--out", str(tmp_path / "out"),
              "--base", "abc1234", "--gh", _fake_gh(tmp_path), "--enqueue", "--state", str(tmp_path / "s")])
    assert "sibling step 9.9 (queued in the queue)" in (tmp_path / "out" / "brief-step-1.1.txt").read_text()


def _queue_world(tmp_path, monkeypatch):
    from fichero_builder import journal, queue

    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "_SKIPPED", set())
    specs = tmp_path / "docs" / "contributor_manual" / "specs" / "h"
    specs.mkdir(parents=True)
    (specs / "m1.md").write_text(SPEC)
    (tmp_path / "harness.toml").write_text('[jail]\nworkroot = "/wr"\n[brief]\nrules = "Rule one."\n')
    (specs.parent / "milestones.txt").write_text("m1\n")
    return queue


def test_a_brief_carries_the_issue_body_and_its_trusted_comments_and_is_refreshed_on_the_next_write(tmp_path, monkeypatch):
    """local.flow.brief-carries-the-issue (#7314): the issue's text and a trusted comment are in the brief; an edited issue is in the next write."""
    queue = _queue_world(tmp_path, monkeypatch)
    gh = _fake_gh(tmp_path)
    text = lambda: Path(queue.next_in_order(tmp_path, set(), gh=gh)[2][0]["brief"]).read_text()  # noqa: E731
    assert "do the base" in text()
    sh = Path(gh).read_text().replace('echo "[]" ;;', 'echo \'[{"user": {"login": "u"}, "author_association": "OWNER", "body": "a ruling comment"}]\' ;;').replace("do the base", "the base, edited")
    Path(gh).write_text(sh)
    again = text()
    assert "the base, edited" in again and "a ruling comment" in again and "do the base" not in again


def test_an_issue_that_cannot_be_read_refuses_its_brief_with_a_row_and_an_alert(tmp_path, monkeypatch):
    from fichero_builder import journal

    queue = _queue_world(tmp_path, monkeypatch)
    gh = _fake_gh(tmp_path)
    Path(gh).write_text(Path(gh).read_text().replace("*issues/7*)", "*issues/7*) echo 'HTTP 502' >&2; exit 1 ;;\n  *issues/70*)"))
    assert queue.next_in_order(tmp_path, set(), gh=gh) is None
    assert [r for r in journal.read() if r.get("event") == "queue" and r.get("state") == "brief-refused" and "502" in r["detail"]]
    assert [r for r in journal.read() if r.get("event") == "alert" and r.get("step") == "plan"]


def test_the_jail_passes_a_worker_no_github_token(tmp_path, monkeypatch):
    from fichero_builder.jail import Jail

    monkeypatch.setenv("GH_TOKEN", "t0ken")
    monkeypatch.setenv("GITHUB_TOKEN", "t0ken")
    argv = Jail(user="u", workroot=str(tmp_path), sudo="sudo").argv(["true"], env={"PATH": "/usr/bin"})
    assert not any("TOKEN" in a or "t0ken" in a for a in argv), argv


def test_the_context_names_the_step_its_title_its_behaviour_ids_and_its_blockers(tmp_path):
    """plan.read.brief-stamps-the-link (#8622): the brief's context line for the step carries its title, the behaviour ids it owes
    and the steps it depends on, read from the spec's Build order."""
    (tmp_path / "s.md").write_text("# S\n> **Status: APPROVED**\n> Milestone: m one\n\n## Build order\n\n### Stage 2 — two\n\n"
                                   "#### Step 2.1 — The first\n- Behaviours: `a.b.c`, `a.b.d`\n\n"
                                   "#### Step 2.2 — The second\n- Behaviours: `a.b.e`\n- Depends on: 2.1\n")
    out = milestone.context_lines(tmp_path / "s.md", "2.2", str(tmp_path), {"clusters": []}, [])
    assert "Step 2.2 — The second: it owes a.b.e; after step 2.1" in out, out
