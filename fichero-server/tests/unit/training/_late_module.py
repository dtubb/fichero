"""A module the step builds, imported when a test first touches it, so a base without it fails by assertion."""
from __future__ import annotations

import importlib


class LateModule:
    def __init__(self, name: str) -> None:
        self._name = name

    def __getattr__(self, attr: str):
        try:
            module = importlib.import_module(self._name)
        except ImportError as exc:
            raise AssertionError(f"{self._name} does not exist yet: {exc}") from exc
        return getattr(module, attr)
