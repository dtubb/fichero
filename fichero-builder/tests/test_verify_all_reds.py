"""local.verify.all-reds-at-once (#7410): `verify-all --full` runs every package and whole-tests dir to the end and lists every red."""
from fichero_builder import check_tool

CFG = check_tool.Config()


def _fakes(monkeypatch, red):
    ran = []
    monkeypatch.setattr(check_tool, "pytest_rung", lambda tree, fs, cfg, t, all_reds=False: ran.append(("pkg", fs[0], all_reds)) or
                        {"argv": [fs[0]], "exit_code": int(fs[0] in red), "ok": fs[0] not in red, "seconds": 0, "stdout_tail": f"FAILED {fs[0]}::t" if fs[0] in red else "", "stderr_tail": ""})
    monkeypatch.setattr(check_tool, "whole_tests_rung", lambda tree, d, cfg, t: ran.append(("whole", d)) or
                        {"argv": [d], "exit_code": int(d in red), "ok": d not in red, "seconds": 0, "stdout_tail": f"FAILED {d}::t" if d in red else "", "stderr_tail": ""})
    return ran


def test_reds_in_three_dirs_are_all_reported_in_one_verify_run_and_a_ladder_run_still_stops_at_the_first(monkeypatch):
    red = {"a/tests/test_a.py", "b/tests/test_b.py", "w/tests"}
    files, whole = ["a/tests/test_a.py", "b/tests/test_b.py", "c/tests/test_c.py"], ("w/tests", "z/tests")
    ran = _fakes(monkeypatch, red)
    r = check_tool.green_runs("t", files, whole, CFG, 1, all_reds=True)
    assert [x["argv"][0] for x in r["runs"] if not x["ok"]] == ["a/tests/test_a.py", "b/tests/test_b.py", "w/tests"]
    assert len(r["runs"]) == 5 and r["complete"] and not r["ok"] and all(x[2] for x in ran if x[0] == "pkg")
    ran.clear()
    r = check_tool.green_runs("t", files, whole, CFG, 1)
    assert len(r["runs"]) == 1 and not r["complete"], "the ladder's default keeps its fail-fast"


def test_the_engine_shaped_run_has_no_x_when_every_red_is_wanted():
    assert "'-x'" in check_tool.pytest_argv("/r", ["a/tests/t.py"], CFG)[-1]  # the argv is `python -I -c <script>`; the pytest args sit in the script
    assert "'-x'" not in check_tool.pytest_argv("/r", ["a/tests/t.py"], CFG, all_reds=True)[-1]


def test_verify_asks_for_every_red(monkeypatch):
    import inspect

    from fichero_builder import verify
    assert "all_reds=True" in inspect.getsource(verify.verify)
