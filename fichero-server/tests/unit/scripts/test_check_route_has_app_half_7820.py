"""#7820: every engine route needs an app half a view reaches; a planted route with none fails."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[4] / "scripts"
sys.path.insert(0, str(_SCRIPTS))
_SPEC = importlib.util.spec_from_file_location("check_route_has_app_half", _SCRIPTS / "check_route_has_app_half.py")
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)

SERVICE = "func loadWired() { client.wiredApiWiredGet() }\nfunc loadDead() { client.deadApiDeadGet() }\n"
OPS = [
    _mod.Op("GET /api/wired", "wiredApiWiredGet", "/wired"),
    _mod.Op("GET /api/dead", "deadApiDeadGet", "/dead"),
]


def _reached(view: str) -> set[str]:
    funcs = _mod.split_funcs(SERVICE)
    return _mod.reached_ops(OPS, funcs, view)


def test_a_service_method_no_view_calls_is_not_reached():
    assert _reached("Button { store.loadWired() }") == {"GET /api/wired"}


def test_reach_is_transitive_through_a_store():
    funcs = _mod.split_funcs(SERVICE + "func refresh() { loadWired() }\n")
    assert _mod.reached_ops(OPS, funcs, ".task { refresh() }") == {"GET /api/wired"}


def test_a_planted_route_with_no_app_half_fails():
    new, stale = _mod.judge(OPS, _reached("store.loadWired()"), {}, set(), set())
    assert new == ["GET /api/dead"] and stale == []


def test_a_baseline_entry_that_is_now_reached_is_stale():
    new, stale = _mod.judge(OPS, _reached("store.loadWired() ; store.loadDead()"), {}, {"GET /api/dead"}, set())
    assert new == [] and stale == ["GET /api/dead"]


def test_internal_and_ledger_entries_are_not_gaps():
    not_for_app = {"GET /api/dead": {"class": "not-for-app"}}
    assert _mod.judge(OPS, _reached(""), not_for_app, set(), set())[0] == ["GET /api/wired"]
    tracked = {"GET /api/dead": {"class": "app-todo"}}
    assert _mod.judge(OPS, _reached(""), tracked, set(), set())[0] == ["GET /api/wired"]


def test_the_real_tree_matches_the_baseline_and_self_test_passes():
    for args in ([], ["--self-test"]):
        done = subprocess.run([sys.executable, str(_SCRIPTS / "check_route_has_app_half.py"), *args],
                              capture_output=True, text=True, timeout=300)
        assert done.returncode == 0, done.stdout + done.stderr


def test_a_view_reaches_a_route_through_a_models_init():
    model = (
        "final class ReplaceModel {\n"
        "    convenience init(service: Svc) {\n"
        "        self.init(start: { try await service.startReplace() })\n"
        "    }\n"
        "}\n"
    )
    ops = [_mod.Op("POST /api/replace", "startReplaceApiReplacePost", "/replace")]
    funcs = _mod.split_funcs(model + "func startReplace() { client.startReplaceApiReplacePost() }\n")
    assert _mod.reached_ops(ops, funcs, "ReplaceModel(service: service)") == {"POST /api/replace"}
