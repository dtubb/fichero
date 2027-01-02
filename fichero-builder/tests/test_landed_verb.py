"""dev-workflows.tool.landed: after a READY verdict and a green check row, `builder landed <sha>` does the fifteen hand
steps as one command (push only with --push), each a journal row, and stops red with its reason. A scratch origin, an
engine repo cloned --no-checkout as in production, and a jail root under a fake sudo boundary."""
from __future__ import annotations

import shlex
import shutil
import json
import os
import subprocess
import types

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import journal, land_tool, landed, release_issues


def _g(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    for k, v in {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e",
                 "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(release_issues, "ROOT", tmp_path)  # no spec of the real checkout says what a number is about
    seed = tmp_path / "seed"
    seed.mkdir()
    _g(seed, "init", "-q", "-b", "integration")
    (seed / "f").write_text("0")
    _g(seed, "add", "f"), _g(seed, "commit", "-qm", "base")
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(seed), str(origin)], check=True)
    engine = tmp_path / "engine"
    subprocess.run(["git", "clone", "-q", "--no-checkout", str(origin), str(engine)], check=True)
    wr = tmp_path / "wr"
    (wr / "state").mkdir(parents=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(wr / "root")], check=True)
    # the candidate: one commit over integration, in the engine repo as a work ref (what `builder work` leaves)
    _g(seed, "checkout", "-qb", "lane")
    (seed / "g").write_text("1")
    _g(seed, "add", "g"), _g(seed, "commit", "-qm", "feat: g\n\nFixes #7\nPart of #6116")
    sha = _g(seed, "rev-parse", "HEAD")
    _g(engine, "fetch", "-q", str(seed), "+refs/heads/lane:refs/heads/work-n1")
    pinned_dir = tmp_path / "pinned"
    (tmp_path / "harness.toml").write_text(
        f'[check]\nengine_repo = "{engine}"\npython = "/py"\nready = ["r"]\nguard_glob = "g"\nmin_guards = 1\ncontract_guards = ["c"]\n'
        f'check_paths = ["p"]\ncontract_paths = ["c"]\npytest_config = "pyproject.toml"\n'
        f'[land]\nbranch = "integration"\nboundary = ["forbidden-token"]\npinned_dir = "{pinned_dir}"\n'
        f'[jail]\nuser = "wuser"\nworkroot = "{wr}"\ndeny_read = ["~/.ssh"]\n')
    store = tmp_path / "verdicts.json"
    ran = []

    def local(a_or_j, script):
        ran.append(script)
        return subprocess.run(["sh", "-c", f"cd {wr} && {script}"], capture_output=True, text=True)
    monkeypatch.setattr(landed, "as_worker", local)
    gh_log = tmp_path / "gh.log"
    gh = tmp_path / "gh"
    gh.write_text(f"#!/bin/sh\n[ \"$1 $2\" = \"issue view\" ] && exit 0\nprintf '%s\\n' \"$*\" >> {shlex.quote(str(gh_log))}\n")  # the checkout path may hold a space
    gh.chmod(0o755)

    def ready():
        land_tool.write_verdict(store, engine, "integration", sha)

    def green():
        journal.append("check", repo=str(engine), since=_g(engine, "rev-parse", "integration"), head=sha, ok=True, failed="")

    def go(*extra):
        return cli.main(["landed", sha, "--root", str(tmp_path), "--verdicts", str(store), "--gh", str(gh), "--state", str(tmp_path / "s"), *extra])
    return types.SimpleNamespace(tmp=tmp_path, origin=origin, engine=engine, wr=wr, sha=sha, store=store, ran=ran, ready=ready, green=green,
                                 go=go, pinned_dir=pinned_dir, gh_log=gh_log, seed=seed)


def rows():
    return [r for r in journal.read() if r["event"] == "landed"]


def test_refuses_without_a_ready_verdict(world, capsys):
    world.green()
    assert world.go() == 1
    assert "READY" in capsys.readouterr().err
    assert rows()[-1]["step"] == "verdict" and rows()[-1]["ok"] is False
    assert _g(world.origin, "rev-parse", "integration") != world.sha


def test_refuses_without_a_green_check_row(world, capsys):
    world.ready()
    journal.append("check", head=world.sha, ok=False)
    assert world.go() == 1
    assert "check" in capsys.readouterr().err and rows()[-1]["step"] == "check-row" and rows()[-1]["ok"] is False


def test_refuses_a_sha_that_is_not_a_fast_forward_of_origin(world, capsys):
    world.ready(), world.green()
    (world.seed / "h").write_text("2")
    _g(world.seed, "checkout", "-q", "integration"), _g(world.seed, "add", "h"), _g(world.seed, "commit", "-qm", "other lane")
    _g(world.seed, "push", "-q", str(world.origin), "integration")
    _g(world.engine, "fetch", "-q", "origin")
    assert world.go() == 1
    assert "fast-forward" in capsys.readouterr().err and rows()[-1]["step"] == "fast-forward" and rows()[-1]["ok"] is False


def test_the_happy_path_without_push_pins_and_refreshes_but_leaves_origin_alone(world):
    world.ready(), world.green()
    _g(world.seed, "push", "-q", str(world.origin), "lane:integration")  # the maintainer pushed by hand
    assert world.go() == 0
    assert _g(world.engine, "rev-parse", "integration") == world.sha, "the engine repo's local branch follows origin"
    assert _g(world.engine, "rev-parse", f"pinned-{world.sha[:7]}") == world.sha
    pinned = world.pinned_dir / f"pinned-{world.sha[:7]}"
    assert pinned.is_dir() and _g(pinned, "rev-parse", "HEAD") == world.sha and (pinned / "g").exists()
    assert _g(world.wr / "root", "rev-parse", "HEAD") == world.sha, "the jail root was fast-forwarded as the worker"
    assert any("git -C root fetch" in s and "--ff-only" in s for s in world.ran)
    steps = [(r["step"], r["ok"]) for r in rows()]
    assert steps[:3] == [("verdict", True), ("check-row", True), ("fast-forward", True)]
    assert ("push", True) in steps and "no --push" in next(r["detail"] for r in rows() if r["step"] == "push")
    last = rows()[-1]
    assert last["step"] == "done" and last["sha"] == world.sha and last["branch"] == "integration" and last["pushed"] is False


def test_push_pushes_the_sha_by_fast_forward_and_the_row_says_so(world):
    world.ready(), world.green()
    assert world.go("--push") == 0
    assert _g(world.origin, "rev-parse", "integration") == world.sha
    assert rows()[-1]["pushed"] is True


def test_a_second_landing_replaces_the_previous_pinned_branch_and_worktree(world):
    world.ready(), world.green()
    assert world.go("--push") == 0
    first = world.sha
    (world.seed / "i").write_text("3")
    _g(world.seed, "add", "i"), _g(world.seed, "commit", "-qm", "feat: i\n\nPart of #6116")
    second = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n2")
    land_tool.write_verdict(world.store, world.engine, "integration", second)
    journal.append("check", head=second, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    assert cli.main(["landed", second, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),
                     "--state", str(world.tmp / "s"), "--push"]) == 0
    branches = _g(world.engine, "branch", "--list", "pinned-*", "--format=%(refname:short)").split()
    # local.pin.prune-keeps-live-pins (#6589): the newest three pins stay, so the previous one is kept beside the new one
    assert sorted(branches) == sorted([f"pinned-{first[:7]}", f"pinned-{second[:7]}"])
    assert (world.pinned_dir / f"pinned-{first[:7]}").is_dir() and (world.pinned_dir / f"pinned-{second[:7]}").is_dir()


def test_a_pin_prune_keeps_the_newest_three_and_every_pin_a_live_or_queued_step_names(world, monkeypatch):
    """#6589: a landing's prune deleted pinned-<sha> dirs live worker sessions still imported from."""
    shas = []
    for i in range(6):
        (world.seed / f"p{i}").write_text(str(i))
        _g(world.seed, "add", f"p{i}"), _g(world.seed, "commit", "-qm", f"p{i}", f"--date=2026-11-0{i + 1}T00:00:00")
        env = {**os.environ, "GIT_COMMITTER_DATE": f"2026-11-0{i + 1}T00:00:00"}
        subprocess.run(["git", "-C", str(world.seed), "commit", "--amend", "-q", "--no-edit"], env=env, check=True)
        shas.append(_g(world.seed, "rev-parse", "HEAD"))
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-p")
    world.pinned_dir.mkdir(exist_ok=True)
    for s in shas[:-1]:
        landed.pin(world.engine, s, world.pinned_dir, keep_others=True)  # five older pins, all kept for now
    brief = world.tmp / "brief.txt"
    brief.write_text(f"You are a worker. Branch b (base {shas[1]}). No push.\n")
    lanes = [{"id": "l", "cursor": 0, "steps": [{"step": "s1", "state": "sent", "pinned": str(world.pinned_dir / f"pinned-{shas[0][:7]}"), "brief": ""},
                                                 {"step": "s2", "state": "queued", "brief": str(brief)},
                                                 {"step": "s3", "state": "landed", "pinned": str(world.pinned_dir / f"pinned-{shas[2][:7]}"), "brief": ""}]}]
    assert landed.pins_in_use(lanes) == {f"pinned-{shas[0][:7]}", f"pinned-{shas[1][:7]}"}
    landed.pin(world.engine, shas[5], world.pinned_dir, keep=landed.pins_in_use(lanes))
    left = set(_g(world.engine, "branch", "--list", "pinned-*", "--format=%(refname:short)").split())
    assert left == {f"pinned-{s[:7]}" for s in (shas[0], shas[1], shas[3], shas[4], shas[5])}  # in use: 0, 1; newest three: 3, 4, 5; 2 goes
    assert not (world.pinned_dir / f"pinned-{shas[2][:7]}").exists() and (world.pinned_dir / f"pinned-{shas[0][:7]}").is_dir()


