#!/usr/bin/env python3
"""Pre-main and first-paint of a built Fichero.app over N cold launches (#3980).

    python scripts/measure_premain.py /path/to/Fichero.app [--runs 5] [--timeout 60]

Each run starts the app through LaunchServices (`open -n`) with `FICHERO_LAUNCH_PROFILE_STDOUT=1` and its stderr sent to a file,
waits for the `ContentView first-frame` line, then quits the app. `LaunchProfile` stamps every line with milliseconds since the
kernel's process start, so the earliest line (`AppState.init entry`) is the pre-main run-up plus the app's first Swift, and the
`ContentView first-frame` line is first paint. Use a Release build: a Debug build maps `Fichero.debug.dylib` and overstates both.
Close other copies of the app first; `open -n` starts a new instance and the script quits only the one it started.
Prints one line per run, then `PREMAIN-RESULT {json}` (last) with the median and max of each figure. Exit 1 if any run
never logged a first frame."""
import argparse
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_LINE = re.compile(r"⏱ (?!launch summary:)(.+?) @ (\d+(?:\.\d+)?)ms\s*$")
_FIRST_FRAME = "ContentView first-frame"


def read_launch(lines) -> dict:
    """`pre_main_ms` (earliest milestone) and `first_paint_ms` (the first-frame milestone) from one launch's stderr lines."""
    marks = [(name, float(ms)) for name, ms in (m.groups() for m in map(_LINE.search, lines) if m)]
    frame = [ms for name, ms in marks if name.startswith(_FIRST_FRAME)]
    if not frame:
        raise ValueError(f"no `{_FIRST_FRAME}` line in the launch log")
    return {"pre_main_ms": min(ms for _, ms in marks), "first_paint_ms": frame[0]}


def summarize(runs: list[dict]) -> dict:
    out: dict = {"runs": len(runs)}
    for key in ("pre_main_ms", "first_paint_ms"):
        values = [run[key] for run in runs]
        out[key] = {"median": statistics.median(values), "max": max(values)}
    return out


def _pids(app: Path) -> set[int]:
    exe = app / "Contents" / "MacOS" / app.stem
    found = subprocess.run(["pgrep", "-f", str(exe)], capture_output=True, text=True).stdout.split()
    return {int(p) for p in found}


def launch_once(app: Path, timeout: float) -> dict:
    before = _pids(app)
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "stderr.log"
        log.touch()
        subprocess.run(["open", "-n", "--env", "FICHERO_LAUNCH_PROFILE_STDOUT=1", "--stderr", str(log), str(app)], check=True)
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                text = log.read_text(errors="replace")
                if _FIRST_FRAME in text:
                    return read_launch(text.splitlines())
                time.sleep(0.25)
            raise ValueError(f"no first frame within {timeout:.0f} s")
        finally:
            for pid in _pids(app) - before:
                subprocess.run(["kill", "-TERM", str(pid)], check=False)
            time.sleep(2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("app", type=Path)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()
    runs = []
    for n in range(1, args.runs + 1):
        try:
            run = launch_once(args.app, args.timeout)
        except ValueError as err:
            print(f"run {n}: {err}")
            return 1
        print(f"run {n}: pre-main {run['pre_main_ms']:.0f} ms, first paint {run['first_paint_ms']:.0f} ms")
        runs.append(run)
    print("PREMAIN-RESULT " + json.dumps(summarize(runs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
