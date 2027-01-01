"""#9330: the lanes of queue.json, parsed once per change of the file (by (path, mtime_ns, size), as `load_profile.peak` does).
A caller gets its own copy, so one that edits what it read changes nothing for the next read."""
from __future__ import annotations

import copy
import json
from pathlib import Path

_PARSED: dict = {}  # the file's (path, mtime_ns, size) and its parsed lanes


def read(p: Path) -> list[dict]:
    if not p.is_file():
        return []
    st = p.stat()
    key = (str(p), st.st_mtime_ns, st.st_size)
    if _PARSED.get("key") != key:
        lanes = json.loads(p.read_text())["lanes"]
        for x in lanes:  # 2026-11-27 10:52-11:15: two lanes with no `paused` key crashed every tick in idle_alert, and launchd restarted the loop into it
            x.setdefault("paused", False)
        _PARSED.update(key=key, lanes=lanes)
    return copy.deepcopy(_PARSED["lanes"])
