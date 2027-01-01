"""dev-workflows.tool.work: `builder work` chains run -> patches -> fetch -> check -> review -> land in ONE process, journals
every step, stops with `QUESTION: <why>` (exit 2) and never pushes. The steps are faked; the order, stops and rows are real."""
from __future__ import annotations

from pathlib import Path

import shlex
import json
import subprocess
import types

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import journal, work

REAL_AS_WORKER = work.as_worker
REAL_DO_LAND = work.do_land
RULES = '[land]\nbranch = "integration"\n[check]\nengine_repo = "/engine"\n[models]\nproviders = ["claude-code"]\n' \
        'builder = { provider = "claude-code", model = "sonnet" }\nreviewer = { provider = "claude-code", model = "opus" }\n'
HEAD = "c" * 40
PUSH = f"READY TO LAND: git {'pu' + 'sh'} origin {HEAD}:refs/heads/integration"  # the land script's own line


@pytest.fixture
def chain(tmp_path, monkeypatch):
    (tmp_path / "harness.toml").write_text(RULES)
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    calls = []
    fakes = {
        "do_run": lambda a, model: (calls.append(("run", model)), "done")[1],
        "do_rebase": lambda a, branch: (calls.append(("rebase", branch)), "")[1],
        "do_export": lambda a, branch: (calls.append(("export", branch)), 2)[1],
        "do_fetch": lambda a, repo, branch: (calls.append(("fetch", repo)), HEAD)[1],
        "do_check": lambda a, repo, since, head, ladder: (calls.append(("check", since, head)), {"ok": True, "failed": ""})[1],
        "do_review": lambda a, repo, head, ladder, verdicts, model: (calls.append(("review", model, ladder.endswith(".json"))), (True, "READY"))[1],
        "do_land": lambda a, repo, head, verdicts, log: (calls.append(("land", head)), (True, PUSH))[1],
        "_base_moved": lambda a, branch, head: False,
    }
    for k, v in fakes.items():
        monkeypatch.setattr(work, k, v)

    def go(*extra):
        return cli.main(["work", "--brief", "b.txt", "--worktree", str(tmp_path / "wt"), "--name", "n1", "--issues", "7", "8",
                         "--pinned", str(tmp_path), "--state", str(tmp_path / "s"), *extra])
    go.calls, go.tmp = calls, tmp_path
    return go


def rows():
    return [r for r in journal.read() if r["event"] == "work"]


def test_the_chain_runs_in_order_with_the_roles_models_prints_the_push_and_never_pushes(chain, capsys):
    assert chain() == 0
    assert [c[0] for c in chain.calls] == ["run", "rebase", "export", "fetch", "check", "review", "land"]
    assert chain.calls[0][1] == "sonnet" and chain.calls[5][1] == "opus", "[models].builder and [models].reviewer"
    assert chain.calls[4][1] == "integration" and chain.calls[4][2] == HEAD
    assert PUSH in capsys.readouterr().out
    assert [(r["step"], r["ok"]) for r in rows()] == [(s, True) for s in ("run", "rebase", "patches", "fetch", "check", "review", "land")]
    assert all(r["name"] == "n1" and r["issues"] == [7, 8] and "detail" in r for r in rows())


@pytest.mark.parametrize("end", ["parked", "gone"])
def test_a_worker_that_did_not_finish_is_a_question(chain, monkeypatch, capsys, end):
    monkeypatch.setattr(work, "do_run", lambda a, model: end)
    assert chain() == 2
    out = capsys.readouterr().out
    assert out.startswith("QUESTION: ") and end in out
    assert chain.calls == [] and [(r["step"], r["ok"]) for r in rows()] == [("run", False)]


def test_a_red_check_stops_before_review(chain, monkeypatch, capsys):
    monkeypatch.setattr(work, "do_check", lambda a, repo, since, head, ladder: {"ok": False, "failed": "pytest"})
    assert chain() == 2
    out = capsys.readouterr().out
    assert out.startswith("QUESTION: ") and "pytest" in out
    assert [c[0] for c in chain.calls] == ["run", "rebase", "export", "fetch"]
    assert rows()[-1]["step"] == "check" and rows()[-1]["ok"] is False


def test_a_not_ready_review_stops_before_land(chain, monkeypatch, capsys):
    monkeypatch.setattr(work, "do_review", lambda *a: (False, "NOT READY: a test is missing"))
    assert chain() == 2
    assert "NOT READY: a test is missing" in capsys.readouterr().out
    assert "land" not in [c[0] for c in chain.calls]
    assert rows()[-1]["step"] == "review" and rows()[-1]["ok"] is False


def test_a_refused_land_is_a_question_and_prints_no_push_line(chain, monkeypatch, capsys):
    monkeypatch.setattr(work, "do_land", lambda *a: (False, "REFUSED: boundary"))
    assert chain() == 2
    out = capsys.readouterr().out
    assert "QUESTION: " in out and "REFUSED: boundary" in out and "READY TO LAND" not in out
    assert rows()[-1]["step"] == "land" and rows()[-1]["ok"] is False


def test_a_ready_range_whose_base_moved_before_the_land_gate_is_rebased_and_checked_again(chain, monkeypatch, capsys):
    """Manager 2026-11-02: when the landing branch moves, a ready range is rebased and re-checked by the chain, never
    refused for a person to rebase by hand; a base that never stops moving is still refused after three tries."""
    lands = iter([(False, "REFUSED: integration is not an ancestor"), (True, PUSH)])
    monkeypatch.setattr(work, "do_land", lambda *a: (chain.calls.append(("land",)), next(lands))[1])
    monkeypatch.setattr(work, "_base_moved", lambda a, branch, head: True)
    assert chain() == 0 and PUSH in capsys.readouterr().out
    assert [c[0] for c in chain.calls] == ["run"] + ["rebase", "export", "fetch", "check", "review", "land"] * 2
    assert any("moved under" in r["detail"] for r in rows() if r["step"] == "rebase")
    monkeypatch.setattr(work, "do_land", lambda *a: (False, "REFUSED: still moving"))
    chain.calls.clear()
    assert chain() == 2 and [c[0] for c in chain.calls].count("check") == 1 + work.MOVES


def test_no_patches_is_a_question(chain, monkeypatch):
    monkeypatch.setattr(work, "do_export", lambda a, branch: 0)
    assert chain() == 2 and rows()[-1]["step"] == "patches"


def test_a_role_with_no_model_is_a_question_before_anything_starts(chain, capsys):
    (chain.tmp / "harness.toml").write_text(RULES.replace('reviewer = { provider = "claude-code", model = "opus" }', ""))
    assert chain() == 2
    assert chain.calls == [] and "reviewer" in capsys.readouterr().out


