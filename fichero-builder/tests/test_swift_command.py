"""#8956 `builder swift build|test [--only <TestClass>]`: a worker's Xcode build or Swift tests on a runner slot; the failure text comes back to the worker."""
from __future__ import annotations

from fichero_builder import __main__ as cli
from fichero_builder import try_run


def _stub_try(monkeypatch, verdict: dict, sent: list):
    """Stands in for the GitHub round trip: records what `builder try` sent and returns a canned result."""
    monkeypatch.setattr(try_run, "request", lambda worktree, state, lane, kind, args, land="": sent.append((kind, list(args))) or "")
    monkeypatch.setattr(try_run, "wait_result", lambda state, lane, head, timeout_s, **kw: dict(verdict, kind=sent[-1][0], args=sent[-1][1]))
    monkeypatch.setattr(try_run, "report", lambda res, log="": f"REPORT {res.get('ok')} {res.get('errors', '')}")
    monkeypatch.setattr(cli.client, "land_branch", lambda root: "integration")


def test_a_swift_compile_error_comes_back_to_the_worker_before_done(tmp_path, monkeypatch, capsys):
    sent: list = []
    _stub_try(monkeypatch, {"ok": False, "errors": "Foo.swift:3:1: error: cannot find 'bar' in scope"}, sent)
    rc = cli.main(["swift", "build", "--root", str(tmp_path), "--state", str(tmp_path / "s")])
    out = capsys.readouterr().out
    assert sent == [("compile", [])]
    assert rc == 1
    assert "cannot find 'bar' in scope" in out


def test_swift_test_with_only_sends_the_named_suite(tmp_path, monkeypatch, capsys):
    sent: list = []
    _stub_try(monkeypatch, {"ok": True}, sent)
    rc = cli.main(["swift", "test", "--only", "ModelTests", "--root", str(tmp_path), "--state", str(tmp_path / "s")])
    assert sent == [("swift-tests", ["FicheroTests/ModelTests"])]
    assert rc == 0


def test_swift_test_without_only_sends_the_whole_target(tmp_path, monkeypatch, capsys):
    sent: list = []
    _stub_try(monkeypatch, {"ok": True}, sent)
    assert cli.main(["swift", "test", "--root", str(tmp_path), "--state", str(tmp_path / "s")]) == 0
    assert sent == [("swift-tests", [])]


def test_a_test_id_that_is_not_a_plain_name_is_refused_before_any_send(tmp_path, monkeypatch, capsys):
    sent: list = []
    _stub_try(monkeypatch, {"ok": True}, sent)
    monkeypatch.setattr(try_run, "request", lambda worktree, state, lane, kind, args, land="": "a bad suite id" if "A;rm" in args[0] else sent.append((kind, list(args))) or "")
    rc = cli.main(["swift", "test", "--only", "A;rm", "--root", str(tmp_path), "--state", str(tmp_path / "s")])
    assert rc == 2
    assert "REFUSED: a bad suite id" in capsys.readouterr().out
    assert sent == []
