"""local.check red-on-base: a red head run is judged by the failing test ids on head and on base, never by the output tail.
Replays of alerts 3609 (the known-broken footer, no failing id), 3605 (a pytest rm_rf OSError warning, no failing id) and a real
head-only failure under the same footer."""
import json

import pytest

from fichero_builder import check_tool, journal
from fichero_builder.check_tool import Config

FILE = "fichero-server/tests/unit/test_a.py"
FOOTER = ("====================== KNOWN BROKEN, SPECIFIED, NOT FIXED ======================\n"
          "9 tests describe behaviour the code does not have yet\n")
OLD, REAL = f"{FILE}::test_old", f"{FILE}::test_real"


def head_row(*, ids=(), out="1 passed in 0.1s", rc=1):
    lines = "".join(f"FAILED {i} - assert False\n" for i in ids)
    return {"ok": False, "exit_code": rc, "timed_out": False, "stdout_tail": FOOTER + lines + out, "stderr_tail": "", "name": "pytest"}


@pytest.fixture
def env(monkeypatch, tmp_path):
    rows, heads, base_calls, kept = [], [], [], {"base_failing": set()}
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(journal, "append", lambda event, **k: rows.append({"event": event, **k}))
    monkeypatch.setattr(check_tool, "_git", lambda *a, **k: {"ok": True, "stdout_tail": "abc\n", "stderr_tail": ""})
    monkeypatch.setattr(check_tool, "_lines", lambda *a, **k: [])
    monkeypatch.setattr(check_tool, "already_built_files", lambda *a, **k: set())
    monkeypatch.setattr(check_tool, "data_only", lambda *a, **k: False)
    monkeypatch.setattr(check_tool, "_mkdtemp", lambda *a, **k: str(tmp_path / "base"))

    def green(tree, files, whole, cfg, t):  # the next scripted head row, minus what DESELECT leaves out
        heads.append(tuple(check_tool.DESELECT[0]))
        return heads_in.pop(0)
    heads_in = []

    def pytest_rung(root, files, cfg=None, timeout_s=0):
        base_calls.append(list(files))
        if any("::" in f for f in files):  # the id judge
            out = "".join(f"FAILED {i} - assert False\n" for i in files if i in kept["base_failing"])
            return {"ok": not out, "stdout_tail": out + "FILE-RESULTS {}"}
        return {"ok": False, "stdout_tail": "FILE-RESULTS " + json.dumps({f: "failed" for f in files})}  # the new test is red on base
    monkeypatch.setattr(check_tool, "green_runs", green)
    monkeypatch.setattr(check_tool, "pytest_rung", pytest_rung)
    return rows, heads, heads_in, base_calls, kept, tmp_path


def run(tmp_path):
    return check_tool.red_on_base(tmp_path, "a" * 40, "h" * 40, [FILE], Config())


def test_a_footer_with_no_failing_id_reruns_once_and_is_not_run_never_a_question(env):
    rows, heads, heads_in, _calls, _kept, tmp_path = env
    heads_in += [head_row(), head_row()]
    r = run(tmp_path)
    assert len(heads) == 2, "rerun once"
    assert r["ok"] and r["not_run"] and "NOT RUN" in r["stdout_tail"] and "exited 1" in r["stdout_tail"]
    assert "needs-approval" not in r["stdout_tail"] + r["stderr_tail"]
    assert any(x["event"] == "check" and x.get("state") == "not-run" for x in rows)


def test_an_rm_rf_oserror_warning_with_no_failing_id_is_not_run_too(env):
    _rows, heads, heads_in, _calls, _kept, tmp_path = env
    warn = "1 passed\nOSError: [Errno 66] Directory not empty: '/tmp/pytest-of-x/garbage-1'\n"
    heads_in += [head_row(out=warn), head_row(out=warn)]
    r = run(tmp_path)
    assert r["ok"] and r["not_run"] and len(heads) == 2


def test_a_rerun_that_comes_back_green_is_green(env):
    _rows, _heads, heads_in, _calls, _kept, tmp_path = env
    heads_in += [head_row(), {"ok": True, "stdout_tail": "2 passed", "name": "pytest"}]
    r = run(tmp_path)
    assert r["ok"] and not r.get("not_run")


def test_a_collection_error_is_a_red_not_a_not_run(env):
    _rows, heads, heads_in, _calls, _kept, tmp_path = env
    heads_in += [head_row(out="ERROR collecting x.py\n1 error in 0.1s")]
    r = run(tmp_path)
    assert not r["ok"] and not r.get("not_run") and len(heads) == 1


def test_a_head_only_failure_under_the_same_footer_is_sent_back_naming_it_with_no_approve(env):
    _rows, _heads, heads_in, calls, _kept, tmp_path = env
    heads_in += [head_row(ids=[REAL], out="1 failed, 1 passed")]
    r = run(tmp_path)
    assert not r["ok"]
    assert "1 failing on head, 0 of them failing on base" in r["stderr_tail"] and REAL in r["stderr_tail"]
    assert "needs-approval" not in r["stderr_tail"]
    assert [REAL] in calls, "the id was run on base"


def test_a_base_run_that_timed_out_is_not_run_never_a_head_only_red(env, monkeypatch):
    """local.reliable.base-not-run-is-not-run (#7307): a base run that timed out or lost its runner names no failing id; that is NOT
    RUN for the whole judgment, never "passes on base", so the head's failure is not reported as the step's own."""
    rows, _heads, heads_in, _calls, _kept, tmp_path = env
    heads_in += [head_row(ids=[REAL], out="1 failed, 1 passed")]
    monkeypatch.setattr(check_tool, "pytest_rung", lambda root, files, cfg=None, timeout_s=0: {"ok": False, "timed_out": True, "stdout_tail": ""})
    r = run(tmp_path)
    assert r["ok"] and r["not_run"] and "NOT RUN" in r["stdout_tail"] and "base" in r["stdout_tail"]
    assert "failing on head" not in r.get("stderr_tail", "")
    assert any(x["event"] == "check" and x.get("state") == "not-run" for x in rows)


def test_a_head_failure_that_also_fails_on_base_is_a_base_red_row_in_base_reds_json_and_the_step_goes_on(env):
    rows, heads, heads_in, _calls, kept, tmp_path = env
    kept["base_failing"] = {OLD}
    heads_in += [head_row(ids=[OLD], out="1 failed"), {"ok": True, "stdout_tail": "3 passed", "name": "pytest"}]
    r = run(tmp_path)
    assert r["ok"] and heads == [(), (OLD,)], "head runs again without the base red, so a head-only failure behind it still shows"
    assert any(x["event"] == "base-red" and x["cases"] == [OLD] for x in rows)
    assert OLD in json.loads((tmp_path / "pytest-base-reds.json").read_text())
    assert not (tmp_path / "base-reds.json").exists(), "the train's Swift file is not this rung's"
    assert OLD in r["stdout_tail"]


def test_a_head_only_failure_behind_a_base_red_is_found_on_the_rerun(env):
    _rows, heads, heads_in, _calls, kept, tmp_path = env
    kept["base_failing"] = {OLD}
    heads_in += [head_row(ids=[OLD], out="1 failed"), head_row(ids=[REAL], out="1 failed")]
    r = run(tmp_path)
    assert not r["ok"] and "2 failing on head, 1 of them failing on base" in r["stderr_tail"] and REAL in r["stderr_tail"]
