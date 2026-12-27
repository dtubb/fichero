"""The export's reach into `formats.export_segments`, loaded on first use so app import stays under its module budget (#3950)."""

from __future__ import annotations

from types import ModuleType


def export_segments() -> ModuleType:
    from fichero_server.formats import export_segments as module

    return module
