"""compute.transfer.one-core (#5239), the half that can be checked now: no copy tool (rsync, scp, sftp) is
invoked by the server's code, so every send and fetch goes through the one sync core in
`workflows/library_sync.py`. The other half (the SSH carrier's entry points take a SyncObject) waits for the carrier."""

import ast
from pathlib import Path

from _scan_files import scan_rglob

SRC = Path(__file__).resolve().parents[3] / "src" / "fichero_server"
COPY_TOOLS = {"rsync", "scp", "sftp"}


def test_detector_finds_a_copy_tool_call_planted_in_a_file(tmp_path):
    planted = tmp_path / "carrier.py"
    planted.write_text('import subprocess\nsubprocess.run(["rsync", "-a", "src/", "dst/"])\n', encoding="utf-8")

    found = external_copy_calls(tmp_path)

    assert [(path.name, name) for path, _line, name in found] == [("carrier.py", "rsync")]


def test_server_code_calls_no_copy_tool():
    assert external_copy_calls(SRC) == []


def external_copy_calls(root: Path) -> list[tuple[Path, int, str]]:
    """Every call under `root` with a copy tool's name among its arguments: (file, line, tool name)."""
    found = []
    for path in sorted(scan_rglob(root, "*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
            if not isinstance(node, ast.Call):
                continue
            for arg in _arguments(node):
                if isinstance(arg, ast.Constant) and arg.value in COPY_TOOLS:
                    found.append((path, node.lineno, arg.value))
    return found


def _arguments(call: ast.Call):
    for arg in [*call.args, *(kw.value for kw in call.keywords)]:
        yield from ast.walk(arg)