def test_a_pin_prune_keeps_the_copy_a_running_train_pinned(world):
    """local.reliable.train-pin-is-in-use (#7306; train-20261203-023248 pinned its copy at 02:32:35, five landings followed and by
    02:37 the copy was gone): a running train's record names its pin, and no landing's prune removes it until the record goes."""
    shas = []
    for i in range(6):
        (world.seed / f"t{i}").write_text(str(i))
        _g(world.seed, "add", f"t{i}"), _g(world.seed, "commit", "-qm", f"t{i}")
        env = {**os.environ, "GIT_COMMITTER_DATE": f"2026-11-0{i + 1}T00:00:00"}
        subprocess.run(["git", "-C", str(world.seed), "commit", "--amend", "-q", "--no-edit"], env=env, check=True)
        shas.append(_g(world.seed, "rev-parse", "HEAD"))
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-t")
    world.pinned_dir.mkdir(exist_ok=True)
    for s in shas[:-1]:
        landed.pin(world.engine, s, world.pinned_dir, keep_others=True)
    rec = journal.STATE / "run-train-20261203-023248.json"
    rec.write_text(json.dumps({"steps": [], "candidate": "", "passed": {}, "pinned": f"pinned-{shas[0][:7]}"}))
    assert f"pinned-{shas[0][:7]}" in landed.pins_in_use([])
    landed.pin(world.engine, shas[5], world.pinned_dir)  # the landings during the train: the newest three stay, and the train's
    assert (world.pinned_dir / f"pinned-{shas[0][:7]}").is_dir(), "the running train's copy stays"
    assert not (world.pinned_dir / f"pinned-{shas[1][:7]}").exists(), "a pin nothing uses still goes"
    rec.unlink()
    landed.pin(world.engine, shas[5], world.pinned_dir)
    assert not (world.pinned_dir / f"pinned-{shas[0][:7]}").exists(), "the train's row is written: its copy goes at the next landing"


def test_scratch_worktrees_of_the_work_rows_for_that_sha_are_removed_as_the_worker(world):
    """#6204: the landing keeps a fresh worktree (a late review or revert can still use it); past the grace period the sweep
    removes it as the worker with `git worktree remove`, a patch of its uncommitted files first, the branch kept."""
    world.ready(), world.green()
    wt = world.wr / "wt-n1"
    _g(world.wr / "root", "worktree", "add", "-q", "-b", "n1", str(wt), "HEAD")
    (wt / "x").write_text("x")
    journal.append("work", name="n1", issues=[7], step="fetch", ok=True, detail=world.sha, worktree=str(wt))
    assert world.go("--push") == 0
    assert wt.is_dir(), "inside the grace period it stays"
    assert any(r["step"] == "scratch" and "grace" in r["detail"] for r in rows())
    sh = lambda script: subprocess.run(["sh", "-c", f"cd {world.wr} && {script}"], capture_output=True, text=True)  # noqa: E731
    done = landed.sweep(sh, "root", "origin/integration", 36, str(world.wr / ".removed"), set(), now=__import__("time").time() + 37 * 3600)
    assert not wt.exists() and len(done) == 1 and "removed" in done[0]
    (patch,) = (world.wr / ".removed").iterdir()
    assert "+x" in patch.read_text(), "the untracked file is in the patch"
    assert _g(world.wr / "root", "branch", "--list", "n1"), "the branch survives"


def test_the_sweep_keeps_unlanded_live_and_recently_used_worktrees_and_a_longer_grace_keeps_them_all(world):
    import time

    root = world.wr / "root"
    sh = lambda script: subprocess.run(["sh", "-c", f"cd {world.wr} && {script}"], capture_output=True, text=True)  # noqa: E731
    made = {}
    for n in ("landed", "live", "busy", "unlanded"):
        made[n] = world.wr / f"wt-{n}"
        _g(root, "worktree", "add", "-q", "-b", n, str(made[n]), "HEAD")
    (made["unlanded"] / "y").write_text("y")
    _g(made["unlanded"], "add", "y"), _g(made["unlanded"], "commit", "-qm", "not on integration")
    later = time.time() + 37 * 3600
    idx = _g(made["busy"], "rev-parse", "--path-format=absolute", "--git-path", "index")
    os.utime(idx, (later, later))  # used just now, as far as the sweep's clock is concerned
    done = landed.sweep(sh, "root", "origin/integration", 36, str(world.wr / ".removed"), {os.path.realpath(made["live"])}, now=later)
    assert [d.split(":")[0] for d in done] == [str(made["landed"])], done
    assert all(made[n].is_dir() for n in ("live", "busy", "unlanded"))
    assert landed.sweep(sh, "root", "origin/integration", 100, str(world.wr / ".removed"), set(), now=later) == [], "a longer grace keeps them"


def test_a_relative_pinned_dir_is_refused_before_anything_moves(world, capsys):
    world.ready(), world.green()
    f = world.tmp / "harness.toml"
    f.write_text(f.read_text().replace(f'pinned_dir = "{world.pinned_dir}"', 'pinned_dir = "pinned"'))
    assert world.go("--push") == 1
    assert "absolute" in capsys.readouterr().err
    assert _g(world.origin, "rev-parse", "integration") != world.sha


def test_a_red_step_stops_the_rest(world, monkeypatch, capsys):
    world.ready(), world.green()
    monkeypatch.setattr(landed, "as_worker", lambda j, s: subprocess.CompletedProcess(s, 1, "", "sudo: a password is required"))
    assert world.go("--push") == 1
    assert "password" in capsys.readouterr().err
    assert rows()[-1]["step"] == "jail-root" and rows()[-1]["ok"] is False and "done" not in [r["step"] for r in rows()]


def test_the_verdict_store_must_be_owned_and_private(world, capsys):
    world.ready(), world.green()
    os.chmod(world.store, 0o666)
    assert world.go() == 1
    assert rows()[-1]["step"] == "verdict" and rows()[-1]["ok"] is False
    assert json.loads(world.store.read_text()), "the store itself was left alone"


def test_the_cited_issues_are_closed_or_commented_through_gh(world):
    """issues.harness-closes-after-integration: one comment per cited issue naming each landed commit (sha, subject, its
    tests); Fixes/Closes close an issue the person does not see (#8090); Already built comments the proving test and labels needs-your-test."""
    world.ready(), world.green()
    (world.seed / "tests").mkdir()
    (world.seed / "tests" / "test_j.py").write_text("def test_j(): pass\n")
    _g(world.seed, "add", "tests"), _g(world.seed, "commit", "-qm", "docs: j\n\nAlready built: #9 tests/test_j.py::test_j\nPart of #6116")
    second = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n1")
    land_tool.write_verdict(world.store, world.engine, "integration", second)
    journal.append("check", head=second, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    go = lambda *x: cli.main(["landed", second, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),  # noqa: E731
                              "--state", str(world.tmp / "s"), "--push", *x])
    assert go() == 0
    calls = world.gh_log.read_text().splitlines()
    first = world.sha[:7]
    assert calls.index("label create landed") < calls.index("issue edit 9 --add-label manager-check"), "the labels are created before any issue edit adds them (#7410)"
    assert calls[0].startswith(f"issue close 7 --comment landed on integration at {second[:7]}: {first} feat: g (no test file) | Closed: commit {second[:9]}"), "#8090: an internal issue closes on landing, with the evidence (#8414)"
    assert not [c for c in calls if c.startswith("issue edit 7")]
    assert not [c for c in calls if c.startswith("issue close 6116")], "no queue lane: a Part-of issue is never closed on a guess"
    both = [c for c in calls if c.startswith("issue comment 6116 --body ")]
    assert len(both) == 1, "one comment per issue per landing, every citing commit in it"
    assert f"{first} feat: g (no test file)" in both[0] and f"{second[:7]} docs: j (tests/test_j.py)" in both[0]
    assert any(c.startswith("issue comment 9 --body already built; the test that proves it: tests/test_j.py::test_j") for c in calls)
    assert "issue edit 9 --add-label manager-check" in calls
    assert rows()[-1]["issues"] == [7, 9, 6116]


def test_issues_are_untouched_until_the_sha_is_on_origin(world):
    """Never before the commit is on origin/<branch>: without --push and without a hand push the landing stops at on-origin."""
    world.ready(), world.green()
    assert world.go() == 1
    assert not world.gh_log.exists()
    assert rows()[-1]["step"] == "on-origin" and "not on origin/integration" in rows()[-1]["detail"]


def test_the_spec_behaviour_line_a_landed_commit_names_is_proposed_ok_never_written(world):
    """A commit whose `Behaviour: <id>` trailer names a behaviour proposes that spec line [OK] with the commit's test file: one
    `spec-ok-proposed` row (lane, sha, id, tests) per line; the loop's checkout is never written (manager 2026-11-04: the flips left
    it dirty twice and refresh_live stopped following origin); a line already [OK] proposes nothing."""
    spec = world.tmp / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# X\n- `x.one` [GAP] (#7) — the thing\n  continues here.\n- `x.two` [OK] (#8) — done. Tests: `t.py`\n- `x.three` [GAP] (#9) — another\n")
    subprocess.run(["git", "init", "-q", str(world.tmp)], check=True)  # the checkout it edits: a status it cannot read refuses
    _g(world.tmp, "add", "docs"), _g(world.tmp, "commit", "-qm", "specs")
    world.ready(), world.green()
    (world.seed / "tests").mkdir()
    (world.seed / "tests" / "test_one.py").write_text("def test_one(): pass\n")
    _g(world.seed, "add", "tests"), _g(world.seed, "commit", "-qm", "feat: x.one and x.two built, see `x.three`\n\nBehaviour: x.one\nBehaviour: x.two\nFixes #7")
    second = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n1")
    land_tool.write_verdict(world.store, world.engine, "integration", second)
    journal.append("check", head=second, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    before = spec.read_text()
    assert cli.main(["landed", second, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),
                     "--state", str(world.tmp / "s"), "--push", "--lane", "lane-x"]) == 0
    text = spec.read_text()
    assert text == before and "- `x.one` [GAP] (#7)" in text, "the loop's checkout is never written"
    assert "- `x.two` [OK] (#8) — done. Tests: `t.py`\n" in text
    ok = [r for r in journal.read() if r["event"] == "spec-ok-proposed"]
    assert [(r["id"], r["tests"], r["lane"], r["sha"]) for r in ok] == [("x.one", ["tests/test_one.py"], "lane-x", second)]
    assert "- `x.three` [GAP]" in text, "an id a message only mentions in passing is not marked"
    from fichero_builder import landed
    assert [r["id"] for r in landed.unfolded_proposals(world.tmp, journal.read())] == ["x.one"], "not folded yet"
    spec.write_text(text.replace("- `x.one` [GAP]", "- `x.one` [OK]"))
    assert landed.unfolded_proposals(world.tmp, journal.read()) == [], "a batch folded it in"


