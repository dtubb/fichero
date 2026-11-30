"""Spec: docs/contributor_manual/specs/release/platform-floor-and-ci.md (floor.probe-compile-counts-the-gap): the parser, over a build log."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location("floor_probe", ROOT / "scripts" / "floor_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

LOG = """CompileSwift normal arm64 /w/fichero/fichero/Views/Shell/PaneHead/PaneHead.swift
/w/fichero/fichero/Views/Shell/PaneHead/PaneHead.swift:513:20: error: 'glassEffect(_:in:)' is only available in macOS 26.0 or newer
/w/fichero/fichero/Models/EngineReachabilityStore.swift:61:25: error: 'Observations' is only available in macOS 26.0 or newer
/w/fichero/fichero/Views/Shell/PaneHead/PaneHead.swift:513:20: error: 'glassEffect(_:in:)' is only available in macOS 26.0 or newer
/w/fichero/fichero/Foo.swift:9:1: error: cannot find 'x' in scope
** BUILD FAILED **
"""


def test_each_availability_error_is_one_place_and_a_repeat_per_architecture_counts_once():
    places = probe.parse(LOG, "/w")
    assert places == [("fichero/fichero/Views/Shell/PaneHead/PaneHead.swift", 513, "glassEffect(_:in:)", "macOS 26.0"),
                      ("fichero/fichero/Models/EngineReachabilityStore.swift", 61, "Observations", "macOS 26.0")]


def test_a_log_with_no_availability_error_prints_zero_and_exits_zero(tmp_path, capsys):
    log = tmp_path / "build.log"
    log.write_text("** BUILD SUCCEEDED **\n/w/a.swift:1:1: error: cannot find 'x' in scope\n")
    assert probe.main([str(log)]) == 0
    assert capsys.readouterr().out.startswith("0 places")


def test_places_exit_one_with_the_list_and_an_unreadable_log_exits_two(tmp_path, capsys):
    log = tmp_path / "build.log"
    log.write_text(LOG)
    assert probe.main([str(log), "--root", "/w"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("2 places") and "PaneHead.swift:513: glassEffect(_:in:) (needs macOS 26.0)" in out
    assert probe.main([str(tmp_path / "missing.log")]) == 2


def test_markdown_lists_each_place_as_a_table_row(tmp_path, capsys):
    log = tmp_path / "build.log"
    log.write_text(LOG)
    probe.main([str(log), "--markdown", "--root", "/w"])
    assert "| `fichero/fichero/Models/EngineReachabilityStore.swift` | 61 | `Observations` | macOS 26.0 |" in capsys.readouterr().out
