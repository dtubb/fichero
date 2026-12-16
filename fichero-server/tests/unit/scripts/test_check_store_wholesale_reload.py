"""Unit tests for scripts/check_store_wholesale_reload.py (pins the
spec: observable-data-layer, the no-wholesale-list-rerender rule, #4824).
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_store_wholesale_reload.py"
_SPEC = importlib.util.spec_from_file_location("check_store_wholesale_reload", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)  # type: ignore[attr-defined]


STORE_WITH_RELOAD_ON_DELETE = """
import Observation

@Observable
final class ThingStore {
    private(set) var items: [Thing] = []

    func delete(_ thing: Thing) async {
        await service.delete(thing.id)
        await reload()
    }

    func reload() async {
        items = try await service.getThings()
    }
}
"""

STORE_WITH_WHOLESALE_REASSIGN_ON_UPDATE = """
@Observable
final class ThingStore {
    private(set) var items: [Thing] = []

    func update(_ thing: Thing) async {
        let updated = try await service.update(thing)
        items = service.items
    }
}
"""

STORE_WITH_CORRECT_SPLICE = """
@Observable
final class ThingStore {
    private(set) var items: [Thing] = []

    func update(_ thing: Thing) async {
        let updated = try await service.update(thing)
        if let index = items.firstIndex(where: { $0.id == updated.id }) {
            items[index] = updated
        }
    }

    func append(_ thing: Thing) {
        items.append(thing)
    }

    func remove(_ id: String) {
        items.removeAll { $0.id == id }
    }
}
"""

STORE_WITH_MULTILINE_SIGNATURE = """
@Observable
final class ThingStore {
    private(set) var items: [Thing] = []

    func addThing(
        name: String,
        tags: [String] = []
    ) async -> Thing? {
        let result = await service.add(name: name, tags: tags)
        if result != nil { items = service.items }
        return result
    }
}
"""

STORE_WITH_GET_METHOD_THAT_REASSIGNS = """
@Observable
final class ThingStore {
    private(set) var items: [Thing] = []

    func getThing(_ id: String) async -> Thing? {
        items = try await service.getThings()
        return items.first { $0.id == id }
    }
}
"""

STORE_WITH_PRIVATE_HELPER_THAT_REASSIGNS = """
@Observable
final class ThingStore {
    private(set) var items: [Thing] = []

    private func refreshInternal() async {
        items = try await service.getThings()
    }
}
"""

NOT_A_STORE_CLASS = """
@Observable
final class ThingHelper {
    private(set) var items: [Thing] = []

    func delete(_ thing: Thing) async {
        await reload()
    }

    func reload() async {}
}
"""


def _write(tmp_path: Path, source: str, name: str = "ThingStore.swift") -> Path:
    root = tmp_path / "fichero" / "fichero" / "Models"
    root.mkdir(parents=True, exist_ok=True)
    path = root / name
    path.write_text(source, encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(_mod, "ROOT", tmp_path / "fichero" / "fichero")
    monkeypatch.setattr(_mod, "ALLOWLIST_PATH", tmp_path / "allowlist.json")
    return tmp_path


def test_fires_on_reload_call_inside_delete(tmp_path):
    _write(tmp_path, STORE_WITH_RELOAD_ON_DELETE)
    _, findings = _mod.scan_tree()
    assert any(f["method"] == "delete" for f in findings)


def test_fires_on_whole_array_reassignment_in_update(tmp_path):
    _write(tmp_path, STORE_WITH_WHOLESALE_REASSIGN_ON_UPDATE)
    _, findings = _mod.scan_tree()
    assert any(f["method"] == "update" for f in findings)


def test_does_not_fire_on_index_splice_append_or_remove_all(tmp_path):
    _write(tmp_path, STORE_WITH_CORRECT_SPLICE)
    _, findings = _mod.scan_tree()
    assert findings == []


def test_does_not_fire_inside_load_or_reload_itself(tmp_path):
    _write(tmp_path, STORE_WITH_RELOAD_ON_DELETE)
    _, findings = _mod.scan_tree()
    assert not any(f["method"] == "reload" for f in findings)


def test_handles_multiline_function_signature(tmp_path):
    """A `func` whose parameter list spans several lines before the opening
    `{` must still have its BODY scanned — the brace-depth walk has to find
    the real opening brace, not assume it's on the `func` line."""
    _write(tmp_path, STORE_WITH_MULTILINE_SIGNATURE)
    _, findings = _mod.scan_tree()
    assert any(f["method"] == "addThing" for f in findings)


