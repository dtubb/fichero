"""velocity-fix/builder-suite-guard: five builder tests sat red on integration because no train ran the builder suite for a diff that
touched harness.toml or the builder's non-test files, and no one saw a hand edit of harness.toml. Item 1: the train runs the
whole builder suite for such a diff, and a builder test id is placed."""
import hashlib
from pathlib import Path

from fichero_builder import check_tool

ROOT = Path(__file__).resolve().parents[2]
SUITE = "fichero-builder/tests"


def test_a_diff_touching_harness_toml_or_any_builder_file_runs_the_whole_builder_suite():
    cfg = check_tool.load(ROOT)
    for f in ("harness.toml", "fichero-builder/fichero_builder/train.py", "fichero-builder/agents/x.md", "fichero-builder/prompts/p.md",
              "fichero-builder/pyproject.toml", "fichero-builder/tests/test_train.py"):
        assert SUITE in check_tool._whole_tests([f], cfg), f
    assert SUITE not in check_tool._whole_tests(["docs/x.md"], cfg)


def test_rerun_files_places_a_builder_test_id_whatever_dirs_the_diff_maps_to(tmp_path, monkeypatch):
    """The train's search named `test_x.py` while the step's own dirs held no builder suite: "NOT RUN: no whole-tests dir or tree path holds"."""
    (tmp_path / "fichero-builder" / "tests").mkdir(parents=True)
    (tmp_path / "fichero-builder" / "tests" / "test_x.py").write_text("def test_t(): pass\n")
    ran = []
    monkeypatch.setattr(check_tool, "whole_tests_rung", lambda tree, d, cfg, t, fs=(): ran.append((d, tuple(fs))) or {"ok": True})
    monkeypatch.setattr(check_tool, "pytest_rung", lambda tree, fs, cfg, t: ran.append(("root", tuple(fs))) or {"ok": True})
    cfg = check_tool.load(ROOT)
    for cid in ("test_x.py::test_t", "tests/test_x.py::test_t", "fichero-builder/tests/test_x.py::test_t"):
        ran.clear()
        r = check_tool.rerun_files(tmp_path, ("docs/other",), [cid], cfg, 60)
        assert r["unplaced"] == [] and r["ok"], cid
        assert len(ran) == 1, (cid, ran)


# --- items 2 and 3: the base canary and the live-edit watch ---------------------------------------------------------------------

import subprocess  # noqa: E402

import pytest  # noqa: E402


from fichero_builder import builder_suite, journal, queue  # noqa: E402

RED = "FAILED tests/test_a.py::test_x - assert 0\nFAILED tests/test_b.py::test_y\n1 failed"


def _repo(tmp_path):
    """A root with a harness.toml naming the land branch and an origin/integration ref."""
    r = tmp_path / "root"
    r.mkdir()
    (r / "harness.toml").write_text('[land]\nbranch = "integration"\n')
    for a in (["init", "-q", "-b", "integration"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c"]):
        subprocess.run(["git", "-C", str(r), *a], check=True)
    subprocess.run(["git", "-C", str(r), "update-ref", "refs/remotes/origin/integration", "HEAD"], check=True)
    return r


def _lane(monkeypatch, tmp_path):
    steps, alerts = [], []
    monkeypatch.setattr(queue, "front_step", lambda kind, culprit, text, name="": steps.append((culprit["lane"], name, text)) or name)
    monkeypatch.setattr(queue, "alert", lambda lane, step, why, ev, actions, issues=None: alerts.append((step, why)) or "a1")
    return steps, alerts


def test_the_base_canary_opens_one_step_naming_the_failing_cases_and_alerts_once(tmp_path, monkeypatch):
    root, calls = _repo(tmp_path), []
    steps, alerts = _lane(monkeypatch, tmp_path)
    r = builder_suite.canary(root, lambda sha: calls.append(sha) or (1, RED))
    assert r["ran"] and r["new"] == ["tests/test_a.py::test_x", "tests/test_b.py::test_y"]
    assert len(steps) == 1 and steps[0][0] == "base-reds-now" and "test_a.py::test_x" in steps[0][2] and "test_b.py::test_y" in steps[0][2]
    assert len(alerts) == 1 and "test_a.py::test_x" in alerts[0][1]
    again = builder_suite.canary(root, lambda sha: calls.append(sha) or (1, RED))  # the same base sha: not run again
    assert again["ran"] is False and len(calls) == 1
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "n"], check=True)
    subprocess.run(["git", "-C", str(root), "update-ref", "refs/remotes/origin/integration", "HEAD"], check=True)
    same = builder_suite.canary(root, lambda sha: (1, RED))  # a new base sha, the same reds: no second step, no second alert
    assert same["ran"] and same["new"] == [] and len(steps) == 1 and len(alerts) == 1