def test_no_issues_skips_gh_but_the_done_row_still_names_the_issues(world):
    world.ready(), world.green()
    assert world.go("--push", "--no-issues") == 0
    assert not world.gh_log.exists() and rows()[-1]["issues"] == [7, 6116]
    assert "--no-issues" in next(r["detail"] for r in rows() if r["step"] == "issues")


def test_a_journal_landed_does_not_own_or_others_can_write_refuses_before_anything(world, monkeypatch, capsys):
    """The check row allows a push and its rows name what `scratch` removes as the worker: `builder landed` trusts this file."""
    world.ready(), world.green()
    wt = world.wr / "wt-forged"
    wt.mkdir()
    journal.append("work", name="n", issues=[7], step="fetch", ok=True, detail=world.sha, worktree=str(wt))
    jp = journal.path()
    jp.chmod(0o666)
    assert world.go("--push") == 1
    assert "REFUSED (journal)" in capsys.readouterr().err
    assert _g(world.origin, "rev-parse", "integration") != world.sha and wt.is_dir(), "nothing moved"
    jp.chmod(0o644)
    real = os.getuid()
    monkeypatch.setattr(land_tool.os, "getuid", lambda: real + 1)
    assert world.go("--push") == 1
    assert "REFUSED (journal)" in capsys.readouterr().err and _g(world.origin, "rev-parse", "integration") != world.sha


def test_a_green_row_counts_only_for_the_range_being_landed(world, capsys):
    """The ladder runs once now, so the row must be that ladder: a row over head~1..head leaves the rest of the range unchecked."""
    world.ready()
    journal.append("check", repo=str(world.engine), since=world.sha, head=world.sha, ok=True, failed="")
    assert world.go("--push") == 1
    assert "check" in capsys.readouterr().err and rows()[-1]["step"] == "check-row" and rows()[-1]["ok"] is False
    assert _g(world.origin, "rev-parse", "integration") != world.sha
    world.green()
    assert world.go("--push") == 0
    assert _g(world.origin, "rev-parse", "integration") == world.sha


def test_a_maintainer_row_lands_and_the_landing_says_it_was_one(world):
    """A person typed --maintainer and no worker can: harness batches land this way, in the open."""
    world.ready()
    journal.append("check", since=_g(world.engine, "rev-parse", "integration"), head=world.sha, ok=True, maintainer=True)
    assert world.go("--push") == 0
    assert "maintainer" in next(r["detail"] for r in rows() if r["step"] == "check-row")


def test_a_range_over_the_boundary_is_not_pushed(world, capsys):
    """Nothing on this path ran the boundary: a READY verdict and a green row pushed a token to the public repo."""
    (world.seed / "leak").write_text("forbidden-token-here\n")
    _g(world.seed, "add", "leak"), _g(world.seed, "commit", "-qm", "feat: leak\n\nPart of #7")
    head = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n1")
    land_tool.write_verdict(world.store, world.engine, "integration", head)
    journal.append("check", head=head, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    assert cli.main(["landed", head, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),
                     "--state", str(world.tmp / "s"), "--push"]) == 1
    assert "leak: pattern 0" in capsys.readouterr().err and rows()[-1]["step"] == "boundary" and rows()[-1]["ok"] is False
    assert _g(world.origin, "rev-parse", "integration") != head


def test_a_rules_file_the_land_gate_would_refuse_refuses_here_too(world, capsys):
    world.ready(), world.green()
    f = world.tmp / "harness.toml"
    f.write_text(f.read_text().replace('min_guards = 1\n', ''))
    assert world.go("--push") == 1
    assert "min_guards" in capsys.readouterr().err and _g(world.origin, "rev-parse", "integration") != world.sha


def test_a_red_step_after_the_refresh_can_be_run_again_and_finishes_the_rest(world, monkeypatch):
    """Once the local branch has moved the range is empty, so a rerun used to die on `nothing to land` and the issues were never told."""
    world.ready(), world.green()
    real = landed.as_worker
    monkeypatch.setattr(landed, "as_worker", lambda j, s: subprocess.CompletedProcess(s, 1, "", "sudo: a password is required"))
    assert world.go("--push") == 1 and rows()[-1]["step"] == "jail-root"
    assert any(c.startswith("issue close 7 ") for c in world.gh_log.read_text().splitlines()), "the push is the landing: closed before the refresh"
    monkeypatch.setattr(landed, "as_worker", real)
    assert world.go("--push") == 0
    assert rows()[-1]["step"] == "done"
    calls = world.gh_log.read_text().splitlines()
    assert sum(c.startswith("issue close 7 ") for c in calls) == 1, "the rerun finishes the rest and never closes twice"
    assert world.go("--push") == 1, "a finished landing is not run twice"


def test_without_push_an_unpushed_sha_is_refused_before_anything_moves_and_a_push_rerun_finishes(world, capsys):
    """Review of range 1: a run without --push pinned, removed scratch trees and closed issues as "landed" for a sha never pushed."""
    world.ready(), world.green()
    wt = world.wr / "wt-n1"
    wt.mkdir()
    journal.append("work", name="n1", issues=[7], step="fetch", ok=True, detail=world.sha, worktree=str(wt))
    assert world.go() == 1
    assert "not on origin" in capsys.readouterr().err and rows()[-1]["step"] == "on-origin" and rows()[-1]["ok"] is False
    assert not world.pinned_dir.exists() and wt.is_dir() and not world.gh_log.exists(), "nothing moved"
    assert "done" not in [r["step"] for r in rows()]
    assert _g(world.engine, "rev-parse", "integration") != world.sha, "the engine repo's branch stays with origin"
    assert world.go("--push") == 0, "the rerun pushes"
    assert _g(world.origin, "rev-parse", "integration") == world.sha and rows()[-1]["step"] == "done" and rows()[-1]["pushed"] is True
    assert "issue close 7 --comment landed on integration" in world.gh_log.read_text() and wt.is_dir(), "a landed worktree waits out its grace period (#6204)"


def test_a_gh_that_times_out_is_a_red_step_never_a_traceback(world, monkeypatch, capsys):
    world.ready(), world.green()
    real = subprocess.run

    def run(argv, **k):
        if argv[0] == str(world.tmp / "gh"):
            raise subprocess.TimeoutExpired(argv, 120)
        return real(argv, **k)
    monkeypatch.setattr(landed.subprocess, "run", run)
    assert world.go("--push") == 1
    assert "timed out" in capsys.readouterr().err and rows()[-1]["step"] == "issues" and rows()[-1]["ok"] is False


def test_keep_worktree_leaves_a_lanes_worktree_for_its_open_session(world):
    """The queue's worker stays open after a step, in that worktree: its landing must not remove what the fetch row names."""
    world.ready(), world.green()
    wt = world.wr / "wt-lane"
    wt.mkdir()
    journal.append("work", name="lane", issues=[7], step="fetch", ok=True, detail=world.sha, worktree=str(wt))
    assert world.go("--push", "--keep-worktree") == 0
    assert wt.is_dir() and "kept" in next(r["detail"] for r in rows() if r["step"] == "scratch")


def test_a_dirty_spec_file_it_would_edit_refuses_before_the_push_and_nothing_else_does(world, capsys):
    """Maintainer's answer: landing refuses when the spec file it would edit is dirty, nothing else. An unrelated dirty file
    or a dirty spec it would not touch goes through."""
    specs = world.tmp / "docs" / "contributor_manual" / "specs" / "h"
    specs.mkdir(parents=True)
    spec, other = specs / "x.md", specs / "y.md"
    spec.write_text("- `x.one` [GAP] (#7) — the thing\n")
    other.write_text("- `y.one` [GAP] (#8) — not named\n")
    (world.tmp / "unrelated.txt").write_text("a\n")
    subprocess.run(["git", "init", "-q", str(world.tmp)], check=True)
    _g(world.tmp, "add", "docs", "unrelated.txt"), _g(world.tmp, "commit", "-qm", "specs")
    (world.seed / "k").write_text("5")
    _g(world.seed, "add", "k"), _g(world.seed, "commit", "-qm", "feat: `x.one` built\n\nBehaviour: x.one\nFixes #7")
    head = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n1")
    land_tool.write_verdict(world.store, world.engine, "integration", head)
    journal.append("check", head=head, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    go = lambda: cli.main(["landed", head, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),  # noqa: E731
                           "--state", str(world.tmp / "s"), "--push"])
    spec.write_text("- `x.one` [GAP] (#7) — the thing, edited by hand\n")
    assert go() == 1
    assert "x.md" in capsys.readouterr().err and rows()[-1]["step"] == "spec-clean" and rows()[-1]["ok"] is False
    assert _g(world.origin, "rev-parse", "integration") != head, "refused before the push"
    _g(world.tmp, "checkout", "--", "docs/contributor_manual/specs/h/x.md")
    other.write_text("- `y.one` [GAP] (#8) — dirty, and not named\n")
    (world.tmp / "unrelated.txt").write_text("b\n")
    assert go() == 0
    assert "[OK]" not in spec.read_text() and "dirty" in other.read_text(), "proposed, never written (manager 2026-11-04)"


