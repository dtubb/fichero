#!/usr/bin/env python3
"""The Kraken benchmark (#7208): segmentation and reading of N page images, end to end through the recipe runner on a scratch
engine and library, timed per page and in total, with the model loads counted.

    python fichero-server/scripts/bench_runner_kraken.py --library-root EMPTY_NEW_DIR --images DIR [--pages 100] [--every 1]

Reuses `soak_run.Engine` (its own socket, state dir and library under `--library-root`, never the app's). The root must be an
empty or missing directory and must not be under a real Fichero base. Prints one JSON: per-page seconds, the total, the model loads and unloads
the run's steps recorded, and the budget verdict (100 pages inside BUDGET_SECONDS). Exit 1 over budget, 2 when it could not run.
Needs Kraken and its models in the interpreter that runs it.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))  # soak_run lives in the repo's scripts/
import soak_run  # noqa: E402

BUDGET_SECONDS = 300.0  # 100 pages inside a few minutes on an M-series Mac (#7208 acceptance 1)
BUDGET_PAGES = 100


def fresh_root(path: Path) -> Path:
    """The library root must be new: a missing or empty directory, never one that holds a library."""
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError(f"--library-root {path} is not empty: pass a fresh temp directory")
    return path


def per_page_seconds(marks: list[tuple[float, int]]) -> list[float]:
    """Seconds per page from (seconds since start, pages done) readings: a reading that adds k pages spreads its gap over them."""
    out: list[float] = []
    last_t, last_done = 0.0, 0
    for t, done in marks:
        if done > last_done:
            out += [round((t - last_t) / (done - last_done), 2)] * (done - last_done)
            last_t, last_done = t, done
    return out


def judge(total_seconds: float, pages: int) -> dict:
    budget = BUDGET_SECONDS * pages / BUDGET_PAGES
    return {"budget_seconds": budget, "within_budget": total_seconds <= budget}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--library-root", type=Path, required=True)
    ap.add_argument("--images", type=Path, required=True)
    ap.add_argument("--pages", type=int, default=BUDGET_PAGES)
    ap.add_argument("--every", type=float, default=1.0, help="seconds between readings")
    a = ap.parse_args(argv)
    try:
        root = fresh_root(a.library_root)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    images = soak_run.page_images(a.images, a.pages)
    if len(images) < a.pages:
        print(f"{a.images} has {len(images)} images, {a.pages} asked", file=sys.stderr)
        return 2
    root.mkdir(parents=True, exist_ok=True)
    engine = soak_run.Engine(root)  # refuses a real Fichero base
    try:
        engine.start()
        engine.prepare(images, "local", "read")  # the line finder, then the reader
        started = engine.start_run("read")
        job_id = ((started or {}).get("started") or {}).get("job_id")
        if not job_id:
            raise RuntimeError(f"Start queued no run: {json.dumps(started)[:400]}")
        t0, marks, status = time.monotonic(), [], {}
        while True:
            status = engine.status(job_id)
            reading = soak_run.reading(status, minute=0, rss_mb=0, swap_mb=None, previous=None)
            marks.append((time.monotonic() - t0, reading["done"]))
            if reading["state"] in soak_run.ENDED:
                break
            time.sleep(a.every)
        total = time.monotonic() - t0
        steps = status.get("steps") or []
        report = {"pages": len(images), "state": reading["state"], "total_seconds": round(total, 1),
                  "seconds_per_page": per_page_seconds(marks), "pages_done": reading["done"],
                  "model_loads": sum(int(s.get("model_loads") or 0) for s in steps),
                  "model_unloads": sum(int(s.get("model_unloads") or 0) for s in steps), **judge(total, len(images))}
    except RuntimeError as exc:
        print(f"the benchmark could not run: {exc}", file=sys.stderr)
        return 2
    finally:
        engine.kill()
    print(json.dumps(report, indent=2))
    return 0 if report["state"] == "done" and report["within_budget"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
