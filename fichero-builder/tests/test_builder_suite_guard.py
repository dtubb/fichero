"""velocity-fix/builder-suite-guard: five builder tests sat red on integration because no train ran the builder suite for a diff that
touched harness.toml or the builder's non-test files, and no one saw a hand edit of harness.toml. Item 1: the train runs the
whole builder suite for such a diff, and a builder test id is placed."""
from pathlib import Path

from fichero_builder import check_tool

ROOT = Path(__file__).resolve().parents[2]
SUITE = "fichero-builder/tests"


def test_a_diff_touching_harness_toml_or_any_builder_file_runs_the_whole_builder_suite():
    cfg = check_tool.load(ROOT)
    for f in ("harness.toml", "fichero-builder/fichero_builder/train.py", "fichero-builder/agents/x.md", "fichero-builder/prompts/p.md",
              "fichero-builder/pyproject.toml", "fichero-builder/tests/test_train.py"):
        assert SUITE in check_tool._whole_tests([f], cfg), f
    assert SUITE not in check_tool._whole_tests(["docs/x.md"], cfg)


def test_rerun_files_places_a_builder_test_id_whatever_dirs_the_diff_maps_to(tmp_path, monkeypatch):
    """The train's search named `test_x.py` while the step's own dirs held no builder suite: "NOT RUN: no whole-tests dir or tree path holds"."""
    (tmp_path / "fichero-builder" / "tests").mkdir(parents=True)
    (tmp_path / "fichero-builder" / "tests" / "test_x.py").write_text("def test_t(): pass\n")
    ran = []
    monkeypatch.setattr(check_tool, "whole_tests_rung", lambda tree, d, cfg, t, fs=(): ran.append((d, tuple(fs))) or {"ok": True})
    monkeypatch.setattr(check_tool, "pytest_rung", lambda tree, fs, cfg, t: ran.append(("root", tuple(fs))) or {"ok": True})
    cfg = check_tool.load(ROOT)
    for cid in ("test_x.py::test_t", "tests/test_x.py::test_t", "fichero-builder/tests/test_x.py::test_t"):
        ran.clear()
        r = check_tool.rerun_files(tmp_path, ("docs/other",), [cid], cfg, 60)
        assert r["unplaced"] == [] and r["ok"], cid
        assert len(ran) == 1, (cid, ran)
