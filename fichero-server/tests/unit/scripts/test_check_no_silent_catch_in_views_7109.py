"""#7109: a `catch` block in a view that holds no statement fails (`affordances.failure.no-silent-catch`)."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
SCRIPT = REPO / "scripts" / "check_no_silent_catch_in_views.py"


def _run(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root)], capture_output=True, text=True, timeout=600)


def _known() -> dict[str, int]:
    spec = importlib.util.spec_from_file_location("check_no_silent_catch_in_views", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SCRIPT.parent))
    spec.loader.exec_module(module)
    return module.KNOWN


def _repo(tmp_path: Path, body: str) -> Path:
    """A tree holding Views/A.swift with `body`, and every KNOWN file with the silent catches it is recorded with."""
    app = tmp_path / "fichero" / "fichero"
    (app / "Views").mkdir(parents=True)
    (app / "Views" / "A.swift").write_text(body)
    for name, count in _known().items():
        (app / name).parent.mkdir(parents=True, exist_ok=True)
        (app / name).write_text("do { try run() } catch {}\n" * count)
    return tmp_path


def test_an_empty_catch_fails(tmp_path):
    done = _run(_repo(tmp_path, "func delete() {\n    do { try run() } catch {}\n}\n"))
    assert done.returncode == 1 and "Views/A.swift:2" in done.stdout


def test_a_catch_holding_only_a_comment_fails(tmp_path):
    done = _run(_repo(tmp_path, "do { try run() } catch {\n    // the row stays\n}\n"))
    assert done.returncode == 1 and "Views/A.swift:1" in done.stdout


def test_a_catch_that_does_something_passes(tmp_path):
    done = _run(_repo(tmp_path, "do { try run() } catch {\n    prompt = .failed(error)\n}\n"))
    assert done.returncode == 0 and done.stdout.startswith("ok"), done.stdout


def test_a_comment_holding_a_brace_closes_nothing(tmp_path):
    done = _run(_repo(tmp_path, "do { try a() } catch {\n    // use /documents/{id}\n    b()\n}\n"))
    assert done.returncode == 0, done.stdout


def test_a_tree_with_no_swift_views_fails(tmp_path):
    (tmp_path / "fichero" / "fichero" / "Views").mkdir(parents=True)
    done = _run(tmp_path)
    assert done.returncode == 2 and "BLIND" in done.stdout


def test_a_tree_with_no_views_folder_fails(tmp_path):
    done = _run(tmp_path)
    assert done.returncode != 0 and "scan root does not exist" in done.stderr


def test_a_known_file_that_no_longer_has_one_fails(tmp_path):
    known = sorted(_known())[0]
    root = _repo(tmp_path, "let x = 1\n")
    (root / "fichero" / "fichero" / known).write_text("let y = 2\n")
    done = _run(root)
    assert done.returncode == 1 and "no longer" in done.stdout and known in done.stdout


def test_the_real_tree_has_no_new_one():
    done = _run(REPO)
    assert done.returncode == 0, done.stdout
