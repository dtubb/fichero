"""#6894: a test the lane did not change, red on both its base and its head, goes on the known-reds list with one issue and blocks no
lane; the merge train's whole unit run leaves listed reds out and ends an entry once it passes there. Fakes: the head run, the base
judge and gh."""
import json

import pytest

from fichero_builder import check_tool, journal, steps

OLD = "pkg/tests/test_old.py::test_flaky_clock"
TREE = {"pkg/src/pkg/__init__.py": "", "pkg/src/pkg/a.py": "x = 1\n", "pkg/tests/test_a.py": "from pkg.a import x\n",
        "pkg/tests/test_old.py": "from pkg.a import x\n"}


@pytest.fixture
def unit_env(tmp_path, monkeypatch):
    import subprocess
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    repo = tmp_path / "r"
    for name, text in TREE.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=a@b", "-c", "user.name=n", *a], check=True, capture_output=True)
    reds = {OLD}  # the cases the head run fails, while not deselected
    runs = []

    def green_runs(tree, files, whole, cfg, t):
        runs.append(tuple(check_tool.DESELECT[0]))
        bad = sorted(reds - set(check_tool.DESELECT[0]))
        out = f"FAILED {bad[0]} - assert 1 == 2\n1 failed" if bad else "4 passed in 1s"
        return {"ok": not bad, "stdout_tail": out, "runs": [{"ok": not bad, "stdout_tail": out}]}
    monkeypatch.setattr(check_tool, "green_runs", green_runs)
    gh = []
    monkeypatch.setattr(steps, "_gh", lambda g, *a: (gh.append(a), "https://github.com/o/r/issues/901\n")[1])
    cfg = check_tool.Config(always_tests=("pkg/tests/test_old.py",), python_path=("pkg/src",), test_globs=("test_*.py",))
    return repo, cfg, reds, runs, gh


def _listed():
    f = journal.STATE / "known-reds.json"
    return json.loads(f.read_text()) if f.is_file() else {}


def test_an_unchanged_test_red_on_base_and_head_is_listed_with_one_issue_and_the_rung_is_green(unit_env):
    repo, cfg, _reds, runs, gh = unit_env
    asked = []
    base = lambda files: (asked.append(list(files)), dict.fromkeys(files, True))[1]  # noqa: E731
    r = check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, base=base)
    assert r["ok"] and "known red" in r["stdout_tail"] and OLD in r["stdout_tail"]
    assert asked == [["pkg/tests/test_old.py"]] and runs == [(), (OLD,)], "judged on base by file, then the head runs again without it"
    assert _listed()[OLD]["issue"] == 901
    assert [a[:2] for a in gh] == [("issue", "create")] and OLD in " ".join(gh[0])
    assert [(x["test"], x["issue"]) for x in journal.read() if x["event"] == "known-red"] == [(OLD, 901)]
    r = check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, base=base)
    assert r["ok"] and len(gh) == 1 and len(asked) == 1, "a listed red needs no second issue and no second base run"
    assert sum(x["event"] == "known-red" for x in journal.read()) == 1


def test_a_red_in_a_test_the_lane_changed_stays_red(unit_env):
    repo, cfg, _reds, _runs, gh = unit_env
    asked = []
    r = check_tool.unit(repo, ["pkg/tests/test_old.py"], cfg, tests_run_elsewhere=False, base=lambda f: asked.append(f) or dict.fromkeys(f, True))
    assert not r["ok"] and asked == [] and gh == [] and _listed() == {}


def test_a_red_that_passes_on_base_stays_red(unit_env):
    repo, cfg, _reds, _runs, gh = unit_env
    r = check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, base=lambda files: dict.fromkeys(files, False))
    assert not r["ok"] and gh == [] and _listed() == {}


def test_without_a_base_judge_an_unlisted_red_stays_red(unit_env):
    repo, cfg, _reds, _runs, _gh = unit_env
    assert not check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg)["ok"]


def test_the_trains_whole_run_leaves_listed_reds_out_and_ends_an_entry_once_it_passes(unit_env):
    repo, cfg, reds, runs, _gh = unit_env
    (repo / "pkg" / "tests").mkdir(exist_ok=True)
    check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, base=lambda files: dict.fromkeys(files, True))
    runs.clear()
    assert check_tool.unit(repo, [], cfg, everything=True)["ok"] and runs == [(), (OLD,)] and OLD in _listed()
    reds.clear()  # fixed on the land branch
    assert check_tool.unit(repo, [], cfg, everything=True)["ok"] and _listed() == {}
    assert [x["test"] for x in journal.read() if x["event"] == "known-red-ended"] == [OLD]


