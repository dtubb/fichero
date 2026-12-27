"""Helpers that only a route or method body needs stay out of the app import (#8119)."""

import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

_SRC = str(Path(__file__).resolve().parents[3] / "src")

LAZY_MODULES = [
    "fichero_server.llm.script_guard",
    "fichero_server.security.mcp_secrets",
    "fichero_server.db.app_backup",
    "fichero_server.workflows.library_sync_db",
]


@pytest.mark.parametrize("module", LAZY_MODULES)
def test_module_absent_after_app_import(module: str) -> None:
    code = (
        "import sys\n"
        "import fichero_server.api.main  # noqa: F401\n"
        f"print('PRESENT' if {module!r} in sys.modules else 'ABSENT')\n"
    )
    with tempfile.TemporaryDirectory(prefix="fichero-lazy-helpers-") as home:
        base = Path(home) / "base"
        base.mkdir()
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            env={
                "PYTHONPATH": _SRC,
                "PATH": "/usr/bin:/bin",
                "HOME": home,
                "FICHERO_BASE_PATH": str(base),
                "FICHERO_DISABLE_AUTH": "1",
                "FICHERO_SKIP_DEFAULT_WORKFLOWS": "1",
                "FICHERO_FEATURE_TIER": "dev",
            },
            timeout=300,
        )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ABSENT", f"{module} is imported at app import"
