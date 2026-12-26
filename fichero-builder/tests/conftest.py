import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fichero_builder import check_tool, client, journal  # noqa: E402

REAL_STATE = journal.STATE  # the state dir the environment names, read before any test patches it
_BEFORE = set(p.name for p in REAL_STATE.iterdir()) if REAL_STATE.is_dir() else set()


@pytest.fixture(autouse=True)
def own_state_dir(tmp_path_factory, monkeypatch):
    """Every test has its own state dir (test review I4: 34 files never set journal.STATE, so a test read the real `hold-trains` and
    tests left `git-config-*.lock` files there). A test that sets its own STATE still wins: its monkeypatch runs after this one."""
    d = tmp_path_factory.mktemp("state")
    monkeypatch.setattr(journal, "STATE", d)
    monkeypatch.setenv(client.state_env(), str(d))  # subprocesses the tests start
    yield d


@pytest.fixture(autouse=True)
def no_ladder_key():
    """Every test starts with no ladder key in its thread: a test that runs a ladder (`verify`, `build-check`, a train rung) sets
    check_tool._KEY and leaves it, and a later test in the same process saw its heavy lock named "... for build-check fffffffff"."""
    check_tool._KEY[0] = ""


@pytest.fixture(autouse=True)
def no_runner_marks():
    """Every test starts with no runner marked dead or down, nothing alerted, no kept down reason and ladder slot 0 with none held
    (#8561: test_route's least-loaded test failed after test_remote_list left `imac:~/g` in check_tool._DEAD, and three
    test_remote_list tests after test_runner_fallback_8091 left its slot and held set)."""
    from fichero_builder import runner_wait
    check_tool._DEAD.clear(), check_tool._DOWN.clear(), check_tool._ALERTED.clear(), runner_wait.WHY.clear(), check_tool.HELD.clear()
    check_tool.SLOT[0] = 0


@pytest.fixture(autouse=True)
def no_loop_stop():
    """Every test starts with the loop's stop flag clear: test_loop's SIGTERM test (#8562) runs the real stop_loop, which sets
    train.INTERRUPT for the whole process, and every later train in the same xdist worker ended `interrupted` (the base canary at e32ae728e)."""
    from fichero_builder import train
    train.INTERRUPT.clear()


def pytest_collection_modifyitems(config, items):
    """#8091: a test marked macos_only (a macOS tool such as plutil or launchctl) is skipped off macOS with its reason, never deleted;
    the Macs, where the loop runs this suite, still run it."""
    if sys.platform == "darwin":
        return
    for item in items:
        if (mac := item.get_closest_marker("macos_only")) is not None:
            item.add_marker(pytest.mark.skip(reason=f"macos_only: {mac.args[0] if mac.args else 'needs macOS'}"))


def pytest_sessionfinish(session, exitstatus):
    """The real state dir gains no file from the suite. ponytail: top-level names only; a file a test rewrites in place is not seen."""
    if not REAL_STATE.is_dir():
        return
    new = sorted(set(p.name for p in REAL_STATE.iterdir()) - _BEFORE)
    if new:
        print(f"\nthe builder tests wrote into the real state dir {REAL_STATE}: {new[:10]}", file=sys.stderr)
        print(f"ERROR tests/conftest.py::real_state_dir_hygiene - wrote {new[:10]}")  # a named case, so a canary run names it, not "no result"
        session.exitstatus = 1