def test_the_trains_selected_run_ends_only_the_entries_whose_file_it_ran_green(unit_env):
    """#9092: with tests_by_reach the train runs a selection (end_known), which ends a listed entry once its file ran and passed."""
    repo, cfg, reds, _runs, _gh = unit_env
    check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, base=lambda files: dict.fromkeys(files, True))
    assert OLD in _listed()
    unrun = "pkg/tests/test_unrun.py::test_x"  # listed, but its file is not in the selection
    check_tool._known_reds(lambda d: d.update({unrun: {"file": "pkg/tests/test_unrun.py", "first_seen": "t", "issue": 902}}))
    reds.clear()  # fixed on the land branch
    assert check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, tests_run_elsewhere=False)["ok"] and OLD in _listed(), "a selection run without end_known leaves it listed"
    assert check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, tests_run_elsewhere=False, end_known=True)["ok"]
    assert set(_listed()) == {unrun}, "OLD's file ran green and ended; the entry whose file did not run stays"
    assert [(x["test"], "selected" in x["detail"]) for x in journal.read() if x["event"] == "known-red-ended"] == [(OLD, True)]


def test_the_base_judge_runs_the_files_on_a_tree_of_the_lanes_base_and_drops_it(monkeypatch):
    made, dropped = [], []
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda root, head, pinned, cfg, **k: (made.append((head, k)), "/base-tree")[1])
    monkeypatch.setattr(check_tool, "drop_tree", lambda root, tree: dropped.append(tree))
    monkeypatch.setattr(check_tool, "_base_runs", lambda tree, files, cfg, t: {"a.py": (False, {}), "b.py": (True, {})})
    assert check_tool.base_reds("/repo", "s1", "/pinned", check_tool.Config())(["a.py", "b.py"]) == {"a.py": True, "b.py": False}
    assert made == [("s1", {"overlay": False, "lazy": True, "since": "s1"})] and dropped == ["/base-tree"]


def test_the_head_run_leaves_out_the_deselected_cases():
    check_tool.DESELECT[0] = (OLD,)
    try:
        code = check_tool.pytest_argv("/t", ["pkg/tests/test_old.py"], check_tool.Config())[-1]
    finally:
        check_tool.DESELECT[0] = ()
    assert f"--deselect={OLD}" in code and "--deselect" not in check_tool.pytest_argv("/t", ["x.py"], check_tool.Config())[-1]


def test_a_red_another_lane_listed_meanwhile_gets_no_second_issue_and_its_entries_stay(unit_env):
    repo, cfg, _reds, _runs, gh = unit_env
    f = journal.STATE / "known-reds.json"

    def base(files):  # another lane, judged at the same time, lists this red and another while this ladder runs
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({OLD: {"file": "pkg/tests/test_old.py", "first_seen": "t", "issue": 777},
                                 "pkg/tests/test_b.py::test_b": {"file": "pkg/tests/test_b.py", "first_seen": "t", "issue": 778}}))
        return dict.fromkeys(files, True)
    assert check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, base=base)["ok"]
    assert gh == [] and {k: v["issue"] for k, v in _listed().items()} == {OLD: 777, "pkg/tests/test_b.py::test_b": 778}


def test_a_new_known_red_is_listed_under_the_lock_and_the_file_is_replaced_whole(unit_env, monkeypatch):
    repo, cfg, _reds, _runs, gh = unit_env
    held, replaced = [], []

    def create(g, *a):
        try:
            with journal.Lock("known-reds", wait=False):
                held.append(False)
        except BlockingIOError:
            held.append(True)
        return "https://github.com/o/r/issues/901\n"
    monkeypatch.setattr(steps, "_gh", create)
    real = check_tool.os.replace
    monkeypatch.setattr(check_tool.os, "replace", lambda a, b: (replaced.append(str(b)), real(a, b))[1])
    assert check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg, base=lambda files: dict.fromkeys(files, True))["ok"]
    assert held == [True], "the issue is filed while the list is locked, so two lanes never both file one"
    assert replaced == [str(journal.STATE / "known-reds.json")] and _listed()[OLD]["issue"] == 901


def _past(monkeypatch, tmp_path, case):
    """`_past_known_reds` over a run that fails `case` until it is deselected, the lane having changed pkg/src/pkg/db/store.py."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(steps, "_gh", lambda g, *a: "https://github.com/o/r/issues/901\n")

    def run():
        bad = case not in check_tool.DESELECT[0]
        return {"ok": not bad, "stdout_tail": f"FAILED {case} - assert 1 == 2\n1 failed" if bad else "1 passed"}
    f = case.split("::")[0]
    return check_tool._past_known_reds(run, ["pkg/src/pkg/db/store.py"], [f], lambda files: dict.fromkeys(files, True), False)


def test_a_red_under_a_touched_directory_counts_and_one_outside_is_excused(monkeypatch, tmp_path):
    """#8091: a failing case red on base too is excused only outside tests/unit/<a touched src directory>."""
    r, left_out = _past(monkeypatch, tmp_path, "pkg/tests/unit/db/test_store.py::test_x")
    assert not r["ok"] and left_out == [] and _listed() == {}, "a test of the touched db directory stays red though base is red too"
    r, left_out = _past(monkeypatch, tmp_path, "pkg/tests/unit/media/test_clip.py::test_y")
    assert r["ok"] and left_out == ["pkg/tests/unit/media/test_clip.py::test_y"], "a red outside the touched directories is a known red"