def test_fires_on_get_method_that_reassigns_wholesale(tmp_path):
    """The rule is STRUCTURAL, not lexical (#4824): a `get…` accessor has no
    add/create/update/delete/rename/move/promote/apply verb in its name, but it
    reassigns the store's array exactly like a named mutator would — this is
    exactly the shape that let `AnnotationStore.getAnnotation` slip past the
    old verb-list check."""
    _write(tmp_path, STORE_WITH_GET_METHOD_THAT_REASSIGNS)
    _, findings = _mod.scan_tree()
    assert any(f["method"] == "getThing" for f in findings)


def test_does_not_fire_inside_a_private_helper(tmp_path):
    """A `private func` isn't a mutation surface by itself — whatever
    public/internal method calls it is what should be scanned and flagged."""
    _write(tmp_path, STORE_WITH_PRIVATE_HELPER_THAT_REASSIGNS)
    _, findings = _mod.scan_tree()
    assert findings == []


def test_does_not_fire_on_a_non_store_class(tmp_path):
    _write(tmp_path, NOT_A_STORE_CLASS, name="ThingHelper.swift")
    _, findings = _mod.scan_tree()
    assert findings == []


def test_zero_stores_found_fails(tmp_path, capsys):
    # No files written — an empty Models/ dir.
    (tmp_path / "fichero" / "fichero" / "Models").mkdir(parents=True)
    rc = _mod.check()
    assert rc == 2


def test_a_violation_entry_fails(tmp_path, capsys):
    """#7261: the allowlist holds by-design entries only. A real finding listed as a `violation`, with its reason and
    its issue, no longer passes: the method is fixed to splice, not listed."""
    _write(tmp_path, STORE_WITH_RELOAD_ON_DELETE)
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": str(tmp_path / "fichero" / "fichero" / "Models" / "ThingStore.swift"),
         "method": "delete", "class": "violation", "reason": "known, tracked", "issue": 9999},
    ]), encoding="utf-8")
    assert _mod.check() == 1
    assert "`violation` entry is refused" in capsys.readouterr().out


def test_real_allowlist_holds_only_by_design_entries():
    real = json.loads((_SCRIPT.parent / "store_wholesale_reload_allowlist.json").read_text(encoding="utf-8"))
    assert [(e["file"], e["method"]) for e in real if e["class"] != "by-design"] == []


def test_stale_single_item_verb_entry_fails(tmp_path, capsys):
    """A stale entry fails for being stale: a by-design entry on a single-item verb, with a reason that names
    the list-identity axis, is refused once its method no longer occurs."""
    _write(tmp_path, STORE_WITH_CORRECT_SPLICE)  # no findings at all
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": "fichero/fichero/Models/Gone.swift", "method": "delete",
         "class": "by-design", "reason": "by-design: this replaces the list because the SCOPE changed"},
    ]), encoding="utf-8")
    assert _mod.check() == 1
    assert "no longer occurs" in capsys.readouterr().out


def test_missing_class_field_fails(tmp_path):
    _write(tmp_path, STORE_WITH_RELOAD_ON_DELETE)
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": str(tmp_path / "fichero" / "fichero" / "Models" / "ThingStore.swift"),
         "method": "delete", "reason": "known, tracked", "issue": 9999},
    ]), encoding="utf-8")
    assert _mod.check() == 1


def test_violation_entry_without_issue_fails(tmp_path):
    _write(tmp_path, STORE_WITH_RELOAD_ON_DELETE)
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": str(tmp_path / "fichero" / "fichero" / "Models" / "ThingStore.swift"),
         "method": "delete", "class": "violation", "reason": "known, tracked"},
    ]), encoding="utf-8")
    assert _mod.check() == 1


def test_by_design_entry_passes_and_is_not_counted_as_debt(tmp_path, capsys):
    """A method that legitimately replaces the whole list because the list's
    own SCOPE changed (no prior item to splice against) passes when correctly
    reasoned, and the summary must not count it toward violation debt."""
    _write(tmp_path, STORE_WITH_WHOLESALE_REASSIGN_ON_UPDATE, name="ThingStore.swift")
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": str(tmp_path / "fichero" / "fichero" / "Models" / "ThingStore.swift"),
         "method": "update", "class": "by-design",
         "reason": "by-design: this replaces the list because the SCOPE changed"},
    ]), encoding="utf-8")
    assert _mod.check() == 0
    out = capsys.readouterr().out
    assert "0 violation(s) [DEBT]" in out
    assert "1 by-design" in out