def test_a_green_base_opens_nothing_and_a_run_that_collected_nothing_is_a_red_case(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    steps, alerts = _lane(monkeypatch, tmp_path)
    assert builder_suite.canary(root, lambda sha: (0, "5 passed"))["new"] == [] and steps == [] and alerts == []
    assert builder_suite.failing_cases(2, "ImportError while collecting") == [builder_suite.NO_RESULT]


def test_a_run_red_only_on_the_state_dir_guard_names_the_leaked_files_not_no_result(tmp_path, monkeypatch, capsys):
    """The canary at 566e9771b and 54e732f3e: every case passed, the conftest's session guard found a `journal.jsonl` in the real
    state dir and exited 1, and the step said only `builder-suite: no result`. The guard's line is the case, without its scratch path.
    The line is the real guard's output, so a change to its wording is red here."""
    import types

    from fichero_builder import builder_suite
    from tests import conftest
    state = tmp_path / "check-home-x" / ".local" / "state" / "fichero-builder"
    state.mkdir(parents=True)
    (state / "journal.jsonl").write_text("{}")
    (state / "x.lock").write_text("")
    monkeypatch.setattr(conftest, "REAL_STATE", state)
    monkeypatch.setattr(conftest, "_BEFORE", set())
    session = types.SimpleNamespace(exitstatus=0)
    conftest.pytest_sessionfinish(session, 0)
    line = capsys.readouterr().err.strip()
    assert session.exitstatus == 1
    out = f"2481 passed, 4 skipped in 1992.46s\n\n{line}\n\n{line}\n"  # xdist: the controller and each worker print it
    assert builder_suite.failing_cases(1, out) == [f"builder-suite: {builder_suite.LEAKED}: journal.jsonl, x.lock"]
    assert builder_suite.failing_cases(1, f"FAILED tests/test_a.py::test_x\n{line}") == [
        "tests/test_a.py::test_x", f"builder-suite: {builder_suite.LEAKED}: journal.jsonl, x.lock"]


def test_a_new_red_after_a_red_base_is_a_new_step(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    steps, alerts = _lane(monkeypatch, tmp_path)
    builder_suite.canary(root, lambda sha: (1, RED))
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "n"], check=True)
    subprocess.run(["git", "-C", str(root), "update-ref", "refs/remotes/origin/integration", "HEAD"], check=True)
    r = builder_suite.canary(root, lambda sha: (1, RED + "\nFAILED tests/test_c.py::test_z"))
    assert r["new"] == ["tests/test_c.py::test_z"] and len(steps) == 2 and len(alerts) == 2


