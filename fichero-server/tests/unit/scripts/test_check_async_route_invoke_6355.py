"""Unit tests for scripts/check_async_route_invoke.py (#6355): no `async def` under
`fichero-server/src/fichero_server/api/` calls `registry.invoke(` in its own body, because
the synchronous action would run on the event loop. The known sites are a shrink-only baseline.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
_SCRIPT = _REPO / "scripts" / "check_async_route_invoke.py"
_SPEC = importlib.util.spec_from_file_location("check_async_route_invoke", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)  # type: ignore[attr-defined]


def _scan_source(tmp_path: Path, source: str) -> set[str]:
    (tmp_path / "routes.py").write_text(source, encoding="utf-8")
    return {fn for _file, fn in _mod.scan(tmp_path)}


def test_an_async_def_that_calls_registry_invoke_is_found(tmp_path):
    source = """
async def create_note(request, db):
    return registry.invoke(db, "note.create", request, ctx)
"""
    assert _scan_source(tmp_path, source) == {"create_note"}


def test_a_plain_def_calling_registry_invoke_is_not_found(tmp_path):
    source = """
def create_note(request, db):
    return registry.invoke(db, "note.create", request, ctx)
"""
    assert _scan_source(tmp_path, source) == set()


def test_an_async_def_that_hands_invoke_to_a_thread_is_not_found(tmp_path):
    source = """
async def create_note(request, db):
    return await asyncio.to_thread(registry.invoke, db, "note.create", request, ctx)
"""
    assert _scan_source(tmp_path, source) == set()


def test_a_nested_plain_def_does_not_make_its_async_parent_a_site(tmp_path):
    source = """
async def handler(request, db):
    def worker():
        return registry.invoke(db, "note.create", request, ctx)
    return await run_in_threadpool(worker)
"""
    assert _scan_source(tmp_path, source) == set()


def test_the_repository_matches_its_baseline():
    # The ratchet: every known site is in the baseline, and every baseline entry is still a site.
    assert _mod.main([]) == 0
