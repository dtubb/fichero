#!/usr/bin/env python3
"""Read a Swift build log and count the availability errors: each place the code uses an API newer than the build's deployment target.

Spec: docs/contributor_manual/specs/release/platform-floor-and-ci.md (floor.probe-compile-counts-the-gap, hosted.floor-probe-job).
Usage: floor_probe.py LOG [--markdown] [--root DIR]. Prints the count, then one line per place (file, line, API, the OS version it
needs). Exits 0 when there are none, 1 when there are some, 2 when the log is unreadable. The build itself is run by the workflow job
`floor-probe`; this file only reads its log.
"""
import argparse
import re
import sys
from pathlib import Path

# `/path/File.swift:23:14: error: 'glassEffect(_:in:)' is only available in macOS 26.0 or newer`
ERROR = re.compile(r"^(?P<file>\S.*?):(?P<line>\d+):\d+: error: [‘'`](?P<api>.+?)[’'`] is only available in (?P<os>\w+ [\d.]+) or newer")


def parse(text: str, root: str = "") -> list[tuple[str, int, str, str]]:
    """The distinct (file, line, API, needed OS) places, in order of first appearance: a build prints one error once per architecture."""
    seen, out = set(), []
    for raw in text.splitlines():
        m = ERROR.match(raw.strip())
        if not m:
            continue
        file = m["file"]
        if root and file.startswith(root.rstrip("/") + "/"):
            file = file[len(root.rstrip("/")) + 1:]
        key = (file, int(m["line"]), m["api"], m["os"])
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def render(places: list, markdown: bool) -> str:
    head = f"{len(places)} places need an API newer than the floor"
    if markdown:
        rows = ["", "| File | Line | API | Needs |", "|---|---|---|---|"] + [f"| `{f}` | {n} | `{a}` | {o} |" for f, n, a, o in places]
        return f"{head}\n" + "\n".join(rows if places else [])
    return "\n".join([head, *(f"{f}:{n}: {a} (needs {o})" for f, n, a, o in places)])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--root", default="")
    args = ap.parse_args(argv)
    try:
        text = Path(args.log).read_text(errors="replace")
    except OSError as e:
        print(f"cannot read {args.log}: {e}", file=sys.stderr)
        return 2
    places = parse(text, args.root)
    print(render(places, args.markdown))
    return 1 if places else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
