"""Guard: fichero-mcp declares its own `mcp` bounds (#6941).

`mcp` 2.0 renamed `mcp.server.fastmcp.FastMCP` to `mcp.server.mcpserver.MCPServer` and 1.x has no
`mcpserver`, so the package that imports it (`server.py`) declares the floor itself: an install that
resolves 1.x fails to import, and the constraint must not exist only in a sibling package.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import tomllib


def _dependencies() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]  # fichero-mcp/
    with open(root / "pyproject.toml", "rb") as fh:
        data = tomllib.load(fh)
    out: dict[str, str] = {}
    for requirement in data["project"]["dependencies"]:
        name = requirement.strip()
        for sep in ("[", ">", "<", "=", "!", "~", ";", " "):
            name = name.split(sep, 1)[0]
        out[name.strip().lower()] = requirement.strip()[len(name.strip()) :].strip()
    return out


def test_mcp_is_floored_at_2_and_capped_below_3():
    specifier = _dependencies().get("mcp")
    assert specifier is not None, "fichero-mcp must declare mcp itself"
    assert ">=2.3.0" in specifier.replace(" ", "") and "<3" in specifier.replace(" ", ""), (
        f"fichero-mcp declares mcp{specifier} — needs >=2.3.0,<3: server.py imports mcp.server.mcpserver."
    )


def test_mcpserver_import_path_exists():
    """The import the floor exists to protect actually resolves."""
    from mcp.server.mcpserver import MCPServer

    assert callable(MCPServer)


@pytest.mark.parametrize("module", ["server"])
def test_tool_modules_import(module):
    """Each entry-point module loads — this is what a mcp 1.x install breaks."""
    import importlib

    loaded = importlib.import_module(f"fichero_mcp.{module}")
    assert loaded is not None


def test_parser_handles_bounded_and_bare_requirements():
    """Fixture proving the specifier split is not accidentally always empty."""
    deps = _dependencies()
    assert deps["fichero-server"] == "", deps["fichero-server"]
    assert deps["mcp"].startswith(">="), deps["mcp"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
