"""The scratch fence (#7356, `hands.stage0.no-product-code-scratch-only`).

Every blind-hands script calls `require_scratch` before it starts. It refuses no path, a path that does not exist, a
path inside the engine's real library folders (`fichero_server.security.real_data_guard`), and a path that does not
hold the marker `make_scratch` writes: a folder holding a library the script did not make has no marker, so it is
never opened. With `engine_base=True` the engine's `FICHERO_BASE_PATH` must also be that same scratch folder.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

MARKER = ".blind-hands-scratch"


class ScratchRefused(RuntimeError):
    pass


def make_scratch(parent: Path) -> Path:
    """A fresh folder under `parent` carrying the marker."""
    path = Path(parent).resolve() / f"blind-hands-{secrets.token_hex(6)}"
    path.mkdir()
    (path / MARKER).write_text("made by scripts/blind_hands\n")
    return path


def require_scratch(path: str | os.PathLike[str] | None, *, home: Path | None = None, engine_base: bool = False) -> Path:
    """The resolved scratch folder, or ScratchRefused saying why not."""
    if path is None or not str(path).strip():
        raise ScratchRefused("no scratch path was given: a blind-hands script never runs on a library")
    from fichero_server.security.real_data_guard import refusal  # the engine's own check, not a copy

    said = refusal(path, home, allow_state=False)
    if said:
        raise ScratchRefused(f"{said} (the real libraries are never a blind-hands scratch folder)")
    here = Path(path).expanduser()
    if not here.is_dir():
        raise ScratchRefused(f"the scratch path {path} does not exist")
    if not (here / MARKER).is_file():
        raise ScratchRefused(f"{path} holds something this script did not make (no {MARKER}): it is not opened")
    here = here.resolve()
    if engine_base:
        base = (os.environ.get("FICHERO_BASE_PATH") or "").strip()
        if not base or Path(base).expanduser().resolve() != here:
            raise ScratchRefused(f"FICHERO_BASE_PATH ({base or 'unset'}) is not the scratch path {here}")
    return here