def test_a_fixes_line_naming_several_issues_closes_each_and_the_done_row_names_what_stayed_open(world, capsys):
    """Owner ruling: nothing is silently left. A row, not a close (no queue lane here, so a Part-of issue is never closed on a guess): an issue a landed commit cites with no Fixes line is named."""
    (world.seed / "m").write_text("6")
    _g(world.seed, "add", "m"), _g(world.seed, "commit", "-qm", "feat: m\n\nFixes #20, #21\nCloses #22 (see #30)\nPart of #23, see #31")
    head = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n1")
    land_tool.write_verdict(world.store, world.engine, "integration", head)
    journal.append("check", head=head, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    assert cli.main(["landed", head, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),
                     "--state", str(world.tmp / "s"), "--push"]) == 0
    log = world.gh_log.read_text().splitlines()
    assert [c.split()[2] for c in log if c.startswith("issue close")] == ["7", "20", "21", "22"], "#8090: each Fixes/Closes issue closes on landing"
    assert not [c for c in log if c.startswith("issue edit") and c.endswith("--add-label landed")]
    assert rows()[-1]["left_open"] == [23, 6116], "#7 has its Fixes line in the first commit; an issue only mentioned in prose is not cited"
    assert "left open: #23, #6116" in capsys.readouterr().out


def test_making_the_new_pinned_copy_waits_for_a_running_ladder(world, monkeypatch):
    """`pin` removes every other pinned worktree, which another lane's check may be reading: it takes the ladder's lock."""
    world.ready(), world.green()
    held = []
    real = landed.pin

    def probe(*a):
        with pytest.raises(BlockingIOError):
            with journal.Lock("ladder", wait=False):
                pass
        held.append(True)
        return real(*a)
    monkeypatch.setattr(landed, "pin", probe)
    assert world.go("--push") == 0 and held


def test_a_check_in_the_second_ladder_slot_keeps_the_older_pinned_copies(world, monkeypatch):
    """Speed 3: a check holding `ladder-2` reads its pinned copy as surely as one holding `ladder`."""
    world.ready(), world.green()
    kept = []
    real = landed.pin
    monkeypatch.setattr(landed, "pin", lambda *a, keep_others=False: (kept.append(keep_others), real(*a, keep_others=keep_others))[1])
    with journal.Lock("ladder-2", what="the check of b"):
        assert world.go("--push") == 0
    assert kept == [True]