def test_a_hand_edit_of_the_live_harness_toml_runs_the_suite_and_a_red_alerts_naming_the_test(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    steps, alerts = _lane(monkeypatch, tmp_path)
    ran = []
    runner = lambda tree: ran.append(tree) or (1, RED)  # noqa: E731
    assert builder_suite.live_edit(root, runner) == {"ran": False} and ran == [], "the first sight records the file"
    assert builder_suite.live_edit(root, runner) == {"ran": False}, "unchanged: nothing"
    (root / "harness.toml").write_text('[land]\nbranch = "integration"\n# edited by hand\n')
    r = builder_suite.live_edit(root, runner)
    assert r["ran"] and ran == [str(root)] and len(alerts) == 1 and "tests/test_a.py::test_x" in alerts[0][1]
    assert builder_suite.live_edit(root, runner) == {"ran": False}, "the same edit is judged once"


def test_a_green_live_edit_raises_no_alert(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    _steps, alerts = _lane(monkeypatch, tmp_path)
    builder_suite.live_edit(root, lambda t: (0, "ok"))
    (root / "harness.toml").write_text('[land]\nbranch = "integration"\n# x\n')
    assert builder_suite.live_edit(root, lambda t: (0, "5 passed"))["failed"] == [] and alerts == []


def test_the_tick_starts_the_live_watch_on_a_change_and_the_canary_once_an_hour(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    started = []
    monkeypatch.setattr(builder_suite, "_start", lambda slot, name, fn, r: started.append(name) or True)
    builder_suite.tick(root)
    assert started == ["builder-suite-live", "builder-suite-canary"]
    started.clear()
    builder_suite._keep(builder_suite.LIVE_STATE, {"sha256": hashlib.sha256((root / "harness.toml").read_bytes()).hexdigest()})
    builder_suite.tick(root)
    assert started == [], "same file, canary ran within the hour"
    builder_suite.tick(root, every_s=0)
    assert started == ["builder-suite-canary"]


def test_the_loop_calls_the_builder_suite_watch_each_tick():
    src = (Path(__file__).resolve().parents[1] / "fichero_builder" / "queue.py").read_text()
    assert "_safe(builder_suite.tick, root)" in src


# --- item 4: no builder test reads the real clock against fixed fixture dates ---------------------------------------------------

def _guard():
    import importlib.util
    spec = importlib.util.spec_from_file_location("wallclock_guard", ROOT / "scripts" / "check_no_wallclock_fixtures.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("body", [
    'def test_a():\n    day = "2026-11-28"\n    assert time.strftime("%Y-%m-%d") != day\n',
    'TODAY = "2026-11-28"\n\ndef test_a():\n    assert eta.estimate([], TODAY)["today"] == dt.date.today().isoformat()\n',
    "def test_a():\n    d = date(2026, 11, 28)\n    assert datetime.now() > d\n",
])
def test_the_guard_names_a_test_that_reads_the_real_clock_against_a_fixed_date(tmp_path, body):
    f = tmp_path / "test_x.py"
    f.write_text(body)
    assert [n for _l, n in _guard().offenders(f)] == ["test_a"]
    assert _guard().main([str(tmp_path)]) == 1


@pytest.mark.parametrize("body", [
    'def test_a(monkeypatch):\n    monkeypatch.setattr(time, "strftime", lambda f: "2026-11-28")\n    assert time.strftime("%Y") and "2026-11-28"\n',
    'def test_a():\n    assert f(now=1.0, day="2026-11-28") and time.strftime("%Y")\n',
    'def test_a():\n    """2026-11-28: the day it broke."""\n    assert time.strftime("%Y-%m-%d")\n',
    'def test_a():\n    t = time.mktime((2026, 11, 28, 12, 0, 0, 0, 0, -1))\n    assert time.strftime("%Y-%m-%d", time.localtime(t)) == "2026-11-28"\n',
    'def test_a():\n    assert x == 1, "2026-12-04: it broke"\n    assert time.strftime("%Y")\n',
])
def test_a_pinned_clock_a_passed_in_date_or_a_date_in_prose_is_not_flagged(tmp_path, body):
    f = tmp_path / "test_x.py"
    f.write_text(body)
    assert _guard().offenders(f) == []


def test_the_guard_reads_a_missing_dir_as_an_error_and_the_real_builder_tests_are_clean(tmp_path):
    assert _guard().main([str(tmp_path / "nope")]) == 2
    assert _guard().scan([ROOT / "fichero-builder" / "tests"]) == []


def test_run_on_base_uses_the_ladders_scratch_tree_and_drops_it(monkeypatch, tmp_path):
    from fichero_builder import builder_suite, check_tool
    calls = []
    monkeypatch.setattr(check_tool, "load", lambda root: "cfg")
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda root, sha, pinned, cfg, overlay=True: calls.append(("make", sha, overlay)) or str(tmp_path))
    monkeypatch.setattr(check_tool, "drop_tree", lambda root, tree: calls.append(("drop", tree)))
    monkeypatch.setattr(builder_suite, "run_suite", lambda tree: (0, "ok"))
    assert builder_suite.run_on_base(tmp_path, "abc") == (0, "ok")
    assert calls == [("make", "abc", False), ("drop", str(tmp_path))]


def test_the_suite_runs_with_the_ladders_clean_env_never_the_loops_own(monkeypatch, tmp_path):
    """The base canary ran the suite with the loop's whole environment: its CLAUDE_CODE_OAUTH_TOKEN and real HOME reached every test
    (test_worker_cli asserts the token is not in os.environ). It gets the env a train's pytest rung gets."""
    import tempfile
    from fichero_builder import builder_suite
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "loop-SECRET")
    monkeypatch.setenv("HOME", "/the/loops/home")
    seen = {}
    monkeypatch.setattr(builder_suite.subprocess, "run", lambda argv, **k: seen.update(k) or subprocess.CompletedProcess(argv, 0, "", ""))
    assert builder_suite.run_suite(ROOT) == (0, "")
    env = seen["env"]
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in env and env["HOME"] != "/the/loops/home" and env["PYTHONPATH"] == "."
    assert env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1" and seen["cwd"] == ROOT / "fichero-builder"


