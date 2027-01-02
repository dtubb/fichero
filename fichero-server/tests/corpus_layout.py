"""The local test corpus: one root, and a grouped layout group/language/set (#9504).

The root is $FICHERO_TEST_CORPUS, or ~/Fichero Test Corpus when that is unset. Each set is a folder at
<root>/<group>/<language>/<set>/ holding an ORIGINAL_NAME.txt that names the folder the set had before the
layout moved (its first line). A set is found by that name, so no script or test needs a group or a slug.

Stdlib only: scripts import this module too (scripts/make_test_corpus_folder.py, scripts/acceptance/_engine.py,
fichero-server/scripts/onboard_defaults_matrix.py).
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_VAR = "FICHERO_TEST_CORPUS"
NAME_FILE = "ORIGINAL_NAME.txt"


def root() -> Path:
    """The corpus root: $FICHERO_TEST_CORPUS, else ~/Fichero Test Corpus. It may not exist on this machine."""
    return Path(os.environ.get(ENV_VAR) or Path.home() / "Fichero Test Corpus").expanduser()


def set_folders(corpus: Path | None = None) -> list[Path]:
    """Every set folder under the root, in name order: the folders at group/language/set depth that hold NAME_FILE."""
    base = corpus if corpus is not None else root()
    return sorted(p.parent for p in base.glob(f"*/*/*/{NAME_FILE}"))


def original_name(folder: Path) -> str:
    """The folder name a set had before the layout moved, from its ORIGINAL_NAME.txt."""
    lines = (folder / NAME_FILE).read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].strip():
        raise ValueError(f"{folder / NAME_FILE} is empty: its first line must name the set's original folder")
    return lines[0].strip()


def find_set(name: str, corpus: Path | None = None) -> Path | None:
    """The set folder whose ORIGINAL_NAME.txt says `name`, or None when the corpus or that set is absent."""
    return next((f for f in set_folders(corpus) if original_name(f) == name), None)


def set_or_absent(name: str) -> Path:
    """The set named `name` under the root, or root()/name when the corpus lacks it. That path does not exist, so a
    test's own exists() or is_dir() check skips it: the corpus is local and is not on every machine."""
    return find_set(name) or root() / name
