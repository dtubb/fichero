"""The guards rung reports a guard's own `not run:` line as NOT RUN, never as a plain result (#8707; spec
dev-workflows.quality.rung-not-run-is-truthful, building-fichero-locally.md)."""
from fichero_builder import check_tool


def _tree(tmp_path, guards: dict[str, str]):
    (tmp_path / "scripts").mkdir()
    for g in guards:
        (tmp_path / "scripts" / f"{g}.py").write_text("print('ok')\n")
    return tmp_path


def test_a_guard_that_prints_not_run_sets_the_rung_not_run(tmp_path, monkeypatch):
    root = _tree(tmp_path, {"check_swiftlint_ratchet": "", "check_plain": ""})
    out = {"check_swiftlint_ratchet": "not run: swiftlint is not on PATH\n", "check_plain": "all clear\n"}
    monkeypatch.setattr(check_tool, "_run", lambda name, *a, **k: {"ok": True, "exit_code": 0, "timed_out": False, "stdout_tail": out[name], "stderr_tail": "", "name": name, "argv": ["python3", "-I", "-c", "code"]})
    monkeypatch.setattr(check_tool, "_remote_guard_batch", lambda away, root, cfg: {})
    cfg = check_tool.Config(guard_glob="scripts/check_*.py")

    r = check_tool.guards(root, cfg)

    assert r.get("not_run") is True, "a guard's `not run:` line must mark the rung not run"
    assert check_tool.rung_not_run(r), "the ladder row must read NOT RUN, never a plain green"
    assert "NOT RUN" in r["reason"] and "check_swiftlint_ratchet" in r["reason"]


def test_a_guard_with_no_not_run_line_leaves_the_rung_a_plain_result(tmp_path, monkeypatch):
    root = _tree(tmp_path, {"check_plain": ""})
    monkeypatch.setattr(check_tool, "_run", lambda name, *a, **k: {"ok": True, "exit_code": 0, "timed_out": False, "stdout_tail": "all clear\n", "stderr_tail": "", "name": name})
    monkeypatch.setattr(check_tool, "_remote_guard_batch", lambda away, root, cfg: {})
    r = check_tool.guards(root, check_tool.Config(guard_glob="scripts/check_*.py"))

    assert r["ok"] is True
    assert not r.get("not_run") and not check_tool.rung_not_run(r)


def test_a_since_guard_that_prints_not_run_sets_the_rung_not_run(tmp_path, monkeypatch):
    """The --since swiftlint ratchet runs in since_guards, not in guards(): its `not run:` line must mark that rung."""
    cfg = check_tool.Config(since_guards={"scripts/check_swiftlint_warning_ratchet.py": "fichero/"})
    monkeypatch.setattr(check_tool, "_run", lambda name, *a, **k: {"ok": True, "exit_code": 0, "timed_out": False, "stdout_tail": "not run: no swiftlint\n", "stderr_tail": "", "name": name, "argv": ["python3", "-I", "-c", "code"]})  # the real row shape: argv is the interpreter's

    r = check_tool.since_guards(tmp_path, "base", ["fichero/x.swift"], cfg)

    assert r["ok"] is True and r.get("not_run") is True
    assert check_tool.rung_not_run(r) and "NOT RUN" in r["reason"] and "check_swiftlint_warning_ratchet" in r["reason"]


def test_a_red_guard_beside_a_not_run_guard_keeps_the_rung_red(tmp_path, monkeypatch):
    """A real red must reach the train as a red: not_run stays unset when any guard failed (train.py reads not_run and not ok as infra)."""
    root = _tree(tmp_path, {"check_broken": "", "check_swiftlint_ratchet": ""})
    rows = {"check_broken": {"ok": False, "exit_code": 1, "stdout_tail": "FAIL: bad\n"},
            "check_swiftlint_ratchet": {"ok": True, "exit_code": 0, "stdout_tail": "not run: swiftlint is not on PATH\n"}}
    monkeypatch.setattr(check_tool, "_run", lambda name, *a, **k: {"timed_out": False, "stderr_tail": "", "name": name, "argv": ["python3", "-I", "-c", "code"], **rows[name]})
    monkeypatch.setattr(check_tool, "_remote_guard_batch", lambda away, root, cfg: {})

    r = check_tool.guards(root, check_tool.Config(guard_glob="scripts/check_*.py"))

    assert r["ok"] is False
    assert not r.get("not_run") and not check_tool.rung_not_run(r)
    assert "check_swiftlint_ratchet" in r["reason"] and "printed 'not run:'" in r["reason"]


def test_the_retry_takes_only_a_fit_runner_and_none_fit_is_not_run(monkeypatch):
    """#8722: the one retry of a Swift run goes only to a runner the router's fit test passes; with none, it is NOT RUN.
    Behaviour: local.reliable.retry-only-on-a-fit-runner."""
    import time
    from dataclasses import replace
    cfg = replace(check_tool.Config(), build_remote="imac:~/g", build_remotes=(), remotes=("imac:~/g", "m4:~/g"))
    def down(host: str) -> dict:  # a fresh row (refusal reads an unstamped row as no row): the runner is unreachable
        return {"runner": f"{host}:~/g", "reachable": False, "detail": "down", "at": time.time()}

    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"m4:~/g": down("m4"), "imac:~/g": down("imac")})
    assert check_tool.other_runner(cfg) == ""
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"m4:~/g": down("m4")})
    assert check_tool.other_runner(cfg) == "imac:~/g"


def _fit_row(host, gui):
    """A fresh row that passes every runner_unfit test; `gui` is the console reading the Swift retry reads."""
    import time
    return {"runner": f"{host}:~/g", "reachable": True, "load": 1, "cores": 8, "free_ram_gb": 64, "free_gb": 1000,
            "swap_mb": 0, "at": time.time(), "gui": gui}


def test_a_swift_retry_with_one_routed_host_never_goes_to_a_runner_with_no_gui_session(monkeypatch):
    """#8722 (local.reliable.retry-only-on-a-fit-runner): the router kept one host, that host is NOT RUN, and the other host has
    no GUI session: the Swift retry (a GUI run) goes nowhere."""
    from dataclasses import replace
    cfg = replace(check_tool.Config(), build_remote="imac:~/g", build_remotes=("imac:~/g",), remotes=("imac:~/g", "m4:~/g"))
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"imac:~/g": _fit_row("imac", True), "m4:~/g": _fit_row("m4", False)})
    assert check_tool.other_runner(cfg, skip={"imac:~/g"}, gui=True) == ""


def test_a_swift_retry_takes_the_other_routed_host_only_when_its_console_is_unlocked(monkeypatch):
    """#8722: with both hosts routed, the Swift retry takes the other one only when its row says its console is unlocked."""
    from dataclasses import replace
    cfg = replace(check_tool.Config(), build_remote="imac:~/g", build_remotes=("imac:~/g", "m4:~/g"), remotes=("imac:~/g", "m4:~/g"))
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"imac:~/g": _fit_row("imac", True), "m4:~/g": _fit_row("m4", False)})
    assert check_tool.other_runner(cfg, gui=True) == ""
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"imac:~/g": _fit_row("imac", True), "m4:~/g": _fit_row("m4", True)})
    assert check_tool.other_runner(cfg, gui=True) == "m4:~/g"