def test_the_suite_runs_as_a_trains_whole_tests_rung_with_its_test_workers(monkeypatch, tmp_path):
    """The canary ran its own serial pytest: under load the suite passed SUITE_TIMEOUT_S and every hourly run was one case
    `builder-suite: no result`. It runs the command a train's whole-tests rung runs (pytest_argv: xdist with [check].pytest_workers)."""
    import tempfile
    from fichero_builder import builder_suite
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    seen = {}
    monkeypatch.setattr(builder_suite.subprocess, "run", lambda argv, **k: seen.update(k, argv=argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    builder_suite.run_suite(ROOT)
    cfg = check_tool.load(ROOT)
    assert seen["argv"] == check_tool.pytest_argv(ROOT, [str(ROOT / SUITE)], cfg, package="fichero-builder")
    assert seen["env"][check_tool.WORKERS_ENV] == str(cfg.pytest_workers)


def test_a_relative_tree_runs_the_same_command_as_its_absolute_path(monkeypatch, tmp_path):
    """pytest_argv resolves its `-c` from the package dir it runs in: a relative tree named `fichero-builder/fichero-builder/pyproject.toml`
    and pytest stopped with a usage error, one more `builder-suite: no result`."""
    import tempfile
    from fichero_builder import builder_suite
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    argvs = []
    monkeypatch.setattr(builder_suite.subprocess, "run", lambda argv, **k: argvs.append(argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    builder_suite.run_suite(ROOT)
    monkeypatch.chdir(ROOT.parent)
    builder_suite.run_suite(ROOT.name)
    assert argvs[0] == argvs[1]


def test_the_suite_runs_under_umask_022_whatever_the_loops_umask(monkeypatch, tmp_path):
    """Under the loop's umask 002 the journal and folders a test makes were group-writable, and the land tool's ownership checks
    refused them: every `builder landed` test was red only in the canary. A train's jailed run gets sudo's 022."""
    import tempfile
    from fichero_builder import builder_suite
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    seen = {}
    monkeypatch.setattr(builder_suite.subprocess, "run", lambda argv, **k: seen.update(k) or subprocess.CompletedProcess(argv, 0, "", ""))
    builder_suite.run_suite(ROOT)
    assert seen["umask"] == 0o022


def test_the_suite_is_not_cut_before_twice_its_loaded_wall_time(monkeypatch, tmp_path):
    """On 2026-12-16 the whole suite, run as the canary runs it (pytest_argv, 2 workers) on 566e9771b under load, took 3080 s; the
    canary cut it at 3600 s and the hourly run on that sha was one case `builder-suite: no result`. It gets twice that time."""
    import tempfile
    from fichero_builder import builder_suite
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    seen = {}
    monkeypatch.setattr(builder_suite.subprocess, "run", lambda argv, **k: seen.update(k) or subprocess.CompletedProcess(argv, 0, "", ""))
    builder_suite.run_suite(ROOT)
    assert seen["timeout"] >= 2 * 3080


def test_the_suites_scratch_home_is_removed_after_each_run(monkeypatch, tmp_path):
    """The canary runs hourly and the live-edit watch on every harness.toml edit; each made a check-home- (and check-base-) folder
    that nothing removed. They are gone after the run, as a ladder rung's are, and after a run that timed out."""
    import tempfile
    from fichero_builder import builder_suite, check_tool
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    base_env = check_tool.load(ROOT).base_path_env
    for outcome in ("ran", "timed out"):
        seen = {}

        def run(argv, **k):
            seen.update(k)
            assert Path(k["env"]["HOME"]).is_dir()
            if outcome == "timed out":
                raise subprocess.TimeoutExpired(argv, 1)
            return subprocess.CompletedProcess(argv, 0, "", "")
        monkeypatch.setattr(builder_suite.subprocess, "run", run)
        builder_suite.run_suite(ROOT)
        made = [seen["env"]["HOME"], *([seen["env"][base_env]] if base_env and seen["env"].get(base_env) else [])]
        assert [d for d in made if Path(d).exists()] == [], outcome


def test_a_whole_tests_run_drops_a_dotted_plugin_whose_package_is_not_installed(tmp_path):
    """#8091 (python-check.yml and tests.yml on Linux: 6 reds, "No module named 'anyio'"): find_spec of `anyio.pytest_plugin` raises
    when anyio itself is missing; the plugin is left out, as an uninstalled undotted one is."""
    from fichero_builder import check_tool
    (tmp_path / "pkg").mkdir()
    cfg = check_tool.Config(pytest_plugins=("no_such_pkg_8091.pytest_plugin", "no_such_plugin_8091", "pytest_timeout"))
    argv = check_tool.pytest_argv(tmp_path, ["tests/test_x.py"], cfg, package="pkg")
    assert "no_such_pkg_8091.pytest_plugin" not in argv and "no_such_plugin_8091" not in argv


def test_a_run_naming_no_case_is_run_again_and_a_repeat_is_an_environment_fault_not_a_base_red(tmp_path, monkeypatch):
    """#8033: `builder-suite: no result` twice in a row queued a base-reds step though the suite passed by hand."""
    root = _repo(tmp_path)
    steps, alerts = _lane(monkeypatch, tmp_path)
    calls = []
    r = builder_suite.canary(root, lambda sha: calls.append(sha) or (2, "usage error: boom"))
    assert len(calls) == 2, "re-run once"
    assert r["env_fault"] and r["new"] == [] and steps == []
    assert len(alerts) == 1 and alerts[0][0] == "builder-suite-env-fault" and "exit 2 then 2" in alerts[0][1] and "usage error: boom" in alerts[0][1]
    row = [ln for ln in (journal.STATE / "journal.jsonl").read_text().splitlines() if "env_fault" in ln][-1]
    assert '"exit_codes": [2, 2]' in row
    assert builder_suite.canary(root, lambda sha: calls.append(sha) or (0, ""))["ran"] is False, "the sha is judged once"


def test_a_no_result_run_that_passes_on_the_rerun_opens_nothing(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    steps, alerts = _lane(monkeypatch, tmp_path)
    runs = iter([(2, "boom"), (0, "5 passed")])
    r = builder_suite.canary(root, lambda sha: next(runs))
    assert r["new"] == [] and steps == [] and alerts == []


def test_a_no_result_run_whose_rerun_names_a_case_is_that_base_red(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    steps, alerts = _lane(monkeypatch, tmp_path)
    runs = iter([(2, "boom"), (1, RED)])
    assert builder_suite.canary(root, lambda sha: next(runs))["new"] == ["tests/test_a.py::test_x", "tests/test_b.py::test_y"] and len(steps) == 1


def test_a_write_into_the_real_state_dir_fails_the_session_as_a_named_case(tmp_path):
    """#8033: the suite passed 2432 and conftest failed the session on a stray journal.jsonl in the real state dir, naming no case:
    the canary read `builder-suite: no result`. The hygiene failure is now one `ERROR <file>::<case>` line the canary names."""
    import shutil
    import sys
    from fichero_builder import ci
    proj = tmp_path / "proj"
    (proj / "tests").mkdir(parents=True)
    shutil.copy(Path(__file__).with_name("conftest.py"), proj / "tests" / "conftest.py")
    (proj / "tests" / "test_w.py").write_text("from conftest import REAL_STATE\n\ndef test_w():\n    REAL_STATE.mkdir(parents=True, exist_ok=True)\n    (REAL_STATE / 'journal.jsonl').write_text('x')\n")
    home = tmp_path / "home"
    home.mkdir()
    r = subprocess.run([sys.executable, "-B", "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd=proj, capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(home), "PYTHONPATH": str(ROOT / "fichero-builder")})
    assert r.returncode == 1, r.stdout + r.stderr
    assert ci.failing(r.stdout) == ["tests/conftest.py::real_state_dir_hygiene"]
