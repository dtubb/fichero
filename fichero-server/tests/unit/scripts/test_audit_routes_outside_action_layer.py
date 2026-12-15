"""fichero-server/scripts/audit_routes_outside_action_layer.py: the generated inventory of mutating route handlers
outside the action layer, over the whole route tree (#4084). It reads the scan of scripts/check_routes_use_action_layer.py.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[4]
_SCRIPT = _REPO / "fichero-server" / "scripts" / "audit_routes_outside_action_layer.py"
_SPEC = importlib.util.spec_from_file_location("audit_routes_outside_action_layer", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)  # type: ignore[attr-defined]

_REAL_AUDIT_ROOT = _mod.AUDIT_ROOT
_REAL_ALLOWLIST = _mod.check.ALLOWLIST_PATH
_REAL_BASELINE = _mod.BASELINE_PATH

BARE = '''
from fastapi import APIRouter, Depends

router = APIRouter()


@router.post("/thing")
async def create_thing(body: dict, db=Depends(get_db)):
    thing = Thing(**body)
    db.save(thing)
    return thing
'''

WRAPPED = '''
from fastapi import APIRouter, Depends

router = APIRouter()


@router.post("/wrapped")
async def create_wrapped(body: dict, db=Depends(get_db), ctx=Depends(action_context)):
    return registry.invoke(db, "thing.create", body, ctx)
'''

READS = '''
from fastapi import APIRouter, Depends

router = APIRouter()


@router.get("/thing/{thing_id}")
async def get_thing(thing_id: str, db=Depends(get_db)):
    return db.get(Thing, thing_id)
'''


@pytest.fixture
def routes(tmp_path, monkeypatch):
    root = tmp_path / "routes"
    (root / "workflow").mkdir(parents=True)
    monkeypatch.setattr(_mod, "AUDIT_ROOT", root)
    monkeypatch.setattr(_mod.check, "ALLOWLIST_PATH", tmp_path / "allowlist.json")
    monkeypatch.setattr(_mod, "BASELINE_PATH", tmp_path / "baseline.json")
    monkeypatch.setattr(_mod, "CLASSES_PATH", tmp_path / "classes.json")
    _mod.CLASSES_PATH.write_text("[]", encoding="utf-8")
    return root


def test_audit_lists_a_bare_handler_outside_the_two_guarded_packages(routes, capsys):
    (routes / "workflow" / "bare.py").write_text(BARE, encoding="utf-8")
    (routes / "workflow" / "wrapped.py").write_text(WRAPPED, encoding="utf-8")
    (routes / "workflow" / "reads.py").write_text(READS, encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py"]) == 0
    out = capsys.readouterr().out
    assert "bare.py" in out and "create_thing" in out
    assert "[unreviewed]" in out
    assert "create_wrapped" not in out
    assert "get_thing" not in out
    assert "1 of 2 mutating handler(s)" in out


def test_audit_says_what_the_allowlist_says_about_a_reviewed_handler(routes, capsys):
    path = routes / "workflow" / "bare.py"
    path.write_text(BARE, encoding="utf-8")
    _mod.check.ALLOWLIST_PATH.write_text(json.dumps([{
        "file": str(path), "function": "create_thing", "class": "by-design", "reason": "read-only probe",
    }]), encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py"]) == 0
    out = capsys.readouterr().out
    assert "[by-design: read-only probe]" in out
    assert "[unreviewed]" not in out


def test_audit_of_the_real_tree_names_every_allowlisted_handler(monkeypatch, capsys):
    monkeypatch.chdir(_REPO)
    assert _mod.AUDIT_ROOT == _REAL_AUDIT_ROOT

    assert _mod.main(["audit_routes_outside_action_layer.py"]) == 0
    out = capsys.readouterr().out
    allowlist = json.loads((_REPO / _REAL_ALLOWLIST).read_text(encoding="utf-8"))
    assert allowlist, "the real allowlist is empty: this case would prove nothing"
    for entry in allowlist:
        assert any(entry["file"] in line and f" {entry['function']} " in line for line in out.splitlines()), entry


def test_an_argument_is_a_usage_error():
    assert _mod.main(["audit_routes_outside_action_layer.py", "--nope"]) == 2


def _key(path, function):
    return {"file": str(path), "function": function}


def test_the_ratchet_fails_on_a_handler_that_is_neither_classed_nor_in_the_baseline(routes, capsys):
    (routes / "workflow" / "bare.py").write_text(BARE, encoding="utf-8")
    _mod.BASELINE_PATH.write_text("[]", encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 1
    out = capsys.readouterr().out
    assert "create_thing" in out and "not in the baseline" in out


def test_the_ratchet_passes_when_the_baseline_names_the_handler(routes):
    path = routes / "workflow" / "bare.py"
    path.write_text(BARE, encoding="utf-8")
    _mod.BASELINE_PATH.write_text(json.dumps([_key(path, "create_thing")]), encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 0


def test_the_ratchet_fails_on_a_baseline_entry_whose_handler_now_calls_the_registry(routes, capsys):
    path = routes / "workflow" / "wrapped.py"
    path.write_text(WRAPPED, encoding="utf-8")
    _mod.BASELINE_PATH.write_text(json.dumps([_key(path, "create_wrapped")]), encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 1
    assert "remove it from the baseline" in capsys.readouterr().out


def test_the_ratchet_fails_on_a_baseline_entry_the_allowlist_now_classes(routes, capsys):
    path = routes / "workflow" / "bare.py"
    path.write_text(BARE, encoding="utf-8")
    _mod.check.ALLOWLIST_PATH.write_text(json.dumps([{
        "file": str(path), "function": "create_thing", "class": "by-design", "reason": "read-only probe",
    }]), encoding="utf-8")
    _mod.BASELINE_PATH.write_text(json.dumps([_key(path, "create_thing")]), encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 1
    assert "remove it from the baseline" in capsys.readouterr().out


def test_the_ratchet_holds_on_the_real_tree(monkeypatch, capsys):
    monkeypatch.chdir(_REPO)
    baseline = json.loads((_REPO / _REAL_BASELINE).read_text(encoding="utf-8"))
    assert baseline, "the real baseline is empty: this case would prove nothing"

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 0, capsys.readouterr().out


def _classed(path, function, cls="setting", reason="a per-machine setting in the app database, no library row"):
    return {"file": str(path), "function": function, "class": cls, "reason": reason}


def test_a_handler_with_a_recorded_class_and_reason_is_not_unreviewed(routes, capsys):
    path = routes / "workflow" / "bare.py"
    path.write_text(BARE, encoding="utf-8")
    _mod.BASELINE_PATH.write_text("[]", encoding="utf-8")
    _mod.CLASSES_PATH.write_text(json.dumps([_classed(path, "create_thing")]), encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 0, capsys.readouterr().out
    assert _mod.main(["audit_routes_outside_action_layer.py"]) == 0
    out = capsys.readouterr().out
    assert "[setting: a per-machine setting in the app database, no library row]" in out
    assert "[unreviewed]" not in out


@pytest.mark.parametrize("entry", [{"class": "by-design"}, {"class": "setting", "reason": " "}])
def test_the_ratchet_refuses_a_class_outside_the_list_or_one_with_no_reason(routes, capsys, entry):
    path = routes / "workflow" / "bare.py"
    path.write_text(BARE, encoding="utf-8")
    _mod.BASELINE_PATH.write_text("[]", encoding="utf-8")
    _mod.CLASSES_PATH.write_text(json.dumps([{**_classed(path, "create_thing"), **entry}]), encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 1
    assert "create_thing" in capsys.readouterr().out


def test_the_ratchet_fails_on_a_classed_handler_that_now_calls_the_registry(routes, capsys):
    path = routes / "workflow" / "wrapped.py"
    path.write_text(WRAPPED, encoding="utf-8")
    _mod.BASELINE_PATH.write_text("[]", encoding="utf-8")
    _mod.CLASSES_PATH.write_text(json.dumps([_classed(path, "create_wrapped")]), encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 1
    assert "remove its class" in capsys.readouterr().out


def test_the_ratchet_fails_on_a_baseline_entry_that_now_has_a_class(routes, capsys):
    path = routes / "workflow" / "bare.py"
    path.write_text(BARE, encoding="utf-8")
    _mod.BASELINE_PATH.write_text(json.dumps([_key(path, "create_thing")]), encoding="utf-8")
    _mod.CLASSES_PATH.write_text(json.dumps([_classed(path, "create_thing")]), encoding="utf-8")

    assert _mod.main(["audit_routes_outside_action_layer.py", "--check"]) == 1
    assert "remove it from the baseline" in capsys.readouterr().out
