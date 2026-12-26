"""#8187: every file under a tests/fixtures or Tests/Fixtures folder is named by a PROVENANCE.md, or baselined."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
SCRIPT = REPO / "scripts" / "check_fixture_provenance.py"
KNOWN = Path("fichero-server") / "tests" / "fixtures" / "fixture-provenance-known.json"  # outside the pinned scripts/ folder (manager ruling)


def _run(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root)], capture_output=True, text=True, timeout=120)


def _tree(tmp_path: Path, files: dict[str, str], baseline: list[str] = ()) -> Path:
    for rel, body in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body)
    (tmp_path / KNOWN).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / KNOWN).write_text(json.dumps({"files": list(baseline)}))
    return tmp_path


def test_a_fixture_no_note_names_fails(tmp_path):
    done = _run(_tree(tmp_path, {"app/tests/fixtures/page.txt": "x"}))
    assert done.returncode == 1 and "app/tests/fixtures/page.txt" in done.stdout


def test_a_fixture_named_by_the_note_beside_it_passes(tmp_path):
    root = _tree(tmp_path, {"app/Tests/Fixtures/page.txt": "x", "app/Tests/Fixtures/PROVENANCE.md": "- `page.txt`: written here"})
    assert _run(root).returncode == 0


def test_a_fixture_named_by_its_path_in_a_note_above_it_passes(tmp_path):
    root = _tree(tmp_path, {"app/tests/fixtures/deep/page.txt": "x",
                            "app/tests/fixtures/PROVENANCE.md": "- `deep/page.txt`: written here"})
    assert _run(root).returncode == 0


def test_a_note_naming_only_the_bare_name_from_above_does_not_cover_it(tmp_path):
    done = _run(_tree(tmp_path, {"app/tests/fixtures/deep/page.txt": "x",
                                 "app/tests/fixtures/PROVENANCE.md": "- `page.txt`: written here"}))
    assert done.returncode == 1 and "app/tests/fixtures/deep/page.txt" in done.stdout


def test_a_baselined_fixture_passes(tmp_path):
    root = _tree(tmp_path, {"app/tests/fixtures/page.txt": "x"}, ["app/tests/fixtures/page.txt"])
    assert _run(root).returncode == 0


def test_a_baseline_entry_that_is_gone_or_now_noted_fails(tmp_path):
    root = _tree(tmp_path, {"app/tests/fixtures/page.txt": "x", "app/tests/fixtures/PROVENANCE.md": "- `page.txt`: here"},
                 ["app/tests/fixtures/page.txt", "app/tests/fixtures/gone.txt"])
    done = _run(root)
    assert done.returncode == 1
    assert "app/tests/fixtures/page.txt" in done.stdout and "app/tests/fixtures/gone.txt" in done.stdout


def test_the_known_list_is_read_from_the_engine_fixtures_and_a_fixture_in_neither_it_nor_a_note_fails(tmp_path):
    root = _tree(tmp_path, {"app/tests/fixtures/known.txt": "x", "app/tests/fixtures/new.txt": "x"},
                 ["app/tests/fixtures/known.txt"])
    assert not (root / "scripts" / "fixture_provenance_baseline.json").exists()
    done = _run(root)
    assert done.returncode == 1, done.stderr
    assert "app/tests/fixtures/new.txt: no provenance note" in done.stdout and "known.txt" not in done.stdout


def test_a_tree_with_no_fixture_folder_fails(tmp_path):
    assert _run(_tree(tmp_path, {"app/src/a.py": ""})).returncode == 2


def test_the_real_tree_passes():
    done = _run(REPO)
    assert done.returncode == 0, done.stdout
