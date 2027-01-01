"""#9331: harness.toml (and a machine's override file) parsed once per change of the file, keyed by (mtime_ns, size) as
`load_profile.peak` does. A caller gets its own copy, so one that edits what it reads changes nothing for the next."""
from __future__ import annotations

import copy
import tomllib
from pathlib import Path

_PARSED: dict[str, tuple[tuple[int, int], dict]] = {}  # file -> (its (mtime_ns, size), the parsed table)


def parse(f: Path | str) -> dict:
    """The parsed TOML of `f`; {} when the file is absent. A file that does not parse raises tomllib.TOMLDecodeError, as before."""
    f = Path(f)
    try:
        st = f.stat()
    except FileNotFoundError:
        return {}
    key = (st.st_mtime_ns, st.st_size)
    if (hit := _PARSED.get(str(f))) is None or hit[0] != key:
        hit = _PARSED[str(f)] = (key, tomllib.loads(f.read_text()))
    return copy.deepcopy(hit[1])
