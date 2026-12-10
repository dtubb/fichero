"""local.diff-bound-skips-generated: the diff bound counts the step's own files and lines, not generated output."""
from __future__ import annotations

import subprocess

from fichero_builder import check_tool


def _git(r, *a):
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)


def _repo(tmp_path, files: dict[str, int]):
    _git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "seed").write_text("x\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "base")
    _git(tmp_path, "checkout", "-qb", "work")
    for name, n in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("line\n" * n)
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "work")
    return tmp_path


FILES = {"src/a.py": 10, "Sources/Generated/Types.swift": 5000, "Sources/X.generated.swift": 700,
         "contracts/openapi.json": 900, "gen/ident.py": 300}
CFG = dict(max_files=3, max_lines=100, generated=("gen/ident.py",), bound_exclude=("contracts/*.json",))


def test_generated_folders_names_listed_paths_and_snapshots_are_not_counted_and_the_row_reports_them(tmp_path):
    r = _repo(tmp_path, FILES)
    d = check_tool.diff_bound(r, "main", "work", check_tool.Config(**CFG))
    assert d["ok"], d
    assert "1 files, 10 lines" in d["stdout_tail"] and "+4 generated files, 6900 lines, not counted" in d["stdout_tail"]


def test_without_the_configured_exclusions_the_snapshot_and_the_listed_file_count(tmp_path):
    r = _repo(tmp_path, FILES)
    d = check_tool.diff_bound(r, "main", "work", check_tool.Config(max_files=3, max_lines=100))
    assert not d["ok"] and "1210 lines, over 100" in d["stderr_tail"]


def test_own_lines_over_the_bound_still_fail_and_name_the_excluded_count(tmp_path):
    r = _repo(tmp_path, {"src/a.py": 200, "Sources/Generated/Types.swift": 50})
    d = check_tool.diff_bound(r, "main", "work", check_tool.Config(**CFG))
    assert not d["ok"] and "200 lines, over 100" in d["stderr_tail"] and "+1 generated files, 50 lines" in d["stderr_tail"]


def test_the_committed_harness_toml_excludes_the_four_contract_snapshots():
    import tomllib
    from pathlib import Path
    toml = next(p for p in Path(__file__).resolve().parents if (p / "harness.toml").is_file()) / "harness.toml"
    cfg = check_tool.Config(bound_exclude=tuple(tomllib.loads(toml.read_text())["check"]["bound_exclude"]))
    for path in ("fichero-server/tests/contracts/openapi.json", "fichero-server/tests/contracts/endpoints.json",
                 "docs/contributor_manual/api-reference/openapi.json",
                 "fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json"):
        assert check_tool._bound_excluded(path, cfg), path
    assert not check_tool._bound_excluded("fichero-server/src/app.py", cfg)
