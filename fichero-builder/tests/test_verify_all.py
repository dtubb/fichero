"""dev-workflows.run.verify-all: one verdict row from every guard, the full engine suite and the app build; the DMG only after green."""
from __future__ import annotations

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import build, check_tool, journal, verify


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    root = tmp_path / "r"
    for d in ("fichero-server/tests", "fichero-cli/tests", "fichero-builder/tests"):
        (root / d).mkdir(parents=True)
    (root / "harness.toml").write_text('[check]\nwhole_tests = { "fichero-builder/fichero_builder/" = "fichero-builder/tests" }\nbuild_paths = ["fichero/"]\n')
    seen = []
    ok = {"guards": True, "suite": True, "build": True}
    monkeypatch.setattr(check_tool, "_git", lambda r, *a: {"stdout_tail": "a" * 40 + "\n", "ok": True})
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda r, sha, p, cfg, overlay=True: str(root))
    monkeypatch.setattr(check_tool, "drop_tree", lambda r, t: seen.append(("dropped", t)))
    monkeypatch.setattr(check_tool, "guards", lambda tree, cfg: (seen.append("guards"), {"ok": ok["guards"], "reason": "a guard red"})[1])
    monkeypatch.setattr(check_tool, "green_runs", lambda tree, files, whole, cfg, t, all_reds=False: (seen.append(("suite", files, whole)), {"ok": ok["suite"]})[1])
    monkeypatch.setattr(check_tool, "build", lambda tree, names, cfg: (seen.append(("build", names)), {"ok": ok["build"], "skipped": False})[1])
    monkeypatch.setattr(build, "main", lambda a: (seen.append("dmg"), 0)[1])
    monkeypatch.setattr(verify.jail, "load", lambda r: None)
    return root, seen, ok


def run(root, *extra):
    return cli.main(["verify-all", "--root", str(root), "--state", str(journal.STATE), *extra])


def test_green_runs_every_part_writes_one_row_and_builds_the_dmg_only_with_build(world, monkeypatch):
    root, seen, _ok = world
    monkeypatch.setattr(check_tool, "load", lambda r: check_tool.Config(whole_tests={"fichero-builder/fichero_builder/": "fichero-builder/tests"},
                                                                       build_paths=("fichero/",)))
    assert verify.verify(root, jail_required=False)["ok"]
    assert "guards" in seen and ("suite", ["fichero-cli/tests", "fichero-server/tests"], ("fichero-builder/tests",)) in seen
    assert ("build", ["fichero/"]) in seen and "dmg" not in seen
    (row,) = [r for r in journal.read() if r["event"] == "verify"]
    assert row["ok"] and set(row["parts"]) == {"guards", "suite", "build"} and row["sha"] == "a" * 40


def test_a_red_part_is_not_verified_and_no_dmg_is_built(world, monkeypatch):
    root, seen, ok = world
    monkeypatch.setattr(check_tool, "load", lambda r: check_tool.Config(build_paths=("fichero/",)))
    ok["suite"] = False
    r = verify.verify(root, jail_required=False)
    assert not r["ok"] and r["parts"]["guards"]["ok"] and not r["parts"]["suite"]["ok"] and r["parts"]["build"]["ok"], "the others still ran"
    assert next(x for x in journal.read() if x["event"] == "verify")["ok"] is False
    monkeypatch.setattr(verify, "verify", lambda root_, **k: r)
    assert run(root, "--build") == 1 and "dmg" not in seen


def test_build_flag_makes_the_dmg_after_a_green_verdict(world, monkeypatch):
    root, seen, _ok = world
    monkeypatch.setattr(verify, "verify", lambda root_, **k: {"ok": True, "sha": "b" * 40, "parts": {"guards": {"ok": True, "seconds": 1, "detail": "green"}}})
    assert run(root) == 0 and "dmg" not in seen
    assert run(root, "--build") == 0 and "dmg" in seen


def test_two_overlapping_ladders_keep_the_jail_until_the_last_one_ends():
    """Speed 3 defect found 2026-11-02: the first ladder to end set the jail to None and the other's rungs ran as the owner."""
    j = object()
    check_tool._jail_enter(j), check_tool._jail_enter(j)
    check_tool._jail_exit()
    assert check_tool._JAIL is j
    check_tool._jail_exit()
    assert check_tool._JAIL is None


def test_a_red_part_names_what_failed_and_never_says_green(world, monkeypatch):
    root, _seen, _ok = world
    monkeypatch.setattr(check_tool, "load", lambda r: check_tool.Config(whole_tests={}, build_paths=("fichero/",)))
    monkeypatch.setattr(check_tool, "guards", lambda tree, cfg: {"ok": False, "reason": "", "results": [{"name": "check_a", "ok": True}, {"name": "check_b", "ok": False}]})
    assert not verify.verify(root, jail_required=False)["ok"]
    (row,) = [r for r in journal.read() if r["event"] == "verify"]
    assert row["parts"]["guards"]["detail"].startswith("failed: check_b")