def test_by_design_entry_without_reason_fails(tmp_path):
    _write(tmp_path, STORE_WITH_WHOLESALE_REASSIGN_ON_UPDATE, name="ThingStore.swift")
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": str(tmp_path / "fichero" / "fichero" / "Models" / "ThingStore.swift"),
         "method": "update", "class": "by-design", "reason": ""},
    ]), encoding="utf-8")
    assert _mod.check() == 1


def test_by_design_on_single_item_verb_without_justification_fails(tmp_path):
    """A method NAMED like a single-item mutator (starts with update/delete/…)
    cannot be laundered into `by-design` just by a bare, unjustified reason —
    the reason must name the list-identity axis (scope/query/sort/resync)."""
    _write(tmp_path, STORE_WITH_WHOLESALE_REASSIGN_ON_UPDATE, name="ThingStore.swift")
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": str(tmp_path / "fichero" / "fichero" / "Models" / "ThingStore.swift"),
         "method": "update", "class": "by-design", "reason": "this is fine, trust me"},
    ]), encoding="utf-8")
    assert _mod.check() == 1


def test_stale_by_design_entry_fails(tmp_path):
    _write(tmp_path, STORE_WITH_CORRECT_SPLICE)  # no findings at all
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": "fichero/fichero/Models/Gone.swift", "method": "setScope",
         "class": "by-design", "reason": "by-design: scope change, no longer exists"},
    ]), encoding="utf-8")
    assert _mod.check() == 1


def test_allowlist_entry_without_reason_fails(tmp_path):
    _write(tmp_path, STORE_WITH_RELOAD_ON_DELETE)
    _mod.ALLOWLIST_PATH.write_text(json.dumps([
        {"file": str(tmp_path / "fichero" / "fichero" / "Models" / "ThingStore.swift"),
         "method": "delete", "class": "violation", "reason": "", "issue": 9999},
    ]), encoding="utf-8")
    assert _mod.check() == 1


class TestNamingAReloadIsNotCallingOne:
    """A leading-dot member expression is a value, not a call (2026-09-27).

    `SegmentStore.plan` is a pure function that decides what to do and returns
    `.reload(documentIds:)` for the document-level case, with the doing kept
    separate so "those items and no others" is testable as a CHOICE rather than as
    a fetch that happened to be right (#4954). The check read that `return` as a
    wholesale reload inside a mutator and failed — punishing exactly the separation
    this rule exists to encourage.

    In Swift `.reload(x)` with nothing before the dot is an implicit member lookup:
    an enum case or a static member, never a method on a store. `store.reload(x)`
    keeps its receiver and is a call. That is the whole distinction, and the second
    half of these cases is what stops the mask from swallowing real calls.
    """

    def test_returning_an_enum_case_is_not_a_call(self):
        assert not _mod._has_reload_call("return .reload(documentIds: documents)")
        assert not _mod._has_reload_call("return .patch(segmentIds: ids)")

    def test_an_enum_case_in_a_collection_or_comparison_is_not_a_call(self):
        assert not _mod._has_reload_call('let x = [.reload(a), .patch(b)]')
        assert not _mod._has_reload_call('plan == .reload(documentIds: ["d"])')

    def test_a_real_call_still_counts_however_it_is_spelled(self):
        for line in (
            "await loadModels()",
            "self.reload()",
            "await store.reload(force: true)",
            "await refresh()",
            "scheduleReload()",
        ):
            assert _mod._has_reload_call(line), line

    def test_a_word_merely_containing_load_is_still_not_a_call(self):
        """The pre-existing camelCase care, kept: `downloadModel` starts with `down`."""
        assert not _mod._has_reload_call("downloadModel(type: t)")

    def test_the_repo_passes_with_every_finding_accounted_for(self):
        """If this fails, a store gained a wholesale reload — or the mask went wide."""
        import subprocess
        import sys
        from pathlib import Path

        root = Path(__file__).resolve().parents[4]
        result = subprocess.run(
            [sys.executable, "scripts/check_store_wholesale_reload.py"],
            cwd=root, capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr


def test_real_allowlist_holds_no_apply_entry():
    """Every store applies change events by splicing the named rows; none may reload wholesale from `apply`."""
    real = json.loads((_SCRIPT.parent / "store_wholesale_reload_allowlist.json").read_text(encoding="utf-8"))
    assert [e["file"] for e in real if e["method"] == "apply"] == []