def test_a_status_that_cannot_be_read_refuses_rather_than_counting_the_spec_clean(world, monkeypatch, capsys):
    """Review of range 5: a failed `git status` left the file looking clean, and the landing then edited it."""
    world.ready(), world.green()
    spec = world.tmp / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("- `x.one` [GAP] (#7) — the thing\n")
    (world.seed / "n").write_text("7")
    _g(world.seed, "add", "n"), _g(world.seed, "commit", "-qm", "feat: `x.one` built\n\nBehaviour: x.one\nFixes #7")
    head = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n1")
    land_tool.write_verdict(world.store, world.engine, "integration", head)
    journal.append("check", head=head, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    assert cli.main(["landed", head, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"), "--state", str(world.tmp / "s"), "--push"]) == 1
    assert "could not be read" in capsys.readouterr().err and rows()[-1]["step"] == "spec-clean"
    assert _g(world.origin, "rev-parse", "integration") != head


def test_without_verdicts_the_store_under_state_that_holds_the_ready_is_used(world):
    """Real use 2026-11-02: `landed` needed --verdicts though `land` had it; it defaults to the verdict stores under --state."""
    world.ready(), world.green()
    store = world.tmp / "s" / "verdicts-lane.json"
    store.write_text(world.store.read_text())
    assert cli.main(["landed", world.sha, "--root", str(world.tmp), "--gh", str(world.tmp / "gh"), "--state", str(world.tmp / "s"), "--push"]) == 0
    assert any(r["step"] == "verdict" and "verdicts-lane.json" in r["detail"] for r in rows())


def test_the_jail_root_drops_a_local_edit_the_target_already_has_and_refuses_a_real_one(world, capsys):
    """Real use 2026-11-02: the jail root's harness.toml held a hand edit, so the fast-forward aborted. An edit equal to what
    lands is dropped; any other local edit refuses, never discarded."""
    world.ready(), world.green()
    root = world.wr / "root"
    (root / "g").write_text("a different local g")  # the landing brings g = "1"
    (root / "f").write_text("an edit the landing does not touch")
    assert world.go("--push") == 1
    assert next(r for r in rows() if r["step"] == "jail-root")["ok"] is False and "g" in capsys.readouterr().err
    assert (root / "g").read_text() == "a different local g", "a real edit is never discarded"
    (root / "g").write_text("1")  # what the landing brings, already there by hand
    assert world.go("--push") == 0, "with only an edit the target has, the rerun finishes"
    assert (root / "g").read_text() == "1" and (root / "f").read_text() == "an edit the landing does not touch"


def test_the_worker_is_run_from_slash_so_sudo_never_inherits_an_unreadable_cwd(monkeypatch):
    seen = {}

    def run(argv, **k):
        seen.update(k)
        return subprocess.CompletedProcess(argv, 0, "", "")
    monkeypatch.setattr(landed.subprocess, "run", run)
    landed.as_worker(types.SimpleNamespace(sudo="sudo", user="w", workroot="/wr"), "true")
    assert seen.get("cwd") == "/"


def test_a_failed_fetch_in_the_jail_root_refuses_with_a_row_and_never_merges_a_stale_fetch_head(world):
    """Review 2026-11-02: `fetch && ...; merge` merged the FETCH_HEAD an earlier fetch left, exited 0 and said fast-forwarded."""
    world.ready(), world.green()
    root = world.wr / "root"
    _g(root, "fetch", "-q", "origin", "integration")  # a stale FETCH_HEAD: the tip before this landing
    _g(root, "remote", "set-url", "origin", str(world.tmp / "gone.git"))
    before = _g(root, "rev-parse", "HEAD")
    assert world.go("--push") == 1
    r = next(r for r in rows() if r["step"] == "jail-root")
    assert r["ok"] is False and "fast-forwarded" not in r["detail"] and "done" not in [x["step"] for x in rows()]
    assert _g(root, "rev-parse", "HEAD") == before


def test_a_sweep_whose_patch_cannot_be_written_keeps_the_tree_and_alerts(world):
    """Review 2026-11-02 (#6204): `patch; remove --force` destroyed uncommitted work when the patch failed. Now the tree goes
    only after its patch is written; a failed one keeps the tree and is an alert row."""
    import time

    root = world.wr / "root"
    wt = world.wr / "wt-lost"
    _g(root, "worktree", "add", "-q", "-b", "lost", str(wt), "HEAD")
    (wt / "precious").write_text("uncommitted work")
    removed = world.wr / "removed-is-a-file"
    removed.write_text("")  # mkdir -p fails: the patch cannot be written
    sh = lambda script: subprocess.run(["sh", "-c", f"cd {world.wr} && {script}"], capture_output=True, text=True)  # noqa: E731
    done = landed.sweep(sh, "root", "origin/integration", 36, str(removed), set(), now=time.time() + 37 * 3600)
    assert wt.is_dir() and (wt / "precious").read_text() == "uncommitted work", "the tree and its work are kept"
    assert len(done) == 1 and "kept, no patch" in done[0]
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    assert a["step"] == "sweep" and str(wt) in a["what"]


def test_a_short_sha_is_resolved_before_every_comparison(world):
    """Manager 2026-11-02: `builder landed <short sha>` refused check-row: the row holds the full head."""
    world.ready(), world.green()
    st = str(world.tmp / "s")
    assert cli.main(["landed", world.sha[:9], "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"), "--state", st, "--push"]) == 0
    assert rows()[-1]["step"] == "done" and rows()[-1]["sha"] == world.sha
    assert cli.main(["landed", "nonesuch", "--root", str(world.tmp), "--state", st]) == 1
    assert rows()[-1]["step"] == "sha" and rows()[-1]["ok"] is False


def test_a_check_and_review_over_origin_land_while_the_local_land_branch_lags(world):
    """Manager 2026-11-02: the engine repo's local integration lagged origin; the check and review over origin/integration
    are the same batch, so landed accepts a verdict and a check row over either base. The candidate here descends from origin's
    NEW tip, and its verdict and check row exist ONLY over that tip: without the two-base rule `landed` refuses at the verdict."""
    _g(world.seed, "checkout", "-q", "integration")
    _g(world.seed, "commit", "-q", "--allow-empty", "-m", "a landing by hand")
    _g(world.seed, "push", "-q", str(world.origin), "HEAD:integration")  # origin moved; the engine's local integration did not
    (world.seed / "g2").write_text("2")
    _g(world.seed, "add", "g2"), _g(world.seed, "commit", "-qm", "feat: g2\n\nFixes #7\nPart of #6116")
    sha2 = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+HEAD:refs/heads/work-n1")
    _g(world.engine, "fetch", "-q", "origin")
    tip = _g(world.engine, "rev-parse", "refs/remotes/origin/integration")
    assert _g(world.engine, "rev-parse", "integration") != tip and _g(world.engine, "merge-base", "--is-ancestor", tip, sha2) == ""
    land_tool.write_verdict(world.store, world.engine, tip, sha2)
    journal.append("check", repo=str(world.engine), since=tip, head=sha2, ok=True, failed="")
    rc = cli.main(["landed", sha2, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"), "--state", str(world.tmp / "s")])
    steps = [(r["step"], r["ok"]) for r in rows()]
    assert steps[:2] == [("verdict", True), ("check-row", True)], steps
    assert steps[2][0] != "check-row", steps  # past both gates: the next step is the land itself (it needs --push to go on)
    assert rc in (0, 1)


def test_a_train_cleared_sha_lands_merged_onto_a_moved_origin_with_no_verdict_or_check_row_and_a_conflict_refuses(world, capsys):
    """train-20261126-181343: the train's green is the verdict and the check. origin moved since the candidate: the head is merged
    onto it, pushed; no READY verdict and no check row are asked for. A train row that does not land the step refuses."""
    seed, origin = world.seed, world.origin
    _g(seed, "checkout", "-q", "integration")
    (seed / "h").write_text("moved")
    _g(seed, "add", "h"), _g(seed, "commit", "-qm", "another step landed first")
    _g(seed, "push", "-q", str(origin), "integration")
    assert world.go("--push", "--train", "train-1", "--train-step", "n1/1") == 1 and "no train row train-1" in capsys.readouterr().err
    # the clearance is for one sha: another cleanly merging sha of the same step is not in the candidate and lands nothing (#8740)
    _g(seed, "checkout", "-q", "-b", "other", "integration~1")
    (seed / "z").write_text("z")
    _g(seed, "add", "z"), _g(seed, "commit", "-qm", "feat: unrelated")
    other = _g(seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(seed), "+refs/heads/other:refs/heads/work-other")
    journal.append("train", id="train-1", candidate=world.sha, result="green", landed=["n1/1"], steps=["n1/1"])
    before = _g(origin, "rev-parse", "integration")
    rc = cli.main(["landed", other, "--root", str(world.tmp), "--gh", "true", "--state", str(world.tmp / "s"), "--push", "--train", "train-1", "--train-step", "n1/1"])
    assert rc == 1 and "was not cleared by train-1" in capsys.readouterr().err and _g(origin, "rev-parse", "integration") == before
    assert world.go("--push", "--train", "train-1", "--train-step", "n1/1") == 0, capsys.readouterr().err
    tip = _g(origin, "rev-parse", "integration")
    assert _g(origin, "rev-list", "--parents", "-n1", tip).count(" ") == 2, "a merge commit"
    assert _g(origin, "merge-base", "--is-ancestor", world.sha, tip) == "" and _g(origin, "show", f"{tip}:h") == "moved"
    assert not [r for r in rows() if r["step"] in ("verdict", "check-row")], "the train is the verdict and the check"
    # a later cleared head that conflicts with what landed refuses with the marker the queue sends back on
    _g(seed, "checkout", "-q", "-b", "lane2", world.sha + "^")
    (seed / "h").write_text("other")
    _g(seed, "add", "h"), _g(seed, "commit", "-qm", "feat: h")
    sha2 = _g(seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(seed), "+refs/heads/lane2:refs/heads/work-n2")
    journal.append("train", id="train-2", candidate=sha2, result="green", landed=["n2/1"], steps=["n2/1"])
    rc = cli.main(["landed", sha2, "--root", str(world.tmp), "--gh", "true", "--state", str(world.tmp / "s"), "--push", "--train", "train-2", "--train-step", "n2/1"])
    assert rc == 1 and "TRAIN MERGE CONFLICT\n" in capsys.readouterr().err and _g(origin, "rev-parse", "integration") == tip


def test_a_train_landing_cites_only_its_own_commits_never_a_step_that_landed_before_it(world, capsys):
    """#7186: a train merges a step onto origin as it is now; the range whose issues are commented is tip..merge. The step's old
    fork point would take in every step landed since, and post their issue comments again at each landing."""
    seed = world.seed
    _g(seed, "checkout", "-q", "integration")
    (seed / "h").write_text("moved")
    _g(seed, "add", "h"), _g(seed, "commit", "-qm", "feat: landed first\n\nPart of #4242")
    _g(seed, "push", "-q", str(world.origin), "integration")
    journal.append("train", id="train-1", candidate=world.sha, result="green", landed=["n1/1"], steps=["n1/1"])
    assert world.go("--push", "--train", "train-1", "--train-step", "n1/1") == 0, capsys.readouterr().err
    calls = world.gh_log.read_text()
    assert "issue close 7 --comment landed on integration" in calls and "(train train-1)" in calls and "issue comment 6116 " in calls, calls
    assert "4242" not in calls, "a step that landed before this one is never cited again"


def test_cleared_steps_land_the_trains_own_merges_so_a_re_baked_identity_conflict_never_sends_one_back(world, capsys):
    """The train re-baked the generated identity in its merge of the second step (both regenerated it); landing each cleared step
    onto origin as the train left it takes the train's own merge commit, never a new merge that would conflict on that file again."""
    from fichero_builder import train
    seed, engine = world.seed, world.engine
    heads = []
    for n in ("1", "2"):
        _g(seed, "checkout", "-q", "-b", f"s{n}", _g(seed, "rev-parse", "integration"))
        (seed / "f").write_text(n), (seed / f"x{n}").write_text(n)
        _g(seed, "add", "."), _g(seed, "commit", "-qm", f"feat: s{n}")
        heads.append(_g(seed, "rev-parse", "HEAD"))
        _g(engine, "fetch", "-q", str(seed), f"+refs/heads/s{n}:refs/heads/work-s{n}")
    _g(engine, "fetch", "-q", "origin")
    cand, bad = train.git_merge(str(engine), "refs/remotes/origin/integration", heads, "refs/train/train-9-1", ("f",), lambda m: {"f": "12"}, "train-9")
    assert bad == {}
    journal.append("train", id="train-9", candidate=cand, result="green", landed=["l/1", "l/2"], steps=["l/1", "l/2"])
    for n, h in zip(("1", "2"), heads):
        rc = cli.main(["landed", h, "--root", str(world.tmp), "--gh", "true", "--state", str(world.tmp / "s"), "--push", "--train", "train-9", "--train-step", f"l/{n}"])
        assert rc == 0, capsys.readouterr().err
    assert _g(world.origin, "rev-parse", "integration") == cand and _g(world.origin, "show", "integration:f") == "12"


def test_the_done_row_counts_the_code_commits_it_landed_and_not_a_docs_only_one(world):
    """local.speed.history-shows-phases-and-runners: the landed row's `code_commits` counts the commits of its range that change a
    file outside docs/; a docs- or spec-only commit and a merge are not code."""
    (world.seed / "docs").mkdir()
    (world.seed / "docs" / "spec.md").write_text("- `x` [OK]\n")
    _g(world.seed, "add", "docs"), _g(world.seed, "commit", "-qm", "docs(spec): x is built")
    (world.seed / "h").write_text("2")
    _g(world.seed, "add", "h"), _g(world.seed, "commit", "-qm", "feat: h")
    head = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n1")
    land_tool.write_verdict(world.store, world.engine, "integration", head)
    journal.append("check", head=head, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    assert cli.main(["landed", head, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),
                     "--state", str(world.tmp / "s"), "--push"]) == 0
    assert rows()[-1]["code_commits"] == 2, "g and h are code; the docs/spec commit is not"


def _land_new_commit_over_a_lagging_local_branch(world, message):
    """origin's branch holds an old commit citing #50 that the engine repo's local branch has not taken; a new commit over it cites #51."""
    seed = world.seed
    _g(seed, "checkout", "-q", "integration")
    (seed / "old").write_text("old")
    _g(seed, "add", "old"), _g(seed, "commit", "-qm", "feat: old\n\nPart of #50")
    old = _g(seed, "rev-parse", "HEAD")
    _g(seed, "push", "-q", str(world.origin), "integration")
    (seed / "new").write_text("new")
    _g(seed, "add", "new"), _g(seed, "commit", "-qm", message)
    sha = _g(seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(seed), "+HEAD:refs/heads/work-n2")
    _g(world.engine, "fetch", "-q", "origin")
    tip = _g(world.engine, "rev-parse", "refs/remotes/origin/integration")
    assert tip == old and _g(world.engine, "rev-parse", "integration") != tip, "the local branch lags origin"
    land_tool.write_verdict(world.store, world.engine, tip, sha)
    journal.append("check", repo=str(world.engine), since=tip, head=sha, ok=True, failed="")
    return sha, old


def test_a_local_branch_behind_origin_does_not_recite_a_commit_that_landed_long_ago(world):
    """#7186: the range was the local branch's merge-base, so every landing re-commented the commits origin had and the local branch lacked."""
    sha, old = _land_new_commit_over_a_lagging_local_branch(world, "feat: new\n\nPart of #51")
    assert cli.main(["landed", sha, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),
                     "--state", str(world.tmp / "s"), "--push"]) == 0
    calls = world.gh_log.read_text().splitlines()
    assert [c.split()[2] for c in calls if c.startswith("issue comment")] == ["51"], calls
    assert old[:7] not in world.gh_log.read_text()


def test_an_issue_whose_comments_already_name_the_commit_is_not_commented_again(world):
    """#7186: the same commit was cited 8 times; a landing posts nothing for a commit an earlier comment on the issue names."""
    sha, _old = _land_new_commit_over_a_lagging_local_branch(world, "feat: new\n\nPart of #51")
    gh = world.tmp / "gh-seen"
    gh.write_text(f"#!/bin/sh\nif [ \"$1 $2\" = \"issue view\" ]; then echo 'landed on integration at abc1234: {sha[:7]} feat: new'; exit 0; fi\n"
                  f"printf '%s\\n' \"$*\" >> {shlex.quote(str(world.gh_log))}\n")
    gh.chmod(0o755)
    assert cli.main(["landed", sha, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(gh), "--state", str(world.tmp / "s"), "--push"]) == 0
    assert not world.gh_log.exists(), "nothing posted"


def test_a_part_of_issue_with_no_later_step_closes_on_landing_with_the_train_in_the_comment():
    cited = [{"kind": "part of", "number": 5, "rest": "", "commit": {"sha": "abcdef1", "subject": "x", "tests": [], "files": []}}]
    owed = ({5, 6}, set(), False)
    closes, extra = landed.closes_on_landing(cited, owed, [cited[0]["commit"]])
    assert closes == {5} and [e["number"] for e in extra] == [6], "#9192: an owed issue no commit cites stays open (a joined part 2), listed and commented"
    other = [{"kind": "fixes", "number": 9, "rest": "", "commit": cited[0]["commit"]}]
    closes, _ = landed.closes_on_landing(other, owed, [])
    assert closes == {5, 6, 9}, "a commit citing only an unrelated issue holds back none of the step's issues"
    closes, extra = landed.closes_on_landing([], owed, [])
    assert closes == {5, 6}, "no commit cites any issue: the step's issues close as before"
    closes, _ = landed.closes_on_landing(cited, ({6}, set(), False), [])
    assert closes == {5, 6}, "a sole step issue closes though a commit cites another"
    closes, _ = landed.closes_on_landing(cited, ({5}, {5}, False), [])
    assert closes == set(), "a later step is queued for #5"
    closes, _ = landed.closes_on_landing(cited, ({5}, set(), True), [])
    assert closes == set(), "part 1 of 2 closes nothing"
    closes, _ = landed.closes_on_landing(cited, None, [])
    assert closes == set(), "no queue view: a Part-of line is never closed on a guess"


def test_fixes_of_a_held_issue_does_not_close_it():
    """#8749: a part citing `Fixes #N` where #N is held for a later part (or step) stays open; an unheld Fixes still closes."""
    c = {"sha": "abcdef1234", "subject": "fix: x", "tests": [], "files": [], "message": ""}
    cited = [{"kind": "fixes", "number": n, "rest": "", "commit": c} for n in (5, 6)]
    closes, _ = landed.closes_on_landing(cited, ({5, 6}, {5}, False), [c])
    assert closes == {6}, "#5 is held for a later part: its Fixes line does not close it"
    closes, _ = landed.closes_on_landing(cited, ({5, 6}, {5, 6}, True), [c])
    assert closes == set()
    closes, _ = landed.closes_on_landing(cited, None, [c])
    assert closes == {5, 6}, "no queue view: the Fixes lines close as before"


def test_the_person_sees_it_gets_the_label_and_stays_open_and_a_train_id_names_the_close(tmp_path, monkeypatch):
    monkeypatch.setattr(release_issues, "ROOT", tmp_path)
    gh = tmp_path / "ghv"
    log = tmp_path / "ghv.log"
    gh.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {log}\n[ \"$1 $2\" = \"issue view\" ] && [ \"$3\" = 7 ] && echo from-user\nexit 0\n")
    gh.chmod(0o755)
    c = {"sha": "abcdef1234", "subject": "fix: x", "tests": ["t.py"], "files": ["a.py"], "message": ""}
    cited = [{"kind": "fixes", "number": n, "rest": "", "commit": c} for n in (7, 8)]
    assert landed.visible_issues(str(gh), [7, 8], ["a.py"]) == {7}
    done = landed.update_issues(str(gh), cited, "integration", "abcdef1234", {7, 8}, {7}, "t-1")
    calls = log.read_text().splitlines()
    assert "issue edit 7 --add-label manager-check" in calls and not [x for x in calls if x.startswith(("issue close 7", "issue comment 7"))], \
        "#8414 (manager ruling 2026-12-23): visible work gets manager-check, no comment and no close"
    assert any(x.startswith("issue close 8 --comment landed on integration at abcdef1 (train t-1): abcdef1") for x in calls), done
    assert landed.visible_issues(str(gh), [8], ["App/View.swift"]) == {8}, "a Swift change is something the person sees"


def test_a_landing_that_leaves_an_owed_issue_open_with_no_step_queued_is_a_row_and_an_alert(world):
    world.ready(), world.green()
    assert world.go("--push") == 0
    row = [r for r in journal.read() if r["event"] == "left-open"]
    assert row and row[0]["issues"] == [6116], "#6116 is cited only by Part of and no queue lane is known"
    assert any(r["event"] == "alert" and "#6116" in r["what"] for r in journal.read())


def test_a_landing_does_not_close_the_issues_of_the_parts_the_worker_left_and_reads_the_step_it_lands_not_the_cursors(tmp_path, monkeypatch):
    """#8091 review: PART 2 left owns #22; the landing of step s1 (cursor on another step) must not close #22, and #21 (part 1) closes."""
    brief = tmp_path / "brief.txt"
    brief.write_text("## PART 1 (#21)\nFix it.\n\n## PART 2 (#22)\nFix it.\n")
    other = tmp_path / "other.txt"
    other.write_text("x\n")

    def step(name, b, issues, **kw):
        return {"step": name, "brief": str(b), "issues": issues, "state": "sent", **kw}
    lane = {"id": "L", "cursor": 0, "steps": [step("cur", other, [99]), step("s1", brief, [21, 22], left=[{"part": 2, "why": "no time"}])]}
    from fichero_builder import queue
    monkeypatch.setattr(queue, "load", lambda: [lane])
    owed, held, partial = landed.queue_view("L", "L/s1")
    assert owed == {21, 22} and 22 in held and 21 not in held and not partial, "the left part's issue is held"
    assert landed.closes_on_landing([], (owed, held, partial), [])[0] == {21}, "#22 is not closed, #21 is"
    assert landed.queue_view("L", "")[0] == {99}, "without a step key the cursor step is read"
    argv = queue.landed_argv(tmp_path, "L", "abc", False, "s1")
    assert argv[argv.index("--step") + 1] == "L/s1"


def test_a_push_that_errors_but_went_through_is_landed_and_one_that_did_not_is_refused(world, monkeypatch, capsys):
    """12-18 15:55: "RPC failed; curl 16 Error in the HTTP2 framing layer", yet origin had the sha: the landing refused a landed step."""
    world.ready(), world.green()
    real = landed._git

    def flaky(repo, *a):
        r = real(repo, *a)
        return subprocess.CompletedProcess(r.args, 1, "", "error: RPC failed; curl 16 Error in the HTTP2 framing layer") if a[:1] == ("push",) else r
    monkeypatch.setattr(landed, "_git", flaky)
    assert world.go("--push") == 0
    assert _g(world.origin, "rev-parse", "integration") == world.sha and rows()[-1]["pushed"] is True
    assert "the push errored, but origin has it" in next(r["detail"] for r in rows() if r["step"] == "push")


def test_a_push_that_errors_and_did_not_go_through_is_still_refused(world, monkeypatch, capsys):
    world.ready(), world.green()
    real = landed._git
    monkeypatch.setattr(landed, "_git", lambda repo, *a: subprocess.CompletedProcess(a, 1, "", "error: RPC failed") if a[:1] == ("push",) else real(repo, *a))
    assert world.go("--push") == 1
    assert "RPC failed" in capsys.readouterr().err and rows()[-1]["step"] == "push" and rows()[-1]["ok"] is False
    assert _g(world.origin, "rev-parse", "integration") != world.sha


def test_the_worker_script_and_every_jailed_argv_write_no_bytecode(monkeypatch, tmp_path):
    """#8032: a __pycache__ the worker leaves in a pinned tree blocks the owner's removal of it."""
    from fichero_builder.jail import Jail
    jailed = Jail(user="u", workroot=str(tmp_path)).argv(["true"], env={})
    seen = {}
    monkeypatch.setattr(landed.subprocess, "run", lambda argv, **k: seen.setdefault("argv", argv) and subprocess.CompletedProcess(argv, 0, "", ""))
    landed.as_worker(types.SimpleNamespace(sudo="sudo", user="w", workroot="/wr"), "true")
    assert "PYTHONDONTWRITEBYTECODE=1" in seen["argv"][-1]
    assert "PYTHONDONTWRITEBYTECODE=1" in jailed


def test_a_pinned_tree_removal_that_fails_names_the_files_another_user_owns(monkeypatch, tmp_path):
    """#8032: the red says which files block the removal, not only that git failed."""
    tree = tmp_path / "pinned-aaaaaaa"
    (tree / "__pycache__").mkdir(parents=True)
    (tree / "__pycache__" / "x.pyc").write_text("")
    monkeypatch.setattr(landed.os, "getuid", lambda: os.lstat(tree).st_uid + 1)  # every file now looks foreign
    monkeypatch.setattr(landed, "_git", lambda repo, *a: subprocess.CompletedProcess(a, 1, "", "Directory not empty"))
    with pytest.raises(landed.Red) as e:
        landed._remove_worktree(tmp_path, str(tree))
    assert "owned by another user" in str(e.value) and "x.pyc" in str(e.value)


def test_pinned_script_runs_pass_dash_B():
    """#8032: the worker's hook command and the builder's runs of pinned scripts write no bytecode."""
    from fichero_builder import start_tool
    from pathlib import Path
    scripts_dir = Path(start_tool.__file__).parent / "scripts"
    for name in ("harness_policy_hook.py", "harness_handoff_hook.py", "harness_start.py"):  # the hooks keep their script second in argv, so they set it themselves
        assert "sys.dont_write_bytecode = True" in (scripts_dir / name).read_text()


def test_an_older_pinned_copy_that_cannot_be_removed_is_a_warning_not_a_refusal(monkeypatch, tmp_path, capsys):
    """#8212: the push already reached origin; a __pycache__ the owner cannot delete must not end the landing REFUSED (pinned)."""
    monkeypatch.setattr(landed, "pinned_worktrees", lambda repo: {"pinned-old": str(tmp_path / "pinned-old")})
    monkeypatch.setattr(landed, "pins_in_use", lambda: set())
    monkeypatch.setattr(landed, "_newest_pins", lambda repo, n: [])
    calls = []

    def fake_git(repo, *a):
        calls.append(a)
        if a[:2] == ("worktree", "remove"):
            return subprocess.CompletedProcess(a, 1, "", "cannot remove: Permission denied")
        return subprocess.CompletedProcess(a, 0, "pinned-old\n" if a[0] == "branch" and "--list" in a else "", "")
    monkeypatch.setattr(landed, "_git", fake_git)
    monkeypatch.setattr(landed, "_remove_worktree", lambda repo, path: landed._ok(fake_git(repo, "worktree", "remove", path), "worktree remove"))
    landed.pin(tmp_path, "a" * 40, tmp_path / "pins")
    assert "older pinned copy pinned-old not removed" in capsys.readouterr().err
    assert not any(a[:2] == ("branch", "-D") for a in calls)


def test_a_needs_your_test_issue_is_held_by_the_landing(world):
    """#8414: needs-your-test has absolute precedence: a Fixes line neither closes nor comments an issue carrying it."""
    gh = world.tmp / "gh"
    gh.write_text(f"#!/bin/sh\n[ \"$1 $2\" = \"issue view\" ] && {{ case \"$*\" in *labels*) echo needs-your-test;; esac; exit 0; }}\nprintf '%s\\n' \"$*\" >> {shlex.quote(str(world.gh_log))}\n")
    world.ready(), world.green()
    assert world.go("--push") == 0
    calls = world.gh_log.read_text().splitlines() if world.gh_log.exists() else []
    assert not [c for c in calls if c.startswith(("issue close 7", "issue comment 7"))]
    assert any("#7 held: needs-your-test" in r.get("detail", "") for r in rows())


def test_the_trailer_matcher_flips_bold_tags_and_broken_lines(tmp_path):
    spec = tmp_path / "docs" / "contributor_manual" / "specs" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("- `a.one` **[GAP]** (#1) — x\n- `a.two` [BROKEN] (#2) — y\n")
    msg = "feat\n\nBehaviour: a.one\nBehaviour: a.two\n"
    got = landed.mark_specs_ok(tmp_path, [{"message": msg, "tests": ["test_a.py"]}])
    assert sorted(c["id"] for c in got) == ["a.one", "a.two"]
    assert "`a.one` **[OK]**" in spec.read_text() and "`a.two` [OK]" in spec.read_text()


def _ghv(tmp_path, labels: dict):
    """A gh whose `issue view N ... labels` prints labels[N] and that logs every other call."""
    gh, log = tmp_path / "ghv", tmp_path / "ghv.log"
    cases = "".join(f"{n}) case \"$*\" in *labels*) echo {v};; esac;; " for n, v in labels.items())
    gh.write_text(f"#!/bin/sh\n[ \"$1 $2\" = \"issue view\" ] && {{ case \"$3\" in {cases}esac; exit 0; }}\nprintf '%s\\n' \"$*\" >> {log}\n")
    gh.chmod(0o755)
    return str(gh), log


def test_a_needs_your_test_issue_gets_no_comment_from_a_part_of_or_an_already_built_line(tmp_path):
    """#8414 review: the landing's progress and already-built comments also hold a needs-your-test issue: no comment, no label."""
    gh, log = _ghv(tmp_path, {5: "needs-your-test", 9: "needs-your-test"})
    c = {"sha": "abcdef1234", "subject": "fix: x", "tests": ["t.py"], "files": ["a.py"], "message": ""}
    cited = [{"kind": "part of", "number": 5, "rest": "", "commit": c}, {"kind": "already built", "number": 9, "rest": "t.py::t", "commit": c}]
    done = landed.update_issues(gh, cited, "integration", "abcdef1234", set(), set(), "t-1", root=tmp_path)
    assert not log.exists() or not log.read_text().strip(), log.read_text()
    assert all("held" in d for d in done), done


def test_the_landing_closes_from_the_owning_bullets_status_when_a_bullet_owns_the_issue(tmp_path):
    """#8414 (manager ruling 2026-12-23): a Fixes line closes an issue no bullet owns; when bullets own it, every one must be
    [OK]/[BUILT] (a `Behaviour:` trailer's flip counts for that landing); one with a [GAP] bullet gets one comment and stays open."""
    spec = tmp_path / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# X\n- `x.one` [GAP] (#7) — a\n- `x.two` [OK] (#8) — b\n- `x.three` **[GAP]** (#11) — c\n")
    gh, log = _ghv(tmp_path, {})
    c = {"sha": "abcdef1234", "subject": "fix: x", "tests": ["t.py"], "files": ["a.py"], "message": "fix: x\n\nBehaviour: x.three\n"}
    cited = [{"kind": "fixes", "number": n, "rest": "", "commit": c} for n in (7, 8, 10, 11)]
    landed.update_issues(gh, cited, "integration", "abcdef1234", {7, 8, 10, 11}, set(), "t-1", root=tmp_path)
    calls = log.read_text().splitlines()
    closed = {x.split()[2] for x in calls if x.startswith("issue close")}
    assert closed == {"8", "10", "11"}, calls
    assert any(x.startswith("issue comment 7 ") and "x.one is [GAP]" in x for x in calls)
    assert any(x.startswith("issue close 8 ") and "behaviour x.two" in x for x in calls)



def test_a_sweep_alert_id_is_new_even_when_old_alerts_are_past_the_row_cap(world, monkeypatch):
    """#8550: the id was a count of journal rows; with the cap in force it fell back and repeated an old id."""
    import time

    monkeypatch.setattr(journal, "ROWS_CAP", 20)
    monkeypatch.setattr(journal, "KEY_CAP", 20)
    journal._CACHED.clear()
    journal.append("alert", id="land-sweep-7", lane="land", step="sweep", what="old", evidence="", actions=[])
    for i in range(60):
        journal.append("check", state=f"x{i}")
    root = world.wr / "root"
    wt = world.wr / "wt-lost2"
    _g(root, "worktree", "add", "-q", "-b", "lost2", str(wt), "HEAD")
    (wt / "precious").write_text("work")
    removed = world.wr / "removed-is-a-file"
    removed.write_text("")
    sh = lambda script: subprocess.run(["sh", "-c", f"cd {world.wr} && {script}"], capture_output=True, text=True)  # noqa: E731
    landed.sweep(sh, "root", "origin/integration", 36, str(removed), set(), now=time.time() + 37 * 3600)
    ids = [r["id"] for r in journal.read() if r["event"] == "alert"]
    assert ids == ["land-sweep-7", "land-sweep-8"], ids


def test_a_pin_prune_keeps_the_pin_a_lanes_session_runs_from_when_its_steps_carry_no_pinned(world):
    """#8488: a lane's `session_pin` (a live session's hooks point there) is not removed while the lane has a step not finished (`landed.session_pin_live`), even with no step `pinned`."""
    shas = []
    for i in range(6):
        (world.seed / f"s{i}").write_text(str(i))
        _g(world.seed, "add", f"s{i}")
        env = {**os.environ, "GIT_COMMITTER_DATE": f"2026-11-0{i + 1}T00:00:00"}
        subprocess.run(["git", "-C", str(world.seed), "commit", "-qm", f"s{i}"], env=env, check=True)
        shas.append(_g(world.seed, "rev-parse", "HEAD"))
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-s")
    world.pinned_dir.mkdir(exist_ok=True)
    for s in shas[:-1]:
        landed.pin(world.engine, s, world.pinned_dir, keep_others=True)
    lanes = [{"id": "l", "cursor": 0, "session_pin": str(world.pinned_dir / f"pinned-{shas[0][:7]}"),
              "steps": [{"step": "s1", "state": "sent", "brief": ""}]},
             {"id": "m", "cursor": 1, "session_pin": str(world.pinned_dir / f"pinned-{shas[1][:7]}"),
              "steps": [{"step": "a", "state": "landed", "brief": ""}, {"step": "b", "state": "queued", "brief": ""}]}]
    landed.pin(world.engine, shas[-1], world.pinned_dir, keep=landed.pins_in_use(lanes))
    left = {p.name for p in world.pinned_dir.glob("pinned-*")}
    assert {f"pinned-{shas[0][:7]}", f"pinned-{shas[1][:7]}"} <= left, left
    assert f"pinned-{shas[2][:7]}" not in left, left  # an older pin no session or step names is pruned


def test_a_pin_prune_removes_the_session_pin_of_a_lane_whose_steps_all_finished(world):
    """#8591: a lane whose steps all landed, parked or dropped holds no copy; one with a step left still does."""
    shas = []
    for i in range(6):
        (world.seed / f"f{i}").write_text(str(i))
        _g(world.seed, "add", f"f{i}")
        env = {**os.environ, "GIT_COMMITTER_DATE": f"2026-11-0{i + 1}T00:00:00"}
        subprocess.run(["git", "-C", str(world.seed), "commit", "-qm", f"f{i}"], env=env, check=True)
        shas.append(_g(world.seed, "rev-parse", "HEAD"))
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-f")
    world.pinned_dir.mkdir(exist_ok=True)
    for s in shas[:-1]:
        landed.pin(world.engine, s, world.pinned_dir, keep_others=True)
    lanes = [{"id": "d", "cursor": 1, "session_pin": str(world.pinned_dir / f"pinned-{shas[0][:7]}"), "steps": [{"step": "a", "state": "dropped", "brief": ""}]},
             {"id": "m", "cursor": 0, "session_pin": str(world.pinned_dir / f"pinned-{shas[1][:7]}"), "steps": [{"step": "b", "state": "queued", "brief": ""}]}]
    landed.pin(world.engine, shas[-1], world.pinned_dir, keep=landed.pins_in_use(lanes))
    left = {p.name for p in world.pinned_dir.glob("pinned-*")}
    assert f"pinned-{shas[1][:7]}" in left and f"pinned-{shas[0][:7]}" not in left, left


def _behaviour_world(tmp_path, spec_text, said=""):
    spec = tmp_path / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text(spec_text)
    gh, log = tmp_path / "ghb", tmp_path / "ghb.log"
    gh.write_text(f"#!/bin/sh\n[ \"$1 $2\" = \"issue view\" ] && {{ case \"$*\" in *comments*) printf '%s' {shlex.quote(said)};; esac; exit 0; }}\nprintf '%s\\n' \"$*\" >> {log}\n")
    gh.chmod(0o755)
    return str(gh), log


def _commit(sha, msg):
    return {"sha": sha, "subject": "fix: x", "tests": ["t.py"], "files": ["a.py"], "message": msg}


def test_a_behaviour_trailer_that_completes_a_step_issues_last_bullet_closes_it_though_no_commit_cites_it(tmp_path):
    """#8622: the commit cites only an older sub-issue (#5); the step issue #7 owns x.one and x.two, and the trailer finishes x.one."""
    gh, log = _behaviour_world(tmp_path, "# X\n- `x.one` [GAP] (#7) — a\n- `x.two` [OK] (#7) — b\n")
    c = _commit("abcdef1234", "fix: x (#5)\n\nPart of #5\nBehaviour: x.one\n")
    cited = [{"kind": "part of", "number": 5, "rest": "", "commit": c}]
    extra = [e for e in landed.behaviour_issues(tmp_path, [c]) if e["number"] not in {5}]
    assert [e["number"] for e in extra] == [7]
    done = landed.update_issues(gh, cited + extra, "integration", "abcdef1234", {7}, set(), "t-1", root=tmp_path)
    assert any(x.startswith("issue close 7 ") and "behaviour x.one, x.two" in x for x in log.read_text().splitlines())
    assert "#7 closed: landed on integration at abcdef1 (train t-1)" in done


def test_a_partly_done_step_issue_gets_one_remaining_comment_not_one_per_train(tmp_path):
    spec = "# X\n- `x.one` [GAP] (#7) — a\n- `x.two` [GAP] (#7) — b\n"
    gh, log = _behaviour_world(tmp_path, spec)
    c = _commit("abcdef1234", "fix: x\n\nBehaviour: x.one\n")
    landed.update_issues(gh, landed.behaviour_issues(tmp_path, [c]), "integration", "abcdef1234", {7}, set(), "t-1", root=tmp_path)
    first = [x for x in log.read_text().splitlines() if x.startswith("issue comment 7 ")]
    assert len(first) == 1 and "x.two is [GAP]" in first[0] and "issue close" not in log.read_text()
    said = first[0]  # the second train's view of the issue already carries that comment
    gh2, log2 = _behaviour_world(tmp_path / "again", spec, said=said)
    c2 = _commit("1234567890", "fix: y\n\nBehaviour: x.one\n")
    done = landed.update_issues(gh2, landed.behaviour_issues(tmp_path / "again", [c2]), "integration", "1234567890", {7}, set(), "t-2", root=tmp_path / "again")
    assert not log2.exists() and "#7 held" in done[0]


def test_a_behaviour_trailer_never_closes_a_needs_your_test_issue(tmp_path):
    gh, log = _ghv(tmp_path, {7: "needs-your-test"})
    spec = tmp_path / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# X\n- `x.one` [GAP] (#7) — a\n")
    c = _commit("abcdef1234", "fix: x\n\nBehaviour: x.one\n")
    done = landed.update_issues(gh, landed.behaviour_issues(tmp_path, [c]), "integration", "abcdef1234", {7}, set(), "t-1", root=tmp_path)
    assert not log.exists() or not log.read_text().strip()
    assert "#7 held: needs-your-test" in done[0]


def test_the_landing_route_closes_a_step_issue_no_commit_cites_when_a_trailer_finishes_its_bullet(world):
    """#8622 through `builder landed`: the commit cites only #6116; the trailer flips x.one, the last bullet #9 owns: #9 closes, one row says so."""
    spec = world.tmp / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("- `x.one` [GAP] (#9) — the thing\n")
    subprocess.run(["git", "init", "-q", str(world.tmp)], check=True)
    _g(world.tmp, "add", "docs"), _g(world.tmp, "commit", "-qm", "specs")
    (world.seed / "k").write_text("5")
    _g(world.seed, "add", "k"), _g(world.seed, "commit", "-qm", "feat: x.one built\n\nPart of #6116\nBehaviour: x.one")
    head = _g(world.seed, "rev-parse", "HEAD")
    _g(world.engine, "fetch", "-q", str(world.seed), "+refs/heads/lane:refs/heads/work-n1")
    land_tool.write_verdict(world.store, world.engine, "integration", head)
    journal.append("check", head=head, since=_g(world.engine, "rev-parse", "integration"), ok=True)
    assert cli.main(["landed", head, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(world.tmp / "gh"),
                     "--state", str(world.tmp / "s"), "--push"]) == 0
    assert any(x.startswith("issue close 9 ") for x in world.gh_log.read_text().splitlines())
    assert any(r["step"] == "issues" and "#9 closed" in r.get("detail", "") for r in rows())


def test_a_spec_status_flip_without_a_behaviour_trailer_is_found(tmp_path, monkeypatch):
    """#8622 (4): a commit that turns a bullet's open tag into [OK]/[BUILT] must carry `Behaviour: <id>` for it; a flip it names, a flip
    in another direction and an edit that keeps the tag are fine."""
    for k, v in {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}.items():
        monkeypatch.setenv(k, v)
    spec = tmp_path / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    _g(tmp_path, "init", "-q", "-b", "main")
    spec.write_text("- `x.one` [GAP] (#1) — a\n- `x.two` [PARTIAL] (#2) — b\n- `x.three` [OK] (#3) — c\n")
    _g(tmp_path, "add", "."), _g(tmp_path, "commit", "-qm", "base")
    base = _g(tmp_path, "rev-parse", "HEAD")
    spec.write_text("- `x.one` [OK] (#1) — a\n- `x.two` [PARTIAL] (#2) — b, more\n- `x.three` [OK] (#3) — c\n")
    _g(tmp_path, "commit", "-qam", "docs: flip x.one")
    spec.write_text("- `x.one` [OK] (#1) — a\n- `x.two` **[BUILT]** (#2) — b, more\n- `x.three` [GAP] (#3) — c\n")
    _g(tmp_path, "commit", "-qam", "docs: flip x.two\n\nBehaviour: x.two")
    got = landed.untrailed_spec_flips(tmp_path, landed.commits_of(tmp_path, base, "HEAD"))
    assert got == [(_g(tmp_path, "rev-parse", "HEAD~1")[:7], "x.one")]


def test_a_builder_only_issue_closes_after_its_last_part_and_an_app_issue_keeps_manager_check(tmp_path):
    """#9180: part 1 of 2 closes nothing (closes_on_landing); the last part closes a builder-only issue with its shas, an app one is labelled."""
    gh, log = _ghv(tmp_path, {})
    def mk(files):
        return {"sha": "abcdef1234", "subject": "fix: x", "tests": [], "files": files, "message": ""}

    cited = [{"kind": "fixes", "number": 7, "rest": "", "commit": mk(["fichero-builder/a.py"])}, {"kind": "fixes", "number": 8, "rest": "", "commit": mk(["fichero/A.swift"])}]
    landed.update_issues(gh, cited, "integration", "abcdef1234", {7, 8}, {7, 8}, "t-1", root=tmp_path)
    calls = log.read_text().splitlines()
    assert any(x.startswith("issue close 7 ") and "abcdef1" in x for x in calls), calls
    assert "issue edit 8 --add-label manager-check" in calls and not any(x.startswith("issue close 8") for x in calls)
    part_of = [{**cited[0], "kind": "part of"}]
    assert landed.closes_on_landing(part_of, ({7}, set(), True), [])[0] == set(), "part 1 of 2"
    assert landed.closes_on_landing(part_of, ({7}, set(), False), [])[0] == {7}, "the last part closes"


def test_a_builder_only_landing_never_closes_visible_work_or_an_issue_whose_earlier_part_touched_the_app(tmp_path, monkeypatch):
    """#9180 review: `from-user`, a "What the person sees" owner, an earlier Swift part and an app spec edit all keep the manager-check path."""
    gh, log = _ghv(tmp_path, {9: "from-user"})
    spec = tmp_path / "docs" / "contributor_manual" / "specs" / "app" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# What the person sees\n- `x.one` [OK] (#10) — a\n")
    monkeypatch.setattr("fichero_builder.release_issues.ROOT", tmp_path)
    personal: set[int] = set()
    assert landed.visible_issues(gh, [9, 10, 11], ["fichero-builder/a.py"], personal) == {9, 10} == personal, "label and spec owner, not the builder-only range"
    cited = [{"kind": "fixes", "number": n, "rest": "", "commit": {"sha": "abcdef1234", "subject": "fix: x", "tests": [], "files": files, "message": ""}}
             for n, files in ((9, ["fichero-builder/a.py"]), (10, ["fichero-builder/a.py"]), (11, ["docs/contributor_manual/specs/app/x.md"]))]
    landed.update_issues(gh, cited, "integration", "abcdef1234", {9, 10, 11}, {9, 10, 11}, "t-1", root=tmp_path, personal=personal)
    calls = log.read_text().splitlines()
    assert not any(x.startswith("issue close") for x in calls), calls
    assert all(f"issue edit {n} --add-label manager-check" in calls for n in (10, 11)), calls


def test_earlier_files_reads_the_commits_an_earlier_landing_comment_names(tmp_path, monkeypatch):
    """#9180 review: an issue whose earlier part changed Swift is judged by that part too; an unknown sha is skipped."""
    for k, v in {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}.items():
        monkeypatch.setenv(k, v)
    _g(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "A.swift").write_text("x")
    _g(tmp_path, "add", "."), _g(tmp_path, "commit", "-qm", "swift")
    short = _g(tmp_path, "rev-parse", "--short=7", "HEAD")
    assert landed._earlier_files(tmp_path, f"landed on integration at 1234567: {short} fix") == ["A.swift"]
    assert landed._earlier_files(tmp_path, "") == []


def test_a_held_issue_the_landing_meant_to_close_raises_left_open(world):
    """#8751: the alert subtracted every intended closure; #7 (Fixes) carries manager-check, so it is held, stays open and is a row and an alert."""
    gh = world.tmp / "gh-held"
    gh.write_text(f"#!/bin/sh\n[ \"$1 $2\" = \"issue view\" ] && [ \"$3\" = 7 ] && echo manager-check\n[ \"$1 $2\" = \"issue view\" ] && exit 0\n"
                  f"printf '%s\\n' \"$*\" >> {shlex.quote(str(world.gh_log))}\n")
    gh.chmod(0o755)
    world.ready(), world.green()
    assert cli.main(["landed", world.sha, "--root", str(world.tmp), "--verdicts", str(world.store), "--gh", str(gh), "--state", str(world.tmp / "s"), "--push"]) == 0
    row = [r for r in journal.read() if r["event"] == "left-open"]
    assert row and 7 in row[0]["issues"], row
    assert not any(c.startswith("issue close 7") for c in world.gh_log.read_text().splitlines())


def test_a_step_whose_pinned_copy_is_gone_is_pinned_again_or_blocked_with_a_row(world):
    """local.reliable.pruned-pin-is-a-row (#8725): a pinned folder removed by hand leaves its worktree registered in the engine
    repo; the next step is pinned again from the recorded commit, never a traceback."""
    from fichero_builder import work
    _g(world.seed, "push", "-q", str(world.origin), "lane:integration")
    _g(world.engine, "fetch", "-q", "origin")
    landed.pin(world.engine, world.sha, world.pinned_dir)
    gone = world.pinned_dir / f"pinned-{world.sha[:7]}"
    shutil.rmtree(gone)
    again = work.ensure_pinned(str(world.tmp), f"(base {world.sha[:7]})", world.sha)
    assert again == str(gone) and (gone / "g").exists() and _g(gone, "rev-parse", "HEAD") == world.sha