def test_full_runs_the_guards_the_ladder_skips(world, monkeypatch):
    """run.nightly-build: `verify-all --full` empties [check].guard_skip, so the nightly-only guards run too."""
    root, seen, _ok = world
    cfgs = []
    monkeypatch.setattr(check_tool, "load", lambda r: check_tool.Config(guard_skip=frozenset({"check_x"}), build_paths=("fichero/",)))
    monkeypatch.setattr(check_tool, "guards", lambda tree, cfg: (cfgs.append(cfg.guard_skip), {"ok": True})[1])
    verify.verify(root, jail_required=False)
    verify.verify(root, jail_required=False, full=True)
    assert cfgs == [frozenset({"check_x"}), frozenset()]


def test_the_nightly_full_verify_never_waits_on_the_lanes_ladder_slots(world, monkeypatch):
    """2026-11-26 01:24, the nightly's check: "waiting for the ladder lock, held by 50429 the check of seg-draw": lane checks still
    running after the freeze held the nightly's build. `--full` (the nightly) takes no ladder slot."""
    import threading
    root, seen, _ok = world
    monkeypatch.setattr(check_tool, "load", lambda r: check_tool.Config(build_paths=("fichero/",), parallel=2))
    out = []
    with journal.Lock("ladder", what="the check of seg-draw"), journal.Lock("ladder-2", what="the check of seg-finish"):
        t = threading.Thread(target=lambda: out.append(verify.verify(root, jail_required=False, full=True)), daemon=True)
        t.start()
        t.join(20)
    assert out and out[0]["parts"]["build"]["ok"], "the nightly's build waited on the lanes' ladder slots"


def test_a_red_part_prints_every_failed_guards_whole_output_and_the_full_tier_gives_guards_a_longer_timeout(world, monkeypatch, capsys):
    """#7178: the nightly log of a red verify-all was four lines (each part's last 300 characters); ten guards read red with no reason,
    most likely time-outs at the per-batch 60 s under the nightly's load."""
    root, _seen, _ok = world
    seen = []
    monkeypatch.setattr(check_tool, "load", lambda r: check_tool.Config(build_paths=("fichero/",)))
    monkeypatch.setattr(check_tool, "guards", lambda tree, cfg: (seen.append(cfg.guard_timeout_s), {"ok": False, "reason": "", "results": [
        {"name": "check_a", "ok": True, "stdout_tail": "fine"},
        {"name": "check_b", "ok": False, "exit_code": 1, "timed_out": True, "seconds": 60, "stdout_tail": "line one\nline two", "stderr_tail": "Traceback boom"}]})[1])
    from types import SimpleNamespace
    real = verify.verify
    monkeypatch.setattr(verify, "verify", lambda r, full=False, as_self=False: real(r, jail_required=False, full=full, as_self=as_self))
    assert verify.main(SimpleNamespace(root=root, full=True, build=False)) == 1
    out = capsys.readouterr().out
    assert "check_b: exit 1, TIMED OUT after 60 s" in out and "line one\nline two" in out and "Traceback boom" in out and "fine" not in out
    assert seen == [verify.NIGHTLY_GUARD_TIMEOUT_S]
    verify.main(SimpleNamespace(root=root, full=False, build=False))
    assert seen[-1] == check_tool.Config().guard_timeout_s
    (row, _row2) = [r for r in journal.read() if r["event"] == "verify"]
    assert "output" not in row["parts"]["guards"]


def test_a_guards_red_on_a_check_tree_that_is_not_a_git_repository_rebuilds_the_trees_and_reruns_once(world, monkeypatch):
    """#6589 check-tree-rebuilt on the nightly's `verify-all --full` (2026-12-02 01:00: 11 guards red on a tree whose git was gone, green in
    a real clone): the guards run again on fresh trees, one `recover` row; a second such red stands."""
    root, seen, _ok = world
    made, runs = [], []
    monkeypatch.setattr(check_tool, "load", lambda r: check_tool.Config(build_paths=("fichero/",)))
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda r, sha, p, cfg, overlay=True: made.append(1) or f"t{len(made)}")
    broken = {"t2"}  # the overlay (guards) tree of the first pair

    def guards(tree, cfg):
        runs.append(tree)
        return {"ok": tree not in broken, "stderr_tail": "fatal: not a git repository (or any of the parent directories): .git"}
    monkeypatch.setattr(check_tool, "guards", guards)
    r = verify.verify(root, jail_required=False, full=True)
    assert r["ok"] and runs == ["t2", "t4"], "the guards run again on the rebuilt overlay tree"
    assert [t for k, t in (x for x in seen if isinstance(x, tuple) and x[0] == "dropped")][:2] == ["t1", "t2"], "the broken pair is removed"
    rec = [x for x in journal.read() if x["event"] == "recover"]
    assert len(rec) == 1 and rec[0]["rule"] == "check-tree-rebuilt" and rec[0]["rung"] == "guards" and rec[0]["ok"]
    runs.clear(), made.clear(), broken.update({"t4", "t2"})
    assert not verify.verify(root, jail_required=False, full=True)["parts"]["guards"]["ok"] and runs == ["t2", "t4"], "once: the second red stands"


def test_the_suite_part_asks_for_every_red(world, monkeypatch):
    root, _seen, _ok = world
    asked = []
    monkeypatch.setattr(check_tool, "green_runs", lambda tree, files, whole, cfg, t, all_reds=False: (asked.append(all_reds), {"ok": True})[1])
    monkeypatch.setattr(check_tool, "load", lambda r: check_tool.Config(build_paths=("fichero/",)))
    assert verify.verify(root, jail_required=False)["ok"] and asked == [True]