def _g(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return r.stdout.strip()


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    (tmp_path / "pin").mkdir()
    (tmp_path / "pin" / "harness.toml").write_text(f'[jail]\nuser = "wuser"\nworkroot = "{tmp_path}/wr"\n[check]\npython = "/py/python"\n')
    (tmp_path / "wr" / "state").mkdir(parents=True)
    ran = []

    def local(a, script):  # the sudo boundary, faked: the same shell command, run here
        ran.append(script)
        return subprocess.run(["sh", "-c", script], capture_output=True, text=True)
    monkeypatch.setattr(work, "as_worker", local)
    e, w = tmp_path / "engine", tmp_path / "wt"
    e.mkdir()
    env = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    _g(e, "init", "-q", "-b", "integration")
    (e / "f").write_text("0")
    _g(e, "add", "f"), _g(e, "commit", "-qm", "base")
    subprocess.run(["git", "clone", "-q", str(e), str(w)], check=True)
    return types.SimpleNamespace(engine=e, wt=w, ran=ran, tmp=tmp_path, a=types.SimpleNamespace(
        worktree=str(w), name="n1", pinned=str(tmp_path / "pin"), brief="b", root="r", kind="claude", session="h", tick=1.0))


def _commit(w, name):
    (w / name).write_text(name)
    _g(w, "add", name), _g(w, "commit", "-qm", name)


def test_fetch_never_passes_the_workers_branch_name_to_git(scratch, tmp_path):
    w = scratch.wt
    _commit(w, "one"), _commit(w, "two")
    hook = tmp_path / "hook.sh"
    hook.write_text(f"#!/bin/sh\ntouch {tmp_path}/PWNED\n")
    hook.chmod(0o755)
    evil = f"refs/heads/--upload-pack={hook}"
    _g(w, "update-ref", evil, "HEAD")
    _g(w, "symbolic-ref", "HEAD", evil)
    head = work.do_fetch(scratch.a, str(scratch.engine), "integration")
    assert head == _g(w, "rev-parse", "HEAD") and head
    assert _g(scratch.engine, "rev-parse", "refs/heads/work-n1") == head
    assert not (tmp_path / "PWNED").exists()


def test_a_rerun_after_the_worker_rewrote_its_branch_replaces_the_owners_ref(scratch):
    w = scratch.wt
    _commit(w, "one")
    first = work.do_fetch(scratch.a, str(scratch.engine), "integration")
    _g(w, "reset", "-q", "--hard", "HEAD~1")
    _commit(w, "other")  # a history the owner's work-n1 ref does not contain
    second = work.do_fetch(scratch.a, str(scratch.engine), "integration")
    assert first and second and second != first
    assert _g(scratch.engine, "rev-parse", "refs/heads/work-n1") == second


def test_fetch_brings_in_a_base_the_engine_mirror_has_not_seen_yet(scratch):
    up = scratch.tmp / "up"
    subprocess.run(["git", "clone", "-q", str(scratch.engine), str(up)], check=True)
    _commit(up, "newer")  # origin moved on; the worktree rebased onto it, the engine mirror did not fetch yet
    _g(scratch.engine, "remote", "add", "origin", str(up))
    _g(scratch.wt, "remote", "set-url", "origin", str(up)), _g(scratch.wt, "fetch", "-q", "origin")
    _g(scratch.wt, "reset", "-q", "--hard", "origin/integration")
    _commit(scratch.wt, "mine")
    head = work.do_fetch(scratch.a, str(scratch.engine), "integration")
    assert head and head == _g(scratch.wt, "rev-parse", "HEAD")


def test_export_counts_the_real_commits_over_the_base(scratch):
    _commit(scratch.wt, "one"), _commit(scratch.wt, "two")
    assert work.do_export(scratch.a, "integration") == 2
    assert len(list((scratch.tmp / "wr" / "state" / "patches-n1").glob("*.patch"))) == 2
    assert work.do_export(types.SimpleNamespace(**{**vars(scratch.a), "worktree": str(scratch.engine), "name": "n2"}), "integration") == 0


def test_the_worker_side_goes_through_sudo_as_the_jail_user_from_the_workroot(scratch, monkeypatch):
    seen = []
    monkeypatch.setattr(work.subprocess, "run", lambda argv, **kw: (seen.append(argv), subprocess.CompletedProcess(argv, 0, "", ""))[1])
    REAL_AS_WORKER(scratch.a, "echo hi")
    assert seen[0][:7] == ["sudo", "-n", "-H", "-u", "wuser", "sh", "-c"]
    assert seen[0][7] == f"cd {scratch.tmp}/wr && echo hi"


def _journal_rows(scratch, *rows):
    p = scratch.tmp / "wr" / "state" / "journal.jsonl"
    with p.open("a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def test_run_starts_the_worker_as_the_jail_user_and_reads_its_end_from_the_shared_journal(scratch, monkeypatch):
    monkeypatch.setattr(work.jail.Jail, "require", lambda self: None)
    _journal_rows(scratch, {"event": "cost", "task": "n1", "end": "parked"})  # an older run of the same name: not this one

    def fake(a, script):
        scratch.ran.append(script)
        _journal_rows(scratch, {"event": "worker", "task": "n1", "worktree": a.worktree},
                      {"event": "cost", "task": "n1", "end": "handoff"}, {"event": "cost", "task": "n1", "end": "done"})
        return subprocess.CompletedProcess(script, 0, "n1: done\n", "")
    monkeypatch.setattr(work, "as_worker", fake)
    assert work.do_run(scratch.a, "sonnet") == "done"
    cmd = scratch.ran[0]
    assert "/py/python -m fichero_builder run" in cmd and "--name n1" in cmd and "--model sonnet" in cmd
    assert f"--state {scratch.tmp}/wr/state" in cmd and "PYTHONPATH=" in cmd


def test_run_with_no_worker_row_raises_with_the_workers_words(scratch, monkeypatch):
    monkeypatch.setattr(work.jail.Jail, "require", lambda self: None)
    monkeypatch.setattr(work, "as_worker", lambda a, s: subprocess.CompletedProcess(s, 1, "", "sudo: a password is required"))
    with pytest.raises(RuntimeError, match="password is required"):
        work.do_run(scratch.a, "sonnet")


@pytest.mark.parametrize("which", ["do_run", "do_check"])
@pytest.mark.parametrize("exc", [RuntimeError("harness_start failed"), work.jail.JailMissing("no [jail] in the rules file")])
def test_a_raised_step_is_a_question_row_and_exit_2_never_a_traceback(chain, monkeypatch, capsys, which, exc):
    def boom(*a, **k):
        raise exc
    monkeypatch.setattr(work, which, boom)
    assert chain() == 2
    out = capsys.readouterr().out
    assert out.startswith("QUESTION: ") and str(exc) in out
    assert rows()[-1]["step"] == which[3:] and rows()[-1]["ok"] is False and str(exc) in rows()[-1]["detail"]


def test_work_check_refuses_an_empty_range_like_builder_check(scratch, monkeypatch):
    monkeypatch.setattr(work.check_tool, "run_ladder", lambda *a, **k: pytest.fail("the ladder ran on an empty range"))
    head = _g(scratch.engine, "rev-parse", "HEAD")
    _g(scratch.engine, "branch", "work-n1", head)
    with pytest.raises(RuntimeError, match="empty"):
        work.do_check(scratch.a, str(scratch.engine), "integration", head, str(scratch.tmp / "ladder.json"))


def test_work_check_passes_a_resolved_sha_as_since_and_the_items_ids_as_protected(scratch, monkeypatch):
    seen = []
    monkeypatch.setattr(work.check_tool, "run_ladder", lambda *a, **k: (seen.append(a), kw.append(k), {"ok": True})[2])
    kw = []
    base = _g(scratch.engine, "rev-parse", "HEAD")
    _g(scratch.engine, "checkout", "-qb", "side")
    (scratch.engine / "g").write_text("1")
    _g(scratch.engine, "add", "g"), _g(scratch.engine, "commit", "-qm", "two")
    head = _g(scratch.engine, "rev-parse", "HEAD")
    a = types.SimpleNamespace(**vars(scratch.a), ids=["dev-workflows.tool.work"])
    work.do_check(a, str(scratch.engine), "integration", head, str(scratch.tmp / "ladder.json"))
    root, since, h, pinned, protected = seen[0]
    assert since == base and h == head and list(protected) == ["dev-workflows.tool.work"]
    assert kw[0].get("maintainer") is not True, "builder work can never set the maintainer flag"


@pytest.fixture
def real_chain(scratch, monkeypatch):
    """The real `work` main over a pinned rules file; only the sudo boundary is faked (what the worker leaves in the shared journal)."""
    monkeypatch.setattr(work.jail.Jail, "require", lambda self: None)
    pin = scratch.tmp / "pin"
    (pin / "harness.toml").write_text(RULES.replace('"/engine"', f'"{scratch.engine}"').replace("[check]\n", '[check]\npython = "/py/python"\n')
                                      + f'[jail]\nuser = "wuser"\nworkroot = "{scratch.tmp}/wr"\n')

    def go(worker_lines, toml=None):
        if toml:
            (pin / "harness.toml").write_text((pin / "harness.toml").read_text() + toml)

        def fake(a, script):
            if " rebase " in script:
                return subprocess.CompletedProcess(script, 0, "", "")  # the rebase step, faked green
            if "fichero_builder run" not in script:
                return subprocess.CompletedProcess(script, 1, "", "")
            with (scratch.tmp / "wr" / "state" / "journal.jsonl").open("a") as f:
                f.write(json.dumps({"event": "worker", "task": "n1", "worktree": str(scratch.wt)}) + "\n")
                f.write("".join(x + "\n" for x in worker_lines))
            return subprocess.CompletedProcess(script, 0, "", "")
        monkeypatch.setattr(work, "as_worker", fake)
        return cli.main(["work", "--brief", "b.txt", "--worktree", str(scratch.wt), "--name", "n1", "--issues", "7",
                         "--pinned", str(pin), "--state", str(scratch.tmp / "s")])
    return go


@pytest.mark.parametrize("line", ["{not json", "1", '["a"]', '{"task": "n1"}'])
def test_a_worker_written_journal_row_that_is_not_a_row_never_tracebacks(real_chain, capsys, line):
    done = json.dumps({"event": "cost", "task": "n1", "end": "done"})
    assert real_chain([line, done]) == 2  # skipped; the chain goes on and stops at patches (the fake worker made none)
    assert capsys.readouterr().out.startswith("QUESTION: ")
    assert rows()[-1]["step"] == "patches" and rows()[0]["step"] == "run" and rows()[0]["ok"] is True


def test_a_cost_row_with_no_end_is_not_an_end(real_chain, capsys):
    assert real_chain([json.dumps({"event": "cost", "task": "n1"})]) == 2
    assert capsys.readouterr().out.startswith("QUESTION: ") and "no end row" in rows()[-1]["detail"]
    assert rows()[-1]["step"] == "run" and rows()[-1]["ok"] is False


def test_a_misspelt_jail_key_is_a_question_row_not_a_traceback(real_chain, capsys):
    assert real_chain([], toml='usr = "x"\n') == 2
    assert capsys.readouterr().out.startswith("QUESTION: ")
    assert rows()[-1]["ok"] is False


def test_work_without_pinned_makes_the_pinned_worktree_for_the_briefs_base_and_reads_the_rules_from_it(scratch, monkeypatch):
    """Item 4: no --pinned: [land].pinned_dir/pinned-<base7> is made from the engine repo (base from the brief's first line)
    and the rules are read from THAT copy; a second run finds it and makes nothing."""
    e, root = scratch.engine, scratch.tmp / "root"
    (e / "harness.toml").write_text(RULES.replace('"/engine"', f'"{e}"') + f'[jail]\nuser = "wuser"\nworkroot = "{scratch.tmp}/wr"\n')
    _g(e, "add", "harness.toml"), _g(e, "commit", "-qm", "rules")
    base = _g(e, "rev-parse", "HEAD")
    root.mkdir()
    (root / "harness.toml").write_text(f'[land]\nbranch = "integration"\npinned_dir = "{scratch.tmp}/pins"\n[check]\nengine_repo = "{e}"\n')
    (scratch.tmp / "b.txt").write_text(f"You are a worker in the dev harness. Branch step-1.1 in this worktree (base {base}). No push.\nmore\n")
    seen = []
    for k in ("do_run", "do_export", "do_fetch", "do_check", "do_review", "do_land"):
        monkeypatch.setattr(work, k, lambda a, *r, _k=k: (seen.append((_k, a.pinned)), {"do_run": "done", "do_export": 1, "do_fetch": HEAD,
                            "do_check": {"ok": True, "failed": ""}, "do_review": (True, "READY"), "do_land": (True, PUSH)}[_k])[1])
    argv = ["work", "--brief", str(scratch.tmp / "b.txt"), "--worktree", str(scratch.wt), "--name", "n1", "--issues", "7",
            "--root", str(root), "--state", str(scratch.tmp / "s")]
    assert cli.main(argv) == 0
    dest = scratch.tmp / "pins" / f"pinned-{base[:7]}"
    assert (dest / "harness.toml").is_file()
    assert {p for _, p in seen} == {str(dest)}
    assert "pinned-" + base[:7] in _g(e, "branch", "--list", "pinned-*")
    rows = [json.loads(x) for x in (scratch.tmp / "s" / "journal.jsonl").read_text().splitlines()]
    assert [r["detail"] for r in rows if r.get("step") == "pinned"] == [str(dest)]
    mtime = dest.stat().st_mtime
    assert cli.main(argv) == 0  # found, not remade
    assert dest.stat().st_mtime == mtime


def test_work_without_pinned_and_no_base_in_the_brief_is_a_question(scratch, capsys):
    root = scratch.tmp / "root"
    root.mkdir()
    (root / "harness.toml").write_text(f'[land]\nbranch = "integration"\npinned_dir = "{scratch.tmp}/pins"\n[check]\nengine_repo = "{scratch.engine}"\n')
    (scratch.tmp / "b.txt").write_text("a brief with no base line\n")
    assert cli.main(["work", "--brief", str(scratch.tmp / "b.txt"), "--worktree", str(scratch.wt), "--name", "n1", "--issues", "7",
                     "--root", str(root), "--state", str(scratch.tmp / "s")]) == 2
    assert "base" in capsys.readouterr().out


def test_rebase_puts_the_worktree_on_top_of_the_branch_another_lane_moved(scratch):
    """Item 9: two lanes landing in turn. The other lane landed first (origin moved); the worktree is rebased as the worker
    before its patches are taken, so the check judges the range that will land."""
    _commit(scratch.wt, "mine")
    _commit(scratch.engine, "theirs")
    assert work.do_rebase(scratch.a, "integration") == ""
    assert _g(scratch.wt, "rev-parse", "HEAD^") == _g(scratch.engine, "rev-parse", "HEAD")
    assert _g(scratch.wt, "log", "--format=%s", "-1") == "mine"
    assert any("rebase -q --autostash origin/integration" in r for r in scratch.ran), "run as the worker (through as_worker), not as the owner"


def test_a_rebase_conflict_is_aborted_and_said_never_resolved(scratch):
    (scratch.wt / "f").write_text("mine"), _g(scratch.wt, "commit", "-qam", "mine")
    (scratch.engine / "f").write_text("theirs"), _g(scratch.engine, "commit", "-qam", "theirs")
    why = work.do_rebase(scratch.a, "integration")
    assert "conflict" in why.lower() or "could not" in why.lower()
    assert not (scratch.wt / ".git" / "rebase-merge").exists(), "aborted"
    assert _g(scratch.wt, "log", "--format=%s", "-1") == "mine"


def test_a_permission_failure_in_the_rebase_is_said_as_it_is_not_as_a_conflict(scratch, monkeypatch):
    """#7761 (2026-12-14): `insufficient permission for adding an object to repository database` was reported as a conflict left to a person."""
    real = work.as_worker
    denied = "error: insufficient permission for adding an object to repository database /x/clone/.git/objects"

    def deny(a, cmd, *args, **kw):
        if " rebase " in cmd and "--abort" not in cmd:
            return subprocess.CompletedProcess(cmd, 128, "", denied)
        return real(a, cmd, *args, **kw)

    monkeypatch.setattr(work, "as_worker", deny)
    _commit(scratch.wt, "mine")
    _commit(scratch.engine, "theirs")
    why = work.do_rebase(scratch.a, "integration")
    assert "insufficient permission" in why and "not a conflict" in why and "left to a person" not in why


def test_a_github_blip_in_the_rebase_is_retried_once_not_called_a_conflict(scratch, monkeypatch):
    """Alerts 431-438 (2026-11-08): `unable to access github.com` mid-rebase was reported as a conflict left to a person."""
    monkeypatch.setattr(work, "NETWORK_RETRY_S", 0)
    real, calls = work.as_worker, []

    def flaky(a, cmd, *args, **kw):
        if " rebase " in cmd:
            calls.append(cmd)
            if len(calls) == 1:
                return subprocess.CompletedProcess(cmd, 128, "", "fatal: unable to access 'https://github.com/x.git/': Failed to connect")
        return real(a, cmd, *args, **kw)

    monkeypatch.setattr(work, "as_worker", flaky)
    _commit(scratch.wt, "mine")
    _commit(scratch.engine, "theirs")
    assert work.do_rebase(scratch.a, "integration") == ""
    assert len(calls) == 2 and calls[0] == calls[1], "the same fetch and rebase ran once more"


REF_LOCK = ("error: cannot lock ref 'refs/remotes/origin/integration': is at 9ec20974b532c93201fe4c89a111bb191677d7f4 "
            "but expected a40008b70825b0faf7f0b11a5ae4e47e6b512313")


@pytest.mark.parametrize("races,ok", [(2, True), (4, False)])
def test_a_ref_lock_race_in_the_fetch_is_retried_not_called_a_conflict(scratch, monkeypatch, races, ok):
    """2026-11-25, alerts 1883, 1892-1894: two fetches into the shared object repo at once; the loser's rebase was called a conflict."""
    monkeypatch.setattr(work, "REF_LOCK_RETRY_S", 0)
    real, calls = work.as_worker, []

    def racing(a, cmd, *args, **kw):
        if " fetch -q origin && " in cmd:
            calls.append(cmd)
            if len(calls) <= races:
                return subprocess.CompletedProcess(cmd, 1, "", REF_LOCK)
        return real(a, cmd, *args, **kw)

    monkeypatch.setattr(work, "as_worker", racing)
    _commit(scratch.wt, "mine")
    _commit(scratch.engine, "theirs")
    why = work.do_rebase(scratch.a, "integration")
    assert (why == "") is ok and len(calls) == min(races + 1, 1 + work.REF_LOCK_TRIES)


def test_a_failed_rebase_is_a_question_before_patches(chain, monkeypatch, capsys):
    monkeypatch.setattr(work, "do_rebase", lambda a, branch: "conflict in f")
    assert chain() == 2
    assert [c[0] for c in chain.calls] == ["run"]
    assert "conflict in f" in capsys.readouterr().out
    assert [(r["step"], r["ok"]) for r in rows()][-1] == ("rebase", False)


def test_a_land_log_the_gate_cannot_write_is_a_question_not_a_traceback(chain, monkeypatch, capsys):
    """The chain runs the gate in-process now: an OSError from its log at the end of the ladder must stay a question."""
    monkeypatch.setattr(work.land_tool, "gate", lambda *a: (_ for _ in ()).throw(PermissionError("parent dir must be owned")))
    ok, why = REAL_DO_LAND(types.SimpleNamespace(pinned="/p"), "/r", HEAD, "/v", "/l")
    assert not ok and "parent dir must be owned" in why
    (journal.STATE).mkdir(parents=True, exist_ok=True)
    (journal.STATE / "land-n1.log").mkdir()
    assert chain() == 2 and "the land log" in capsys.readouterr().out, "before the worker runs, not after"
    assert not any(r.get("step") == "run" for r in rows())


def test_a_pinned_copy_removed_under_the_chain_is_a_question_not_a_traceback(chain, monkeypatch, capsys):
    """Another lane's landing removes this one's pinned copy, so the steps after the worker lose their rules: a row and a question."""
    from fichero_builder import jail

    def gone(a, branch):
        raise jail.JailMissing("no [jail] user and workroot in the rules file")
    monkeypatch.setattr(work, "do_rebase", gone)
    assert chain() == 2
    assert "QUESTION: " in capsys.readouterr().out and rows()[-1]["ok"] is False and "no [jail]" in rows()[-1]["detail"]


def test_a_worker_that_committed_and_never_said_done_goes_on_to_the_check(chain, monkeypatch):
    """`builder run` ends such a worker `done-unsaid` with exit 0: the branch has the work, so the check judges it, as for done."""
    monkeypatch.setattr(work, "do_run", lambda a, model: "done-unsaid")
    assert chain() == 0
    assert next(r for r in rows() if r["step"] == "run")["ok"] is True


def test_a_range_that_already_has_ready_is_not_reviewed_again(chain, monkeypatch, capsys):
    """Same input, same model: a queue restarted in `reviewing` must reuse the verdict, not pay for a second pass."""
    monkeypatch.setattr(work.land_tool, "unreviewed", lambda *a: [])
    monkeypatch.setattr(work, "do_review", lambda *a: pytest.fail("the model ran again"))
    assert chain() == 0


def test_a_red_guard_is_named_in_what_goes_back_to_the_worker():
    """A guards rung's detail is in its results, so the fix brief named the rung and not the guard."""
    r = {"rungs": [{"name": "guards", "ok": False, "results": [{"name": "check_a", "ok": True, "stderr_tail": "fine"}, {"name": "check_b", "ok": False, "stdout_tail": "b is wrong"}]}]}
    text = work._tail(r)
    assert "check_b" in text and "b is wrong" in text and "check_a" not in text


def test_run_makes_a_missing_worktree_as_the_jail_user_from_its_clone_and_leaves_an_existing_one(scratch, monkeypatch):
    """Maintainer's answer: the worker's worktree is made as the jail user when missing, from `<workroot>/root` at the base."""
    root = scratch.tmp / "wr" / "root"
    subprocess.run(["git", "clone", "-q", str(scratch.engine), str(root)], check=True)
    (scratch.tmp / "pin" / "harness.toml").write_text((scratch.tmp / "pin" / "harness.toml").read_text() + '[land]\nbranch = "integration"\n')
    wt = scratch.tmp / "wr" / "wt-n9"
    scratch.a.worktree, scratch.a.name = str(wt), "n9"
    assert work.ensure_worktree(scratch.a, "n9") == ""
    assert _g(wt, "rev-parse", "--abbrev-ref", "HEAD") == "n9" and (wt / "f").exists(), "a real worktree on a new branch, at origin's head"
    made = len(scratch.ran)
    assert work.ensure_worktree(scratch.a, "n9") == "" and len(scratch.ran) == made, "an existing one is left alone"
    scratch.a.worktree = str(scratch.tmp / "wr" / "wt-other")
    scratch.a.base = _g(root, "rev-parse", "HEAD")
    assert work.ensure_worktree(scratch.a, "other") == ""
    assert _g(scratch.a.worktree, "rev-parse", "HEAD") == scratch.a.base, "--base when one is given"
    scratch.a.worktree, scratch.a.base = str(scratch.tmp / "wr" / "wt-bad"), "0" * 40
    assert "could not be made" in work.ensure_worktree(scratch.a, "bad")


def test_do_run_refuses_with_the_reason_when_the_worktree_cannot_be_made(scratch, monkeypatch):
    monkeypatch.setattr(work.jail.Jail, "require", lambda self: None)
    monkeypatch.setattr(work, "ensure_worktree", lambda a, name: "the worktree could not be made: nope")
    with pytest.raises(RuntimeError, match="nope"):
        work.do_run(scratch.a, "sonnet")


def test_the_chain_finds_its_pinned_copy_again_inside_the_ladder_lock(chain, monkeypatch):
    """Another lane's landing may have removed the copy this lane started from; once the lock is held nothing can until the land gate is done."""
    seen = []
    a = types.SimpleNamespace(worktree="/w", name="n", pinned="/gone", issues=[1], repin=lambda: (seen.append("repin"), "/fresh")[1])
    monkeypatch.setattr(work, "do_check", lambda a_, *r: (seen.append(a_.pinned), {"ok": False, "failed": "x"})[1])
    assert work.after_run(a, "/r", "integration", "m")["kind"] == "red"
    assert seen == ["repin", "/fresh"]


def test_an_external_lanes_own_checkout_runs_its_chain_steps_as_the_owner(tmp_path):
    """Soak 2026-11-02: ie-batch2 waited in the owner's land-ie checkout, which the jail user cannot read; an external lane's
    tree outside the workroot runs its rebase, export and bundle as the owner, into the owner's own state dir."""
    import types

    from fichero_builder import work
    (tmp_path / "harness.toml").write_text(f'[jail]\nuser = "w"\nworkroot = "{tmp_path / "wr"}"\n')
    (tmp_path / "wr").mkdir()
    out = types.SimpleNamespace(pinned=str(tmp_path), worktree=str(tmp_path / "land-ie"), external=True)
    inside = types.SimpleNamespace(pinned=str(tmp_path), worktree=str(tmp_path / "wr" / "wt-x"), external=True)
    worker = types.SimpleNamespace(pinned=str(tmp_path), worktree=str(tmp_path / "land-ie"))
    assert work.owner_tree(out) and not work.owner_tree(inside) and not work.owner_tree(worker)
    (tmp_path / "land-ie").mkdir()
    r = work.as_worker(out, "pwd")
    assert r.returncode == 0 and r.stdout.strip().endswith("land-ie"), "as the owner, in the lane's own tree: no sudo"
    assert work.shared_state(out) == work.journal.STATE / "owner-trees"


def test_the_review_model_is_sonnet_unless_the_range_touches_harness_paths_or_it_is_the_milestones_last_step(tmp_path):
    """Manager 2026-11-02 (6a): sonnet by default; opus for harness, land or jail paths, and one opus pass per milestone."""
    import subprocess
    import types

    from fichero_builder import work

    def g(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q", "-b", "integration"), (tmp_path / "a").write_text("a"), g("add", "."), g("commit", "-qm", "base")
    g("checkout", "-q", "-b", "lane")
    (tmp_path / "fichero").mkdir()
    (tmp_path / "fichero" / "View.swift").write_text("x")
    g("add", "."), g("commit", "-qm", "product")
    a = types.SimpleNamespace(reviewer_fast="sonnet", opus_paths=work.OPUS_PATHS, last_step=False)
    head = g("rev-parse", "HEAD")
    assert work.pick_reviewer(a, str(tmp_path), "integration", head, "opus") == "sonnet"
    a.last_step = True
    assert work.pick_reviewer(a, str(tmp_path), "integration", head, "opus") == "opus", "the milestone's last step: one opus pass"
    a.last_step = False
    (tmp_path / "fichero-builder" / "fichero_builder").mkdir(parents=True)
    (tmp_path / "fichero-builder" / "fichero_builder" / "jail.py").write_text("x")  # #9190: the trust boundary, not all of fichero-builder/
    g("add", "."), g("commit", "-qm", "harness")
    assert work.pick_reviewer(a, str(tmp_path), "integration", g("rev-parse", "HEAD"), "opus") == "opus", "a harness path: opus"
    assert work.pick_reviewer(types.SimpleNamespace(), str(tmp_path), "integration", head, "opus") == "opus", "no fast reviewer set: the full one"


def test_harness_toml_sends_trust_boundary_paths_to_the_full_reviewer_and_every_other_path_to_the_fast_one():
    """#9190 (owner 2026-12-30): the Opus reviewer only on the riskier paths; every other path still gets the fast reviewer, so nothing goes unreviewed."""
    import tomllib
    from pathlib import Path

    paths = tuple(tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text())["models"]["reviewer_paths"])
    assert paths == tuple(work.OPUS_PATHS), "the code default and harness.toml name the same paths"
    full = ["fichero-builder/fichero_builder/jail.py", "fichero-builder/fichero_builder/policy_hook.py", "fichero-builder/fichero_builder/land_tool.py",
            "scripts/harness_review.py", "scripts/harness_land.py", "scripts/lane_ready_check.sh", "harness.toml"]
    fast = ["fichero-builder/fichero_builder/queue.py", "fichero-builder/fichero_builder/console.py", "fichero-builder/tests/test_queue_verb.py", "fichero/App.swift", "docs/x.md"]
    assert all(n.startswith(paths) for n in full), [n for n in full if not n.startswith(paths)]
    assert not any(n.startswith(paths) for n in fast), [n for n in fast if n.startswith(paths)]


class _Waited(Exception):
    pass


def _stop(_s):
    raise _Waited


def test_two_disjoint_batches_check_at_once_and_a_batch_sharing_a_file_waits(scratch):
    """Speed 3 (manager 2026-11-02): [check].parallel ladders at once, never two whose batches share a file; an unknown file
    list shares every file; parallel 1 is the old single ladder."""
    with work.ladder_slot("a", ["x.py"], 2) as s1:
        with work.ladder_slot("b", ["y.py"], 2) as s2:
            assert {s1, s2} == {"ladder", "ladder-2"}
        for name, files, n in (("c", ["x.py", "z.py"], 2), ("d", [], 2), ("e", ["z.py"], 1)):
            with pytest.raises(_Waited):
                with work.ladder_slot(name, files, n, sleep=_stop):
                    pass
    with work.ladder_slot("c", ["x.py"], 2) as s:
        assert s == "ladder"
    assert not list(journal.STATE.glob("*.files")), "a slot's file list goes with its lock"


def test_a_ladders_rung_hook_and_key_are_its_own_threads():
    """Speed 3: two ladders at once in the loop's chain threads: one chain's ON_RUNG never fires for the other's rungs."""
    import threading
    work.check_tool.ON_RUNG[0], work.check_tool._KEY[0] = "mine", "k"
    seen = []
    t = threading.Thread(target=lambda: seen.append((work.check_tool.ON_RUNG[0], work.check_tool._KEY[0])))
    t.start(), t.join()
    assert seen == [(None, "")] and work.check_tool.ON_RUNG[0] == "mine"
    work.check_tool.ON_RUNG[0], work.check_tool._KEY[0] = None, ""


def _early_chain(chain, monkeypatch, later_red: bool):
    """A fake ladder that reports ready and red-on-base green, then the rest green (or a later rung red)."""
    import threading
    started, release = threading.Event(), threading.Event()
    killed = []

    def review(a, repo, head, ladder, verdicts, model, holder=None):
        chain.calls.append(("review", model, ladder.endswith(".partial")))
        part = json.loads(Path(ladder).read_text()) if ladder.endswith(".partial") else {}
        chain.pending = part.get("pending")
        chain.guard_results = [len(r.get("results") or []) for r in part.get("rungs", []) if r["name"] == "guards"]
        if holder is not None:
            holder["proc"] = type("P", (), {"kill": lambda self: (killed.append(True), release.set())})()
        started.set()
        release.wait(5)
        return True, "READY"

    def check(a, repo, since, head, ladder):
        chain.calls.append(("check", since, head))
        work.check_tool.ON_RUNG[0]("red-on-base", True, [{"name": "ready", "ok": True}, {"name": "red-on-base", "ok": True}])
        assert not (Path(ladder).parent / (Path(ladder).name + ".partial")).exists(), "not after red-on-base: no guard has run yet (reviews 199, 207, 263, 275)"
        cheap = [{"name": n, "ok": True} for n in ("ready", "diff-bound", "red-on-base")] + [
            {"name": "guards", "ok": True, "results": [{"name": "check_a", "ok": True}, {"name": "check_b", "ok": True}]},
            {"name": "unit", "ok": True}, {"name": "security", "ok": True}, {"name": "contract-current", "ok": True}, {"name": "since-guards", "ok": True}]
        work.check_tool.ON_RUNG[0]("since-guards", True, cheap)
        assert started.wait(5), "the review started beside the ladder, before the check ended"
        if not later_red:
            release.set()
        return {"ok": not later_red, "failed": "pytest" if later_red else ""}
    monkeypatch.setattr(work, "do_review", review)
    monkeypatch.setattr(work, "do_check", check)
    monkeypatch.setattr(work.land_tool, "unreviewed", lambda *a: True)
    monkeypatch.setattr(work, "pick_reviewer", lambda *a: "opus")
    return killed


def test_the_review_starts_once_red_on_base_is_green_and_its_verdict_is_used(chain, monkeypatch):
    """Speed 2: the review runs beside the rest of the ladder over the partial ladder; a green check takes its verdict."""
    killed = _early_chain(chain, monkeypatch, later_red=False)
    assert chain() == 0
    assert [c[0] for c in chain.calls] == ["run", "rebase", "export", "fetch", "check", "review", "land"]
    assert chain.calls[5] == ("review", "opus", True) and not killed


def test_the_early_review_is_told_which_rungs_still_run_beside_it(chain, monkeypatch):
    """Reviews 199 and 207 (2026-11-03): the early review read a ladder of three rungs and answered 'no guards ran'; the partial
    file names the rungs still to come, in the ladder's order."""
    _early_chain(chain, monkeypatch, later_red=False)
    assert chain() == 0
    # #8256: perf left the ladder for the nightly on purpose (was ... "ui", "perf"]).
    assert chain.pending == ["build", "swift-core", "compile", "ui"], "only the build, the host-less Swift rung, the compile and the ui rung run beside the review"
    assert chain.guard_results == [2], "the reviewer reads every guard's result (the partial is written after since-guards)"


def test_a_later_red_rung_kills_the_early_review(chain, monkeypatch):
    """Speed 2: a rung after red-on-base goes red: the early review's process is killed and nothing lands."""
    killed = _early_chain(chain, monkeypatch, later_red=True)
    assert chain() != 0
    assert killed == [True] and "land" not in [c[0] for c in chain.calls]


def test_a_base_that_moved_during_the_check_is_rebased_before_the_review_and_a_disjoint_delta_keeps_the_green(chain, monkeypatch):
    """Manager 2026-11-02 (ie-batch2 lost 55 min): the chain never reviews a range whose base moved; it rebases first, and a
    base delta disjoint from the batch keeps the green check (a row names the new base) instead of a second ladder."""
    (chain.tmp / "harness.toml").write_text(RULES + "[train]\nenabled = false\n")  # no train: the rebase before the review stays
    import types
    bases, moved = iter(["b" * 40, "c" * 40]), iter([True, False])
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": next(bases))
    monkeypatch.setattr(work, "_git", lambda repo, *args: types.SimpleNamespace(stdout="fichero-builder/x.py\n", returncode=0))
    monkeypatch.setattr(work, "_base_moved", lambda a, branch, head: next(moved))
    monkeypatch.setattr(work, "keep_green", lambda repo, ob, of, nb, f, cfg, oh="", h="": (f"kept across rebase onto {nb[:9]}: base delta disjoint (1 file(s)); re-running guards", ("guards",))
                        if (ob, of, f) == ("b" * 40, ["fichero-builder/x.py"], ["fichero-builder/x.py"]) else ("", ()))
    monkeypatch.setattr(work, "kept_rows", lambda ladder, ob, oh, pinned: {"ready": {"ok": True}, "guards": {"ok": True}})
    seen = []
    monkeypatch.setattr(work, "do_check", lambda a, repo, since, head, ladder, partial=None: (chain.calls.append(("check", since, head)), seen.append(partial), {"ok": True, "failed": ""})[2])
    assert chain() == 0
    assert [c[0] for c in chain.calls] == ["run", "rebase", "export", "fetch", "check", "rebase", "export", "fetch", "check", "review", "land"]
    assert seen[0] is None and seen[1][0] == {"ready": {"ok": True}} and seen[1][1] == ("guards",), "the old rows stand except the rung the delta can change"
    assert "ccccccccc" in seen[1][2]
    assert any(r["step"] == "kept" and "re-running guards" in r["detail"] for r in rows())


def test_a_kept_rebase_without_the_old_green_rows_runs_the_whole_ladder(chain, monkeypatch):
    (chain.tmp / "harness.toml").write_text(RULES + "[train]\nenabled = false\n")  # no train: the rebase before the review stays
    bases, moved = iter(["b" * 40, "c" * 40]), iter([True, False])
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": next(bases))
    monkeypatch.setattr(work, "_git", lambda repo, *args: types.SimpleNamespace(stdout="fichero-builder/x.py\n", returncode=0))
    monkeypatch.setattr(work, "_base_moved", lambda a, branch, head: next(moved))
    monkeypatch.setattr(work, "keep_green", lambda *a, **k: ("kept: x", ("guards",)))
    monkeypatch.setattr(work, "kept_rows", lambda *a: {})
    assert chain() == 0
    assert [c[0] for c in chain.calls].count("check") == 2 and not any(r["step"] == "kept" for r in rows())


def _kept_chain(chain, monkeypatch, rerun):
    bases, seen = iter(["b" * 40, "c" * 40]), []
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": next(bases))
    monkeypatch.setattr(work, "_git", lambda repo, *args: types.SimpleNamespace(stdout="fichero-builder/x.py\n", returncode=0))
    monkeypatch.setattr(work, "keep_green", lambda repo, ob, of, nb, f, cfg, oh="", h="": (seen.append((ob, of, oh)), (f"kept across rebase onto {nb[:9]}", rerun))[1])
    monkeypatch.setattr(work, "kept_rows", lambda ladder, ob, oh, pinned: {"ready": {"ok": True}, "guards": {"ok": True}})
    monkeypatch.setattr(work, "do_check", lambda a, repo, since, head, ladder, partial=None: (chain.calls.append(("check", partial)), {"ok": True, "failed": ""})[1])
    return seen


def test_a_later_chain_of_a_ready_range_keeps_its_green_across_a_base_move(chain, monkeypatch):
    """2026-11-25, seg-inspector swift-green-2: READY at bf62549fc (14:52); its result was never collected and the chain that ran
    again at 15:30 on a moved base had no carry, so keep_green never ran and the whole ladder waited behind seg-hang. A READY range
    is remembered for the lane's next chain."""
    seen = _kept_chain(chain, monkeypatch, ("guards",))
    assert chain() == 0 and seen == [], "the first chain has nothing to keep"
    assert chain() == 0
    assert seen == [("b" * 40, ["fichero-builder/x.py"], HEAD)], "the READY range's base, files and head reach keep_green"
    assert chain.calls[-3][0] == "check" and chain.calls[-3][1][1] == ("guards",), "only the rung the delta can change runs"
    assert json.loads((chain.tmp / "s" / "green-n1.json").read_text())["base"] == "c" * 40, "the new READY is remembered in its place"


def test_a_kept_check_with_nothing_to_run_again_takes_no_ladder_slot(chain, monkeypatch):
    """A kept green with no rung to re-run waits behind no other lane's file-overlap hold."""
    _kept_chain(chain, monkeypatch, ())
    slots = []
    real = work.ladder_slot
    monkeypatch.setattr(work, "ladder_slot", lambda name, files, n, **k: (slots.append(name), real(name, files, n, **k))[1])
    assert chain() == 0 and slots == ["n1"], "the first chain takes a slot"
    assert chain() == 0 and slots == ["n1"], "the kept chain does not"


def test_keep_green_for_a_base_delta_that_shares_no_file_test_check_file_or_guard_with_the_batch_and_names_what_to_run_again(tmp_path):
    """The keep rule (manager 2026-11-24: 81 of 89 deltas were file-disjoint): the same patch, an ancestor move, and a delta touching none of:
    the batch's files, a test the batch ran (its changed tests, its whole-tests dirs), [check].check_paths, the guard glob. The delta then
    picks the rungs to run again: .md = guards; fichero/ = build; fichero-server/src = red-on-base (head half) and guards."""
    g = lambda *a: _g(tmp_path, *a)  # noqa: E731
    g("init", "-q"), g("config", "user.email", "t@e"), g("config", "user.name", "t")
    files = ("pkg/a.py", "pkg/tests/test_a.py", "pkg/tests/NOTES.md", "pkg/NOTES.md", "docs/x.md", "docs/y.md", "fichero/F.swift", "fichero-server/src/s.py",
             "other/b.py", "scripts/check_x.py", "harness.toml")
    for f in files:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("1\n")
    g("add", "."), g("commit", "-qm", "base")
    old = g("rev-parse", "HEAD")
    cfg = work.check_tool.Config(check_paths=("harness.toml",), guard_glob="scripts/check_*.py", whole_tests={"pkg/": "pkg/tests"})
    batch = ["pkg/a.py", "pkg/tests/test_a.py"]

    def move(*fs):
        g("reset", "-q", "--hard", old)
        for f in fs:
            (tmp_path / f).write_text((tmp_path / f).read_text() + "2\n")
        g("commit", "-qam", "move")
        return g("rev-parse", "HEAD")
    keep = lambda new, files=batch, head=None: work.keep_green(str(tmp_path), old, batch, new, files, cfg, old, head or new)  # noqa: E731
    words, rungs = keep(move("docs/x.md"))
    assert words.startswith("kept across rebase onto") and "base delta disjoint (1 file(s))" in words and rungs == ("guards",)
    assert keep(move("pkg/NOTES.md"))[1] == ("guards",), "a delta in the batch's own top dir, outside its tests, is disjoint now"
    assert keep(move("fichero/F.swift"))[1] == ("build", "compile")
    assert keep(move("fichero-server/src/s.py"))[1] == ("red-on-base", "guards", "unit")
    assert keep(move("docs/x.md", "fichero/F.swift", "fichero-server/src/s.py"))[1] == ("red-on-base", "guards", "unit", "build", "compile"), "a mixed delta runs the union, in ladder order"
    new = move("docs/x.md")
    assert work.keep_green(str(tmp_path), old, batch, new, batch, cfg) == ("", ()), "no heads: the patch cannot be compared"
    assert keep(new, ["pkg/a.py", "pkg/c.py"]) == ("", ()), "a different batch"
    for f in ("pkg/a.py", "harness.toml", "scripts/check_x.py", "pkg/tests/NOTES.md", "other/b.py"):
        assert keep(move(f)) == ("", ()), f"{f}: the batch's file, a check file, a guard, a dir the green run took whole, a path with no cheap answer"
    # same file names, different content: the patch of the rebased head is not the one the ladder judged
    new = move("docs/x.md")
    (tmp_path / "pkg" / "a.py").write_text("changed after the check\n")
    g("commit", "-qam", "new content in the batch file")
    assert keep(new, head=g("rev-parse", "HEAD")) == ("", ()), "new content rides no green"


def test_kept_rows_are_the_green_rows_of_the_old_ladder_for_exactly_its_head_base_and_pinned_copy(tmp_path):
    f = tmp_path / "ladder.json"
    f.write_text(json.dumps({"ok": True, "head": "h1", "since": "b1", "pinned": "/p/1", "rungs": [{"name": "ready", "ok": True}, {"name": "guards", "ok": True}]}))
    assert set(work.kept_rows(str(f), "b1", "h1", "/p/1")) == {"ready", "guards"}
    for args in (("b2", "h1", "/p/1"), ("b1", "h2", "/p/1"), ("b1", "h1", "/p/2")):
        assert work.kept_rows(str(f), *args) == {}
    assert work.kept_rows(str(tmp_path / "none.json"), "b1", "h1", "/p/1") == {}
    f.write_text(json.dumps({"ok": False, "head": "h1", "since": "b1", "pinned": "/p/1", "rungs": []}))
    assert work.kept_rows(str(f), "b1", "h1", "/p/1") == {}, "a red ladder keeps nothing"


def test_a_partial_do_check_reuses_the_held_rows_and_runs_red_on_base_head_only(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(work.land_tool, "resolve_branch", lambda repo, branch: "b2")
    monkeypatch.setattr(work.check_tool, "ladder_over", lambda *a, **k: seen.append((dict(work.check_tool.REUSE[0] or {}), work.check_tool.HEAD_GREEN_ONLY[0])) or {"ok": True, "failed": "", "rungs": []})
    monkeypatch.setattr(work.journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    a = types.SimpleNamespace(name="l", pinned="/p/1", ids=[])
    work.do_check(a, "/r", "integration", "h2", str(tmp_path / "l.json"), partial=({"ready": {"ok": True}}, ("guards",), "kept: x"))
    assert seen == [({"ready": {"ok": True}}, True)]
    assert work.check_tool.REUSE[0] is None and work.check_tool.HEAD_GREEN_ONLY[0] is False, "the flags never outlive the check"
    (row,) = [r for r in work.journal.read() if r["event"] == "check"]
    assert row["kept"] == "kept: x" and row["reran"] == ["guards"] and row["head"] == "h2"
    work.do_check(a, "/r", "integration", "h2", str(tmp_path / "l.json"))
    assert seen[1] == ({}, False)


def test_every_reason_a_pinned_refusal_lists_maps_to_the_approval_that_excuses_it():
    """Manager 2026-11-02: four approves of a conftest.py batch did nothing: its reason matched no approval kind."""
    tail = ("pipeline/tests/conftest.py: conftest.py is pinned by name anywhere (it changes what pytest does)\n"
            "scripts/x.py: a new file under a pinned path (only a new guard may be added there)\nthe diff deletes or weakens existing tests (t.py)")
    assert work.pinned_approvals(tail) == ["maintainer", "approve_weakened", "approve_pinned_new"]
    assert work.pinned_approvals("a.py: conftest.py is pinned by name anywhere (x)") == ["maintainer"]


def test_the_alert_names_the_group_that_blocked_not_the_files_last_line():
    """Alert harness-gen3-batch-1-75 read 'the review is not READY: READY': the grouped review file ends with the last group's verdict."""
    text = ("[group 1 of 3: a..b]\nfine\nREADY\n[group 2 of 3: b..c]\nbody\nNOT READY: a send-back never reaches a live session\n"
            "[group 3 of 3: c..d]\nnotes\nREADY")
    assert work.blocking(text, "READY") == "[group 2 of 3: b..c] NOT READY: a send-back never reaches a live session"
    assert work.blocking("body\nNOT READY: x", "NOT READY: x") == "NOT READY: x"
    assert work.blocking("nothing structured", "nothing structured") == "nothing structured"


def test_a_guard_data_stop_the_added_routes_rule_clears_runs_the_ladder_again_with_heads_copy(chain, monkeypatch):
    """dev-workflows.run.auto-rules (guard-data-added-routes, manager 2026-11-03): no alert, one `auto` row, the ladder again with
    head's copy of exactly the data files under the pinned guards."""
    (chain.tmp / "harness.toml").write_text(RULES.replace('[check]\n', '[check]\ncheck_paths = ["scripts/"]\nauto = ["guard-data-added-routes"]\nroutes_file = "api.json"\n'))
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": "b" * 40)
    monkeypatch.setattr(work, "_git", lambda repo, *args: types.SimpleNamespace(stdout="scripts/check_x_known_gaps.json\n", returncode=0))
    monkeypatch.setattr(work.check_tool, "known_gaps_added_only", lambda *a: "")
    seen = []

    def check(a, repo, since, head, ladder):
        seen.append(tuple(getattr(a, "guard_data", ())))
        return {"ok": bool(seen[-1]), "failed": "" if seen[-1] else "guards", "rungs": []}
    monkeypatch.setattr(work, "do_check", check)
    assert chain() == 0
    assert seen == [(), ("scripts/check_x_known_gaps.json",)]
    assert [(r["rule"], r["file"]) for r in journal.read() if r["event"] == "auto"] == [("guard-data-added-routes", "scripts/check_x_known_gaps.json")]
    monkeypatch.setattr(work.check_tool, "known_gaps_added_only", lambda *a: "removes ['GET /x']")
    seen.clear()
    assert chain() != 0 and seen == [()], "anything else still stops for the manager"


def test_a_guard_data_approval_narrower_than_the_batch_proposes_the_widened_approval_not_a_plain_red(chain, monkeypatch, capsys):
    """An approve named one known-gaps file; the batch then changed two. The chain asked a plain red (the manager re-read the ladder by
    hand). Correct: one guard-data alert naming the UNION, so an approve at this head widens it."""
    (chain.tmp / "harness.toml").write_text(RULES.replace('[check]\n', '[check]\ncheck_paths = ["scripts/"]\n'))
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": "b" * 40)
    monkeypatch.setattr(work, "_git", lambda repo, *args: types.SimpleNamespace(stdout="scripts/check_x_known_gaps.json\nscripts/check_y_known_gaps.json\n", returncode=0))
    monkeypatch.setattr(work, "do_check", lambda a, repo, since, head, ladder: {"ok": False, "failed": "guards", "rungs": []})
    real = work._chain
    monkeypatch.setattr(work, "_chain", lambda a: (setattr(a, "guard_data", ("scripts/check_x_known_gaps.json",)), real(a))[1])  # the queue's approve
    assert chain() == 2
    out = capsys.readouterr().out
    assert out.startswith("QUESTION: guards red") and "scripts/check_y_known_gaps.json" in out and "scripts/check_x_known_gaps.json" in out, out
    assert "widened" in out and "the check is red" not in out


def test_a_guard_data_change_that_landed_on_origin_after_the_pin_is_no_part_of_a_rebased_batch(tmp_path):
    """#8799: origin/integration shrank a guard data file after the pin. The lane's local integration ref lags origin, and the batch is
    rebased onto origin. A diff against the local ref counts the shrink as the batch's own, so the batch was held as 'guard data changed
    by the batch'. The batch's guard data is what it changed from its merge base with origin/integration: the shrink is no part of it."""
    up, origin, lane = tmp_path / "up", tmp_path / "origin.git", tmp_path / "lane"
    cfg = ("-c", "user.name=t", "-c", "user.email=t@e")
    subprocess.run(["git", "init", "-q", "-b", "integration", str(up)], check=True)
    (up / "scripts").mkdir()
    (up / "scripts" / "check_x_known_gaps.json").write_text('["GET /a", "GET /b"]\n')
    (up / "pkg").mkdir()
    (up / "pkg" / "a.py").write_text("1\n")
    _g(up, *cfg, "add", ".")
    _g(up, *cfg, "commit", "-qm", "base")
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    _g(up, "push", "-q", str(origin), "integration")
    _g(origin, "symbolic-ref", "HEAD", "refs/heads/integration")
    subprocess.run(["git", "clone", "-q", str(origin), str(lane)], check=True)
    _g(lane, "checkout", "-q", "-b", "wave")
    (lane / "pkg" / "a.py").write_text("2\n")
    _g(lane, *cfg, "commit", "-qam", "batch")
    (up / "scripts" / "check_x_known_gaps.json").write_text('["GET /a"]\n')  # the shrink lands on origin; the lane's local integration stays behind
    _g(up, *cfg, "commit", "-qam", "shrink")
    _g(up, "push", "-q", str(origin), "integration")
    _g(lane, "fetch", "-q", "origin")
    _g(lane, *cfg, "rebase", "-q", "origin/integration")
    shrink = "scripts/check_x_known_gaps.json"
    assert shrink in work.lane_diff(str(lane), work.r_since(str(lane), "integration"), "HEAD", "--name-only").split(), "the old diff counts the shrink as the batch's"
    since = work.land_tool.review_base(str(lane), "integration", "HEAD")
    assert since == work._git(str(lane), "rev-parse", "origin/integration").stdout.strip(), "with the head, the base is origin's tip, not the lagging local ref"
    assert work.lane_diff(str(lane), since, "HEAD", "--name-only").split() == ["pkg/a.py"]


def _json_unless_since(monkeypatch, clean_since):
    """A `_git` fake: the diff names a guard data file unless the range starts at `clean_since`."""
    def git(repo, *args):
        out = "pkg/a.py\n" if any(a.startswith(clean_since) for a in args) else "pkg/a.py\nscripts/check_x_known_gaps.json\n"
        return types.SimpleNamespace(stdout=out, returncode=0, stderr="")
    monkeypatch.setattr(work, "_git", git)


def test_a_guard_data_shrink_that_landed_on_origin_is_not_blamed_on_a_rebased_batch(chain, monkeypatch, capsys):
    """#8799: the local integration ref lags origin. Against it the batch's diff counts the shrink of a guard data file that landed on
    origin after the pin; from origin's tip (the base `check_since` gives) it is the batch's own code only. A red ladder must
    not be held as 'guard data changed by the batch' for a file the worker never touched."""
    (chain.tmp / "harness.toml").write_text(RULES.replace('[check]\n', '[check]\ncheck_paths = ["scripts/"]\n'))
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": "o" * 40)
    _json_unless_since(monkeypatch, "o" * 40)
    monkeypatch.setattr(work, "do_check", lambda a, repo, since, head, ladder: {"ok": False, "failed": "guards", "rungs": []})
    chain()
    out = capsys.readouterr().out
    assert "guard data changed by the batch" not in out and "the check is red" in out, out


def test_a_stacked_steps_guard_data_hold_ignores_the_files_of_the_step_under_it(chain, monkeypatch, capsys):
    """#8799, stacked: the step's range starts at the head under it, so a guard data file the lower step changed (not yet landed) is not
    the stacked step's."""
    (chain.tmp / "harness.toml").write_text(RULES.replace('[check]\n', '[check]\ncheck_paths = ["scripts/"]\n'))
    _json_unless_since(monkeypatch, "s" * 40)
    monkeypatch.setattr(work, "do_check", lambda a, repo, since, head, ladder: {"ok": False, "failed": "guards", "rungs": []})
    real = work._chain
    monkeypatch.setattr(work, "_chain", lambda a: (setattr(a, "stack_base", "s" * 40), real(a))[1])
    chain()
    out = capsys.readouterr().out
    assert "guard data changed by the batch" not in out and "the check is red" in out, out


BAKE = "import hashlib, pathlib; pathlib.Path('ident.txt').write_text(hashlib.sha256(pathlib.Path('contract.json').read_bytes()).hexdigest() + chr(10))"


def _generated_world(scratch):
    (scratch.tmp / "pin" / "harness.toml").write_text(
        f'[jail]\nuser = "wuser"\nworkroot = "{scratch.tmp}/wr"\n[check]\npython = "/py/python"\ngenerated = ["ident.txt"]\n'
        f'rebake = ["python3", "-c", "{BAKE}"]\nrebake_issue = "#4705"\n')

    def bake(w, contract):
        (w / "contract.json").write_text(contract)
        subprocess.run(["python3", "-c", BAKE], cwd=w, check=True)
    lines = "\n".join(f"line {i}" for i in range(20)) + "\n"
    bake(scratch.engine, lines)
    _g(scratch.engine, "add", "."), _g(scratch.engine, "commit", "-qm", "the contract")
    _g(scratch.wt, "pull", "-q")
    bake(scratch.wt, lines.replace("line 2\n", "line 2 mine\n"))
    _g(scratch.wt, "commit", "-qam", "mine: a route\n\nDirected-By: the maintainer\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>")
    bake(scratch.engine, lines.replace("line 17\n", "line 17 theirs\n"))
    _g(scratch.engine, "commit", "-qam", "theirs: another route")
    return bake


def test_a_rebase_whose_only_conflict_is_the_generated_identity_re_bakes_it_and_goes_on(scratch):
    """Manager 2026-11-04 (alerts 290, 291, 308): every landing made the other lanes conflict only on the contract identity."""
    _generated_world(scratch)
    assert work.do_rebase(scratch.a, "integration") == ""
    import hashlib
    contract = (scratch.wt / "contract.json").read_text()
    assert "line 2 mine" in contract and "line 17 theirs" in contract, "the sources merged"
    assert (scratch.wt / "ident.txt").read_text().strip() == hashlib.sha256(contract.encode()).hexdigest(), "the identity is of the merged contract"
    assert subprocess.run(["git", "-C", str(scratch.wt), "merge-base", "--is-ancestor", _g(scratch.engine, "rev-parse", "HEAD"), "HEAD"]).returncode == 0, "on top of origin"
    assert "mine: a route" in _g(scratch.wt, "log", "--format=%s", "-3"), "the lane's commit kept, with its message"
    assert _g(scratch.wt, "status", "--porcelain") == "" and not (scratch.wt / ".git" / "rebase-merge").exists()
    rows = [r for r in journal.read() if r["event"] == "rebake"]
    assert rows and rows[0]["files"] == ["ident.txt"] and rows[0]["lane"] == "n1"


def test_a_rebase_with_any_other_conflict_beside_the_identity_is_aborted_as_before(scratch):
    _generated_world(scratch)
    (scratch.wt / "f").write_text("mine"), _g(scratch.wt, "commit", "-qa", "--amend", "--no-edit")  # f and the identity conflict in one round
    (scratch.engine / "f").write_text("theirs"), _g(scratch.engine, "commit", "-qa", "--amend", "--no-edit")
    why = work.do_rebase(scratch.a, "integration")
    assert why.startswith("rebase onto origin/integration stopped on a conflict in f, ident.txt") and work.REBASE_CONFLICT in why and not (scratch.wt / ".git" / "rebase-merge").exists()
    assert not [r for r in journal.read() if r["event"] == "rebake"], "nothing was resolved, so no row says so"


def test_a_rebase_conflict_in_an_append_only_file_keeps_both_sides_lines(scratch):
    """#8955: an append-only list (both sides added a line) resolves to both lines, and the rebase goes on."""
    (scratch.tmp / "pin" / "harness.toml").write_text(
        f'[jail]\nuser = "wuser"\nworkroot = "{scratch.tmp}/wr"\n[check]\npython = "/py/python"\nappend_only = ["notes.txt"]\n')
    (scratch.engine / "notes.txt").write_text("a\n"), _g(scratch.engine, "add", "."), _g(scratch.engine, "commit", "-qm", "base notes")
    _g(scratch.wt, "pull", "-q")
    (scratch.wt / "notes.txt").write_text("a\nmine\n"), _g(scratch.wt, "commit", "-qam", "mine: a note")
    (scratch.engine / "notes.txt").write_text("a\ntheirs\n"), _g(scratch.engine, "commit", "-qam", "theirs: a note")
    assert work.do_rebase(scratch.a, "integration") == ""
    assert sorted((scratch.wt / "notes.txt").read_text().splitlines()) == ["a", "mine", "theirs"]
    assert _g(scratch.wt, "status", "--porcelain") == "" and not (scratch.wt / ".git" / "rebase-merge").exists()


def test_a_pinned_copy_removed_before_the_rebase_is_pinned_again_and_the_error_names_the_file_it_read(tmp_path):
    """batch-25, 2026-11-05 00:50: another lane's landing removed the older pinned copies while this chain held no ladder slot, and the
    rebase read [jail] from the gone copy. `_jail` pins again from the current base; with no way to, it names the file it read."""
    import types

    gone, fresh = tmp_path / "pinned-aaaaaaa", tmp_path / "pinned-bbbbbbb"
    fresh.mkdir()
    (fresh / "harness.toml").write_text('[jail]\nuser = "fichero-worker"\nworkroot = "/Users/Shared/fichero-worker"\n')
    a = types.SimpleNamespace(pinned=str(gone), repin=lambda: str(fresh))
    assert work._jail(a).user == "fichero-worker" and a.pinned == str(fresh)
    with pytest.raises(work.jail.JailMissing, match=f"{gone}/harness.toml is missing"):
        work._jail(types.SimpleNamespace(pinned=str(gone)))
    (gone).mkdir()
    (gone / "harness.toml").write_text("[check]\n")
    with pytest.raises(work.jail.JailMissing, match="harness.toml has no \\[jail\\] user and workroot"):
        work._jail(types.SimpleNamespace(pinned=str(gone)))


def test_a_review_that_never_reached_its_api_is_tried_again_and_then_is_an_alert_never_a_not_ready(chain, monkeypatch, capsys):
    """2026-11-07: an SSL error after the Mac woke came back as the review's text, read as NOT READY, and spent all three
    send-backs of a batch nobody had reviewed."""
    monkeypatch.setattr(work.time, "sleep", lambda s: None)
    said = iter([(False, "API Error: Unable to connect to API: SSL certificate hostname mismatch"), (True, "READY")])
    monkeypatch.setattr(work, "do_review", lambda *a: next(said))
    assert chain() == 0, "the second try reached the API and said READY: the batch goes on to land"
    assert "land" in [c[0] for c in chain.calls]
    monkeypatch.setattr(work, "do_review", lambda *a: (False, "API Error: Unable to connect to API: SSL certificate hostname mismatch"))
    chain.calls.clear()
    assert chain() == 2
    assert "could not reach its API" in capsys.readouterr().out and "land" not in [c[0] for c in chain.calls]
    assert work.unreachable("NOT READY: API Error: Unable to connect is mentioned in a finding") is False, "a verdict is a verdict"


def test_run_cmd_takes_the_package_from_the_pinned_copy_not_the_owners_checkout(scratch):
    """#6466: the jail user cannot read the owner's checkout, so `builder run` imports fichero_builder from the pinned copy
    (world-readable) when it holds one; a pinned copy without the package falls back to this one."""
    (scratch.tmp / "pin" / "fichero-builder" / "fichero_builder").mkdir(parents=True)
    cmd = work.run_cmd(scratch.a, "sonnet")
    assert f"PYTHONPATH={shlex.quote(str(scratch.tmp / 'pin' / 'fichero-builder'))} " in cmd, cmd
    (scratch.tmp / "pin" / "fichero-builder" / "fichero_builder").rmdir()
    assert f"PYTHONPATH={shlex.quote(str(Path(work.__file__).resolve().parents[1]))} " in work.run_cmd(scratch.a, "sonnet")


def test_run_cmd_puts_homebrew_on_the_path_the_jail_user_gets(scratch):
    """#6466: `sudo -H -u` resets PATH, and harness_start needs tmux (/opt/homebrew/bin): the first dispatched worker was 'gone' in a
    minute because tmux was not found and nobody saw the error."""
    cmd = work.run_cmd(scratch.a, "sonnet")
    assert "/opt/homebrew/bin:" in cmd.split("PATH=", 1)[1].split(" ", 1)[0], cmd


def test_run_cmd_puts_the_workroot_bin_first(scratch):
    """2026-12-04 move: the iMac has no Homebrew of the builder account; tmux and claude live in <workroot>/bin, so that comes first."""
    from fichero_builder import work as w
    root = w._jail(scratch.a).workroot
    cmd = work.run_cmd(scratch.a, "sonnet")
    path = cmd.split("PATH=", 1)[1].split(" ", 1)[0].strip("'")
    assert not root or path.startswith(f"{root}/.bin:{root}/bin:"), cmd  # #8262: the test-slot wrapper's dir, then the workroot bin
    assert not root or (Path(root) / ".bin" / "pytest").is_file(), cmd


def test_ensure_worktree_bases_a_managed_tree_on_a_bundle_of_the_steps_head(scratch, tmp_path):
    """#6466: the worker's root clone sees only origin, so a retried batch's head (in the engine repo) travels as a bundle: the
    managed tree starts at that head, on its new branch."""
    e, wr = scratch.engine, scratch.tmp / "wr"
    _g(e, "checkout", "-q", "-b", "feat")
    _commit(e, "one")
    head = _g(e, "rev-parse", "HEAD")
    _g(e, "checkout", "-q", "integration")
    subprocess.run(["git", "clone", "-q", str(e), str(wr / "root")], check=True)
    bundle = tmp_path / "base.bundle"
    _g(e, "branch", "base-lane-x", head)  # the ref the managed tree is fetched from (the loop names it after the lane)
    _g(e, "bundle", "create", str(bundle), "integration..base-lane-x")
    a = types.SimpleNamespace(**{**vars(scratch.a), "worktree": str(wr / "wt-x"), "base_bundle": str(bundle)})
    (scratch.tmp / "pin" / "harness.toml").write_text((scratch.tmp / "pin" / "harness.toml").read_text() + '[land]\nbranch = "integration"\n')
    assert work.ensure_worktree(a, "lane-x") == ""
    assert _g(wr / "wt-x", "rev-parse", "HEAD") == head and _g(wr / "wt-x", "branch", "--show-current") == "lane-x"


def test_restore_head_puts_a_tree_reset_behind_the_steps_head_back_on_it(scratch):
    """#9314: a retry or fresh session found the lane's tree reset to the base; the step's recorded head is restored before the start."""
    w = scratch.wt
    _commit(w, "one")
    head = _g(w, "rev-parse", "HEAD")
    _g(w, "reset", "-q", "--hard", "origin/integration")
    assert work.restore_head(scratch.a, head) == ""
    assert _g(w, "rev-parse", "HEAD") == head


def test_restore_head_leaves_a_dirty_tree_and_a_tree_past_the_head_alone(scratch):
    """A tree with uncommitted edits is never reset, and a tree that already holds the head (ahead of it) is left as it is."""
    w = scratch.wt
    _commit(w, "one")
    head = _g(w, "rev-parse", "HEAD")
    _g(w, "reset", "-q", "--hard", "origin/integration")
    (w / "scratch.txt").write_text("edit")
    _g(w, "add", "scratch.txt")
    assert "uncommitted" in work.restore_head(scratch.a, head) and _g(w, "rev-parse", "HEAD") != head
    _g(w, "reset", "-q", "--hard", head)
    _commit(w, "two")
    past = _g(w, "rev-parse", "HEAD")
    assert work.restore_head(scratch.a, head) == "" and _g(w, "rev-parse", "HEAD") == past


def test_a_review_started_by_do_review_leaves_its_dirs_where_the_sweep_looks(tmp_path, monkeypatch):
    """#6589: the review runs in its own process, which finds the state dir only through the environment; the loop's --state must reach it."""
    import os
    import time

    from fichero_builder import scratch
    fake = tmp_path / "scripts"
    fake.mkdir()
    (fake / "harness_review.py").write_text(
        f"import sys\nsys.path.insert(0, {str(Path(work.__file__).parents[1])!r})\nfrom fichero_builder import scratch\n"
        "(scratch.review_dir() / 'review-tree-left').mkdir()\nprint('READY')\n")
    monkeypatch.setattr(work, "SCRIPTS", fake)
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")  # what `--state` does in the loop's process
    monkeypatch.delenv("FICHERO_BUILDER_STATE", raising=False)
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    ok, out = work.do_review(types.SimpleNamespace(name="m", pinned="/p"), "/r", "abc1234def", "/l.json", "/v.json", "opus")
    assert ok, out
    left = tmp_path / "s" / "review-scratch" / "review-tree-left"
    assert left.is_dir() and not (tmp_path / "home").exists(), "under the loop's state dir, not the default one in $HOME"
    os.utime(left, (time.time() - 7 * 3600,) * 2)
    monkeypatch.setattr(scratch, "_held", lambda: "")
    (tmp_path / "harness.toml").write_text("")
    f, n, _ = scratch.list_step(tmp_path)
    assert n == 1 and str(left) in f.read_text()


def test_batches_sharing_only_generated_contract_files_get_two_slots_and_one_sharing_a_source_file_waits_with_a_row(scratch):
    """#6589: the contract files every route change regenerates never make two checks wait; a shared source file still does, and
    a wait on a clash with a free slot is one `lock` row naming the file."""
    gen = list(work.GENERATED_CLASH_FREE)
    with work.ladder_slot("a", ["a.py", *gen], 3) as s1:
        with work.ladder_slot("b", ["b.py", *gen], 3) as s2:
            assert s1 != s2
        with pytest.raises(_Waited):
            with work.ladder_slot("c", ["a.py", *gen], 3, sleep=_stop):
                pass
    rows = [r for r in journal.read() if r.get("event") == "lock" and r.get("state") == "clash"]
    assert len(rows) == 1 and "a.py" in rows[0]["detail"] and not any(g in rows[0]["detail"] for g in gen) and rows[0]["holder"] == "a"


def test_a_rebase_conflict_names_the_files_and_the_commits_that_touched_them_for_the_worker(scratch):
    """run.rebase-conflict-fix-round: the why carries, after REBASE_CONFLICT, the worker's fix text: the conflicting files, origin's
    commits since the branch's base that touched them (sha and subject), and the instruction to rebase keeping both sides."""
    (scratch.wt / "f").write_text("mine"), _g(scratch.wt, "commit", "-qam", "mine")
    (scratch.engine / "f").write_text("theirs"), _g(scratch.engine, "commit", "-qam", "ci: theirs changed f")
    (scratch.engine / "g").write_text("other"), _g(scratch.engine, "add", "g"), _g(scratch.engine, "commit", "-qm", "an unrelated file")
    why = work.do_rebase(scratch.a, "integration")
    head, text = why.split(work.REBASE_CONFLICT, 1)
    assert head == "rebase onto origin/integration stopped on a conflict in f"
    sha = _g(scratch.engine, "rev-parse", "--short", "HEAD~1")
    assert "Conflicting files:\n- f\n" in text and f"- {sha} ci: theirs changed f" in text and "an unrelated file" not in text
    assert "keeping BOTH sides" in text and "DONE" in text and "mine" in text, "it names the commit it stopped applying"
    assert not (scratch.wt / ".git" / "rebase-merge").exists() and _g(scratch.wt, "log", "--format=%s", "-1") == "mine"


def test_a_conflict_is_a_conflict_kind_for_the_loop(chain, monkeypatch, capsys):
    monkeypatch.setattr(work, "do_rebase", lambda a, branch: "stopped on a conflict in f" + work.REBASE_CONFLICT + "Conflicting files:\n- f")
    assert chain() == 2
    assert "stopped on a conflict in f" in capsys.readouterr().out
    assert [(r["step"], r["ok"], r["detail"]) for r in rows()][-1] == ("rebase", False, "stopped on a conflict in f")


@pytest.mark.parametrize("words", ["Your local changes are stashed, however applying them\nresulted in conflicts.", "Successfully rebased."])
def test_a_kept_autostash_is_said_whatever_git_prints(scratch, monkeypatch, words):
    """2026-11-25: git 2.56 on GitHub's Linux runner prints "applying them resulted in conflicts", not "autostash resulted in
    conflicts", and do_rebase called the rebase clean (an edit kept only in the stash). The stash count is read, the words second."""
    real = work.as_worker

    def reworded(a, cmd, *args, **kw):
        r = real(a, cmd, *args, **kw)
        if " rebase " in cmd and r.returncode == 0:
            return subprocess.CompletedProcess(cmd, 0, "", words)
        return r
    monkeypatch.setattr(work, "as_worker", reworded)
    (scratch.engine / "f").write_text("theirs"), _g(scratch.engine, "commit", "-qam", "theirs")
    (scratch.wt / "f").write_text("unstaged edit")
    why = work.do_rebase(scratch.a, "integration")
    assert why.startswith("the rebase onto origin/integration went through but the tree's unstaged changes conflict with it (kept in the stash: f)")


ROUTE_OK = ("check_openapi_route_set_current: [ok] fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json\n"
            "The route set (1015 operations) matches all 3 contracts.")


def _timed_out_guards(also=()):
    return {"ok": False, "failed": "guards", "also_failed": list(also), "rungs": [{"name": "guards", "ok": False, "results": [
        {"name": "check_openapi_route_set_current", "ok": False, "timed_out": True, "retried": True, "exit_code": -9, "stdout_tail": ROUTE_OK},
        {"name": "check_spec_citations", "ok": True}]}]}


def test_a_guards_red_that_is_only_timeouts_runs_the_ladder_once_more_and_is_never_a_fix_round(chain, monkeypatch, capsys):
    """local.check.guard-timeout-is-not-red: 2026-11-25 12:27, builder-fixes reliab-1. check_openapi_route_set_current printed every
    contract [ok], timed out twice at load 66, and the fix round told the worker to regenerate the contracts; it could not, and said
    WAITING. A red whose every failed guard timed out judged nothing: the ladder runs once more, then it is a timed-out question."""
    results = [_timed_out_guards(), _timed_out_guards()]
    monkeypatch.setattr(work, "do_check", lambda a, repo, since, head, ladder: results.pop(0))
    assert chain() == 2
    out = capsys.readouterr().out
    assert "guards timed out twice under load" in out and "check_openapi_route_set_current" in out
    assert "regenerate" not in out and "Fix:" not in out, "no fix the worker cannot do"
    assert results == [], "the ladder ran twice"
    assert any(r["detail"].startswith("guards timed out under load (check_openapi_route_set_current)") for r in rows() if r["step"] == "check")


def test_a_timeout_that_passes_the_second_time_goes_on_green(chain, monkeypatch):
    results = [_timed_out_guards(), {"ok": True, "failed": ""}]
    monkeypatch.setattr(work, "do_check", lambda a, repo, since, head, ladder: results.pop(0))
    assert chain() == 0


def test_a_timeout_beside_a_real_red_is_the_real_red_with_no_fix_for_the_timed_out_guard():
    r = _timed_out_guards(also=["ruff"])
    assert work.timed_out_only(r) == []
    r2 = _timed_out_guards()
    r2["rungs"][0]["results"].append({"name": "check_x", "ok": False, "stdout_tail": "FAIL"})
    assert work.timed_out_only(r2) == []
    assert work.timed_out_only(_timed_out_guards()) == ["check_openapi_route_set_current"]


def test_with_the_train_on_two_batches_sharing_a_source_file_check_at_once_with_no_clash_row(scratch, tmp_path):
    """local.check.no-same-file-wait (2026-11-26: 11.4 h a day waited for a slot behind a shared file): with the train on, its
    candidate merge and rungs judge two steps that share a file together, so a free slot is taken whatever the others hold."""
    pin = tmp_path / "pin2"
    pin.mkdir()
    (pin / "harness.toml").write_text("[train]\nenabled = true\n")
    assert work.train_enabled(pin)
    with work.ladder_slot("seg-draw", ["fichero-server/src/segments.py"], 2, by_file=not work.train_enabled(pin)) as s1:
        with work.ladder_slot("seg-finish", ["fichero-server/src/segments.py"], 2, sleep=_stop, by_file=not work.train_enabled(pin)) as s2:
            assert {s1, s2} == {"ladder", "ladder-2"}
    assert not [r for r in journal.read() if r.get("state") == "clash"]


def test_with_the_train_off_a_batch_sharing_a_file_still_waits(scratch, tmp_path):
    pin = tmp_path / "pin3"
    pin.mkdir()
    (pin / "harness.toml").write_text("[train]\nenabled = false\n")
    assert not work.train_enabled(pin) and not work.train_enabled(tmp_path / "nowhere")
    with work.ladder_slot("seg-draw", ["fichero-server/src/segments.py"], 2, by_file=not work.train_enabled(pin)):
        with pytest.raises(_Waited):
            with work.ladder_slot("seg-finish", ["fichero-server/src/segments.py"], 2, sleep=_stop, by_file=not work.train_enabled(pin)):
                pass
    assert [r["holder"] for r in journal.read() if r.get("state") == "clash"] == ["seg-draw"]


def _beside(chain, monkeypatch, red_at: str, verdict: str):
    """[review].beside_ladder on: a fake ladder reports ready and diff-bound, then goes red at `red_at` ('' = green); the review
    answers `verdict` and is never killed."""
    (chain.tmp / "harness.toml").write_text(RULES + "[review]\nbeside_ladder = true\n")
    seen = {}

    def review(a, repo, head, ladder, verdicts, model, holder=None):
        chain.calls.append(("review", model, ladder.endswith(".partial")))
        seen["after"] = [x["name"] for x in json.loads(Path(ladder).read_text()).get("rungs", [])] if ladder.endswith(".partial") else None
        return verdict == "READY", ("looks fine\n" + verdict)

    def check(a, repo, since, head, ladder):
        chain.calls.append(("check", since, head))
        instant = [{"name": "ready", "ok": red_at != "ready"}]
        work.check_tool.ON_RUNG[0]("ready", red_at != "ready", instant)
        if red_at == "ready":
            return {"ok": False, "failed": "ready"}
        both = instant + [{"name": "diff-bound", "ok": True}]
        work.check_tool.ON_RUNG[0]("diff-bound", True, both)
        return {"ok": not red_at, "failed": red_at}
    monkeypatch.setattr(work, "do_review", review)
    monkeypatch.setattr(work, "do_check", check)
    monkeypatch.setattr(work.land_tool, "unreviewed", lambda *a: True)
    monkeypatch.setattr(work, "pick_reviewer", lambda *a: "opus")
    return seen


def test_a_review_runs_beside_the_ladder_and_a_red_with_a_not_ready_is_one_fix_round(chain, monkeypatch):
    """local.review.beside-the-ladder: the review starts after the instant rungs, runs while the rest of the ladder runs, and a red
    ladder with a NOT READY at one head is one fix round holding both under their own headings."""
    seen = _beside(chain, monkeypatch, red_at="unit", verdict="NOT READY: the fetch can fail")
    assert chain() != 0
    assert seen["after"] == ["ready", "diff-bound"], "it started after the instant rungs, over a ladder of only those"
    assert "land" not in [c[0] for c in chain.calls]
    r = work.red_and_not_ready({"ok": False, "kind": "red", "why": "the check is red", "findings": "failed rung: unit"}, False, "NOT READY: x")
    assert r["kind"] == "red" and "## The check is red\nfailed rung: unit" in r["findings"] and "## The review: NOT READY\nNOT READY: x" in r["findings"]
    assert work.red_and_not_ready({"why": "w", "findings": "f"}, True, "READY") == {"why": "w", "findings": "f"}, "a READY beside a red: as before"


def test_a_ready_red_no_review_is_started(chain, monkeypatch):
    _beside(chain, monkeypatch, red_at="ready", verdict="READY")
    assert chain() != 0
    assert "review" not in [c[0] for c in chain.calls], "an instant rung red starts no review"


def test_a_step_enters_the_train_only_green_and_ready_at_one_head(chain, monkeypatch):
    _beside(chain, monkeypatch, red_at="", verdict="NOT READY: a gap")
    assert chain() != 0 and "land" not in [c[0] for c in chain.calls], "green with a NOT READY goes back, as today"
    chain.calls.clear()
    _beside(chain, monkeypatch, red_at="", verdict="READY")
    assert chain() == 0 and [c[0] for c in chain.calls][-1] == "land", "green and READY at one head: on to the train or the land"
    assert not work.beside_ladder(chain.tmp / "nowhere")


def test_a_head_that_merged_origin_and_resolved_the_conflict_is_taken_as_it_is_never_rebased_into_it_again(scratch):
    """2026-11-26 (app-bugs files-batch, builder-batch ci-actions-1): told to rebase, the worker merged origin/integration and resolved
    the conflict; the loop's rebase replayed the commits around the merge into the same conflict, round after round."""
    (scratch.wt / "f").write_text("mine"), _g(scratch.wt, "commit", "-qam", "mine")
    (scratch.engine / "f").write_text("theirs"), _g(scratch.engine, "commit", "-qam", "theirs")
    why = work.do_rebase(scratch.a, "integration")
    assert "rebase, not merge" in why, "the worker's text says it"
    _g(scratch.wt, "fetch", "-q", "origin")
    subprocess.run(["git", "-C", str(scratch.wt), "merge", "-q", "origin/integration"], capture_output=True)  # conflicts
    (scratch.wt / "f").write_text("mine and theirs")
    _g(scratch.wt, "commit", "-qam", "merge origin/integration, both sides kept")
    head = _g(scratch.wt, "rev-parse", "HEAD")
    assert work.do_rebase(scratch.a, "integration") == "", "no new conflict"
    assert _g(scratch.wt, "rev-parse", "HEAD") == head and (scratch.wt / "f").read_text() == "mine and theirs", "taken as it is"
    assert [r for r in journal.read() if r.get("state") == "already-on-base"]


def test_a_held_review_step_stops_green_with_no_review_and_no_verdict(chain, monkeypatch):
    """local.speed.one-review-per-stage: with hold_review the chain ends after the cheap rungs and the base check, starts no review
    (early or final), runs no land gate, and returns held for the stage's one review."""
    import types
    _beside(chain, monkeypatch, red_at="", verdict="READY")
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": (_ for _ in ()).throw(RuntimeError("no git here")))
    a = types.SimpleNamespace(name="n1", issues=[7], worktree=str(chain.tmp / "wt"), pinned=str(chain.tmp), hold_review=True)
    r = work.after_run(a, "repo", "integration", "opus")
    assert r["ok"] and r["held"] and r["head"] == HEAD
    assert [c[0] for c in chain.calls] == ["rebase", "export", "fetch", "check"], "no review, no land"
    assert not (chain.tmp / "s" / "verdicts-n1.json").exists()


def test_a_stage_review_removes_the_held_ladder_copies_it_read(chain, monkeypatch, tmp_path):
    """The held copies of a stage's ladder are removed after its one review, ready or not (no unbounded disk use)."""
    import types
    a = types.SimpleNamespace(name="n1")
    (tmp_path / "s").mkdir(exist_ok=True)
    heads = ["a" * 40, "b" * 40]
    for h in heads:
        Path(work.held_ladder("n1", h)).write_text("{}")
    monkeypatch.setattr(work, "pick_reviewer", lambda *x: "opus")
    monkeypatch.setattr(work.land_tool, "unreviewed", lambda *x: True)
    monkeypatch.setattr(work, "do_review", lambda *x: (False, "no"))
    assert work.stage_review(a, "repo", "integration", heads, "opus") == {"ok": False, "text": "no"}
    assert not [p for p in (tmp_path / "s").glob("ladder-n1-*")]


def test_a_stage_review_with_an_unreachable_reviewer_is_an_error_and_keeps_the_copies(chain, monkeypatch, tmp_path):
    """No review happened: retried, then an error (a block, never a fix round), and the ladder copies stay for the next try."""
    import types
    a = types.SimpleNamespace(name="n1", worktree="wt")
    (tmp_path / "s").mkdir(exist_ok=True)
    heads = ["a" * 40]
    Path(work.held_ladder("n1", heads[0])).write_text("{}")
    calls = []
    monkeypatch.setattr(work, "pick_reviewer", lambda *x: "opus")
    monkeypatch.setattr(work, "unreachable", lambda t: True)
    monkeypatch.setattr(work, "REVIEW_RETRY_WAITS_S", (0,))
    monkeypatch.setattr(work.land_tool, "unreviewed", lambda *x: True)
    monkeypatch.setattr(work, "do_review", lambda *x: (calls.append(1), (False, "SSL error"))[1])
    r = work.stage_review(a, "repo", "integration", heads, "opus")
    assert r["ok"] is False and r["error"] is True and len(calls) == 2
    assert Path(work.held_ladder("n1", heads[0])).exists()


def test_a_stage_review_of_a_range_that_has_its_verdict_runs_no_model(chain, monkeypatch, tmp_path):
    import types
    a = types.SimpleNamespace(name="n1")
    (tmp_path / "s").mkdir(exist_ok=True)
    monkeypatch.setattr(work.land_tool, "unreviewed", lambda *x: False)
    monkeypatch.setattr(work, "do_review", lambda *x: (_ for _ in ()).throw(AssertionError("model ran")))
    r = work.stage_review(a, "repo", "integration", ["a" * 40], "opus")
    assert r["ok"] and "no second model pass" in r["text"]


def test_the_same_tree_twice_runs_the_ladder_once_and_a_message_only_amend_reuses_every_tree_rung(scratch, monkeypatch):
    """local.perf.verdict-remembered and local.perf.rungs-keyed-by-tree (#6875, #6876): a second check of the same head, base and
    pinned copy, with no approval, gets the old verdict without a ladder; an amend that changes only the message keeps every rung
    result but those that read commit messages (ready, guards; red-on-base when its Already built lines differ), reds too."""
    seen = []
    names = ("ready", "diff-bound", "red-on-base", "guards", "security", "unit")
    rungs = [{"name": n, "ok": n != "unit", "stdout_tail": n} for n in names]
    monkeypatch.setattr(work.check_tool, "ladder_over",
                        lambda *a, **k: seen.append(dict(work.check_tool.REUSE[0] or {})) or {"ok": False, "failed": "unit", "rungs": rungs})
    _g(scratch.engine, "checkout", "-qb", "side")
    (scratch.engine / "g").write_text("1")
    _g(scratch.engine, "add", "g"), _g(scratch.engine, "commit", "-qm", "two")
    head = _g(scratch.engine, "rev-parse", "HEAD")
    a = types.SimpleNamespace(**vars(scratch.a), ids=[])
    ladder = str(scratch.tmp / "ladder.json")
    work.do_check(a, str(scratch.engine), "integration", head, ladder)
    again = work.do_check(a, str(scratch.engine), "integration", head, ladder)
    assert len(seen) == 1, "the same tree twice runs once"
    assert again["ok"] is False and again["failed"] == "unit" and again["remembered"] is True, "the old finding comes back at once"
    assert [r.get("remembered") for r in journal.read() if r["event"] == "check"] == [None, True]
    _g(scratch.engine, "commit", "--amend", "-qm", "two, said better")
    amended = _g(scratch.engine, "rev-parse", "HEAD")
    work.do_check(a, str(scratch.engine), "integration", amended, ladder)
    assert len(seen) == 2 and set(seen[1]) == {"diff-bound", "red-on-base", "security", "unit"}, "ready and guards read the messages"
    assert seen[1]["unit"]["ok"] is False and seen[1]["unit"]["reused"] == head
    a.approve_red = True
    work.do_check(a, str(scratch.engine), "integration", amended, ladder)
    assert len(seen) == 3, "an approval is part of the key: it runs"


def test_a_remembered_verdict_takes_no_ladder_slot(chain, monkeypatch):
    monkeypatch.setattr(work, "remembered", lambda a, repo, since, head, ladder: ({"ok": False, "failed": "unit", "rungs": []}, None))
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": "b" * 40)
    monkeypatch.setattr(work, "ladder_slot", lambda *a, **k: pytest.fail("a remembered verdict waited for a ladder slot"))
    (chain.tmp / "s").mkdir(exist_ok=True)
    (chain.tmp / "s" / "ladder-n1.json").write_text("{}")  # the verdict is read from the lane's ladder file
    chain()
    assert ("check", "integration", HEAD) in chain.calls


def test_a_not_red_on_base_alert_names_the_test_file_not_pytests_banner():
    """manager 2026-12-14: the alert kept the LAST 300 characters, so a NOT RED ON BASE refusal showed pytest's KNOWN BROKEN banner
    and hid the file; research 1.4 was misread as a passing run. The alert keeps the start, which names the reason and the file."""
    banner = " | ".join(["====================== KNOWN BROKEN, SPECIFIED, NOT FIXED ======================"] * 6)
    tail = ("NOT RED ON BASE: fichero-server/tests/unit/api/test_chat_provider_model_details.py passes at 2108227e4, so it proves "
            f"nothing (base ran on imac, tree /x: {banner})\nneeds-approval")
    why = work.refusal_why(tail)
    assert why.startswith("NOT RED ON BASE: fichero-server/tests/unit/api/test_chat_provider_model_details.py passes")
    assert len(why) <= 300 and "needs-approval" not in why
    assert work.refusal_why("short reason\nneeds-approval") == "short reason"


@pytest.mark.parametrize("trained", [True, False])
def test_with_a_train_a_passed_check_whose_base_moved_goes_to_review_at_its_own_head(chain, monkeypatch, trained):
    """local.train.no-rebase-before-review (12-18 11:30-12:56: 10 of 11 passed checks were rebased and checked again before any review,
    so no step reached `train` for 90 min): with [train].enabled the train merges the step onto the tip; with it off the rebase stays."""
    (chain.tmp / "harness.toml").write_text(RULES + f"[train]\nenabled = {str(trained).lower()}\n")
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": "b" * 40)
    monkeypatch.setattr(work, "lane_diff", lambda *a, **k: "f.py")
    monkeypatch.setattr(work, "keep_green", lambda *a, **k: ("", ()))
    monkeypatch.setattr(work, "_base_moved", lambda a, branch, head: True)
    chain()
    before = [r for r in rows() if r["step"] == "rebase" and "before its review" in r["detail"]]
    kinds = [c[0] for c in chain.calls]
    if trained:
        assert not before and kinds[kinds.index("check"):kinds.index("review") + 1] == ["check", "review"], "reviewed at the head it checked"
        assert [c for c in chain.calls if c[0] == "review"] and kinds.count("check") == 1
    else:
        assert before and kinds.count("check") > 1, "no train: a range that cannot land is rebased and checked again first"


def test_a_dns_outage_is_one_retry_then_network_down_and_the_next_tries_wait_without_sleeping(scratch, monkeypatch):
    """#8634 (2026-12-25, 35 min without DNS): "Could not resolve host" is retried once, then said as the network, never "conflict left to a
    person"; the tries after it return at once (no tick sleeps), the pause doubling, and a try after the pause runs again."""
    sleeps, calls, now = [], [], [1000.0]
    monkeypatch.setattr(work, "time", types.SimpleNamespace(sleep=sleeps.append, time=lambda: now[0]))
    monkeypatch.setitem(work._NET_DOWN, "until", 0.0), monkeypatch.setitem(work._NET_DOWN, "pause", 0)
    real = work.as_worker

    def down(a, cmd, *args, **kw):
        if " rebase " in cmd:
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 128, "", "fatal: unable to access 'https://github.com/x.git/': Could not resolve host: github.com")
        return real(a, cmd, *args, **kw)

    monkeypatch.setattr(work, "as_worker", down)
    why = work.do_rebase(scratch.a, "integration")
    assert why.startswith(work.NETWORK_DOWN) and "conflict" not in why and work.REBASE_CONFLICT not in why
    assert len(calls) == 2 and sleeps == [work.NETWORK_RETRY_S], "one retry, the one short sleep"
    with pytest.raises(RuntimeError, match=work.NETWORK_DOWN):
        work.do_rebase(scratch.a, "integration", raises=True)
    assert len(calls) == 2 and sleeps == [work.NETWORK_RETRY_S], "the tick inside the pause: nothing runs, nothing sleeps"
    assert work.do_rebase(scratch.a, "integration").startswith(work.NETWORK_DOWN) and len(calls) == 4, "a check chain's rebase inside the pause really tries the network"
    now[0] += 200
    with pytest.raises(RuntimeError, match=work.NETWORK_DOWN):
        work.do_rebase(scratch.a, "integration", raises=True)
    assert len(calls) == 6, "after the pause the tick tries again"
    assert work._NET_DOWN["until"] - now[0] == 240, "and the pause doubled"


def test_the_ladder_slot_is_released_when_the_checks_finish_not_held_through_the_review_9189(chain, monkeypatch):
    """#9189: finished steps waited 32-38 min for a slot held through the 2-wide review pool: the slot closes once the check is green, the
    review (early or final) and the land gate run holding none."""
    import contextlib
    held = []

    @contextlib.contextmanager
    def slot(*a, **k):
        held.append(True)
        try:
            yield "slot"
        finally:
            held.pop()
    monkeypatch.setattr(work, "ladder_slot", slot)
    monkeypatch.setattr(work, "_remembered_head", lambda *a: False)
    seen = {}
    monkeypatch.setattr(work.land_tool, "unreviewed", lambda *a: True)
    monkeypatch.setattr(work, "pick_reviewer", lambda *a: "opus")
    monkeypatch.setattr(work, "do_check", lambda *a: (seen.setdefault("check", []).append(bool(held)), {"ok": True, "failed": ""})[1])
    monkeypatch.setattr(work, "do_review", lambda *a, **k: (seen.setdefault("review", []).append(bool(held)), (True, "READY"))[1])
    monkeypatch.setattr(work, "do_land", lambda *a: (seen.setdefault("land", []).append(bool(held)), (True, PUSH))[1])
    assert chain() == 0
    assert seen == {"check": [True], "review": [False], "land": [False]}, "the checks hold the slot; the review and the land gate hold none"
    assert held == []


def test_an_early_review_that_could_not_reach_its_api_is_retried_not_a_fix_round_9189(chain, monkeypatch):
    """#9189: the early-review result skipped the unreachable-API retry, so an API failure came back as a worker fix round."""
    _beside(chain, monkeypatch, red_at="", verdict="READY")
    answers = iter([(False, "SSL error: could not reach the API"), (True, "looks fine\nREADY")])
    calls = []
    monkeypatch.setattr(work, "do_review", lambda a, repo, head, ladder, verdicts, model, holder=None: (calls.append(ladder.endswith(".partial")), next(answers))[1])
    monkeypatch.setattr(work, "unreachable", lambda t: "could not reach" in t)
    monkeypatch.setattr(work, "REVIEW_RETRY_WAITS_S", (0,))
    assert chain() == 0
    assert calls == [True, False], "the early review failed to reach its API; one more review ran over the final ladder"
    assert "land" in [c[0] for c in chain.calls]


def test_the_early_review_pool_is_review_at_once_wide_9189(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    """#9189: only 2 model reviews ran at once across all lanes; `[review].at_once` (default 6) sizes the pool."""
    (tmp_path / "harness.toml").write_text("[review]\nat_once = 4\n")
    assert work.early_pool(tmp_path)._max_workers == 4
    (tmp_path / "harness.toml").write_text("[check]\n")
    assert work.early_pool(tmp_path)._max_workers == 6, "unset: the default"
    (tmp_path / "harness.toml").write_text("[review]\nat_once = 0\n")
    assert work.early_pool(tmp_path)._max_workers == 6, "a bad width keeps the pool as it is"
    (tmp_path / "harness.toml").write_text('[review]\nat_once = ["x"]\n')
    assert work.early_pool(tmp_path)._max_workers == 6
    assert [r["step"] for r in journal.read() if r.get("step") == "review-pool"], "one row says why"
