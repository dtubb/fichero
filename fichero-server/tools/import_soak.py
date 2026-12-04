#!/usr/bin/env python3
"""Import load leg: a folder of page images (the whole folder is the corpus; use one of 500)
linked into a scratch library on the REAL engine, killed mid-import and mid-thumbnails,
checked against `importer.scale.five-thousand-pages-budget` (#6864, #4203).

    python fichero-server/tools/import_soak.py IMAGE_FOLDER [--kill-import-at N] [--kill-thumbs-at N] [--every 5] [--out import_soak.json]

Starts the engine the way `scripts/soak_run.py` does (scratch state dir, scratch library, Unix socket), links the folder in with
`ingest folder --mode link`, and polls the import task, the thumbnail count and the engine's RSS. The engine is killed once when the
import has processed `--kill-import-at` files (default half) and once when `--kill-thumbs-at` thumbnails exist (default half); after each
kill it is started again, the held jobs are resumed, and for the import kill the folder is dropped again.

The budget is the spec's 5,000-page one, scaled to the pages run: rows within 5 minutes per 5,000 pages, the first thumbnail within 60
seconds, every thumbnail within 20 minutes per 5,000, engine under 1.5 GB, under 1 GB added to the project per 5,000. Time the engine was
down is taken off a clock only for kills before that milestone. Also red: a page row lost across a kill, a page imported twice, a thumbnail count that fell, a run that
stopped moving. Exit 1 when red, 0 when ok, 2 when the run could not be driven. Not in any gate: it needs a real-size corpus.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

_spec = importlib.util.spec_from_file_location("soak_run", Path(__file__).resolve().parents[2] / "scripts" / "soak_run.py")
assert _spec and _spec.loader
sr = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sr
_spec.loader.exec_module(sr)

BUDGET_PAGES = 5000
ROWS_SECONDS = 300.0
FIRST_THUMBNAIL_SECONDS = 60.0
ALL_THUMBNAILS_SECONDS = 1200.0
RSS_BOUND_MB = 1536.0
DISK_BOUND_MB = 1024.0
STALL_SECONDS = 300.0
IMPORT_ENDED = ("completed", "failed", "cancelled")


def budget(pages: int) -> dict[str, float]:
    """The 5,000-page budget scaled to `pages`; the first-thumbnail wait and the memory bound do not scale."""
    k = pages / BUDGET_PAGES
    return {"rows_seconds": ROWS_SECONDS * k, "first_thumbnail_seconds": FIRST_THUMBNAIL_SECONDS,
            "all_thumbnails_seconds": ALL_THUMBNAILS_SECONDS * k, "rss_mb": RSS_BOUND_MB, "disk_mb": DISK_BOUND_MB * k}


def row_count(answer: Any) -> int:
    """Rows in a `list-documents` answer: a list, or an object holding the list under `items` or `documents`."""
    if isinstance(answer, list):
        return len(answer)
    for key in ("items", "documents"):
        if isinstance(answer, dict) and isinstance(answer.get(key), list):
            return len(answer[key])
    raise RuntimeError(f"list-documents answered something that is not a list of rows: {json.dumps(answer)[:200]}")


def judge(samples: list[dict[str, Any]], pages: int, *, rows_after_kill: int | None, rows_final: int, disk_mb: float,
          down: list[tuple[float, float]] = (), stalled: bool = False) -> dict[str, Any]:
    """The verdict over the samples ({t, import_status, processed, thumbnails, rss_mb}) against `budget(pages)`; t is seconds since the drop.
    `down` is the (t at the kill, seconds down) of each restart; a milestone is credited only the down-time of kills before it."""
    b = budget(pages)

    def up(t: float) -> float:
        return t - sum(sec for at, sec in down if at < t)

    reds: list[str] = []
    rows_at = next((s["t"] for s in samples if s["import_status"] == "completed"), None)
    first_thumb = next((s["t"] for s in samples if s["thumbnails"] > 0), None)
    all_thumbs = next((s["t"] for s in samples if s["thumbnails"] >= pages), None)
    if rows_at is None:
        reds.append("the import never completed")
    elif up(rows_at) > b["rows_seconds"]:
        reds.append(f"all rows took {up(rows_at):.0f} s, budget {b['rows_seconds']:.0f} s for {pages} pages")
    if first_thumb is None:
        reds.append("no thumbnail was ever made")
    elif up(first_thumb) > b["first_thumbnail_seconds"]:
        reds.append(f"the first thumbnail took {up(first_thumb):.0f} s, budget {b['first_thumbnail_seconds']:.0f} s")
    if all_thumbs is None:
        reds.append(f"{samples[-1]['thumbnails'] if samples else 0} of {pages} thumbnails at the end")
    elif up(all_thumbs) > b["all_thumbnails_seconds"]:
        reds.append(f"every thumbnail took {up(all_thumbs):.0f} s, budget {b['all_thumbnails_seconds']:.0f} s for {pages} pages")
    peak = max((s["rss_mb"] for s in samples), default=0.0)
    if peak > b["rss_mb"]:
        reds.append(f"peak RSS {peak} MB is over the {b['rss_mb']:.0f} MB bound")
    if disk_mb > b["disk_mb"]:
        reds.append(f"the project grew {disk_mb} MB, bound {b['disk_mb']:.0f} MB for {pages} pages")
    if rows_final < pages:
        reds.append(f"{rows_final} rows for {pages} pages: pages were lost")
    if rows_final > pages:
        reds.append(f"{rows_final} rows for {pages} pages: a page was imported twice")
    if rows_after_kill is not None and rows_after_kill > rows_final:
        reds.append(f"{rows_after_kill} rows after the import kill, {rows_final} at the end: rows were lost")
    last = 0
    for s in samples:
        if s["thumbnails"] < last:
            reds.append(f"at {s['t']:.0f} s the thumbnail count fell from {last} to {s['thumbnails']}")
        last = max(last, s["thumbnails"])
    if stalled:
        reds.append(f"no progress for {STALL_SECONDS:g} s: the run stopped moving")
    return {"ok": not reds, "reds": reds, "budget": b, "rows_seconds": rows_at, "first_thumbnail_seconds": first_thumb,
            "all_thumbnails_seconds": all_thumbs, "peak_rss_mb": peak, "disk_mb": disk_mb, "rows_final": rows_final}


def dir_mb(root: Path) -> float:
    return round(sum(p.stat().st_size for p in root.rglob("*") if p.is_file() and not p.is_symlink()) / (1024 * 1024), 1)


class ImportEngine(sr.Engine):
    def __init__(self, root: Path):
        super().__init__(root)
        # beta: the tier `/api/activity` is registered from, which the Resume after a kill needs
        self.env.setdefault("FICHERO_FEATURE_TIER", "beta")

    def resume_held(self) -> Any:
        """The launch alert's Resume. ponytail: `sr.Engine.resume_held` sends `activity continue-after-quit`, a command the CLI
        does not have; when scripts/soak_run.py (a pinned check file) is fixed, this override and the tier above move there."""
        return self.cli("activity-api", "continue-after-quit", "--all")

    def drop(self, folder: Path) -> str:
        task = self.cli("ingest", "folder", "--path", str(folder), "--mode", "link")
        if not (task or {}).get("task_id"):
            raise RuntimeError(f"the folder drop started no task: {json.dumps(task)[:300]}")
        return task["task_id"]

    def import_status(self, task_id: str) -> dict[str, Any]:
        return self.cli("ingest", "get-status", task_id)

    def thumbnails(self) -> int:
        return int(self.cli("storage", "stats")["count"])

    def rows(self) -> int:
        return row_count(self.cli("docs", "list-documents", "--node-kind", "page", "--summary"))


def run(engine: Any, folder: Path, pages: int, *, kill_import_at: int, kill_thumbs_at: int, every: float, hours: float,
        clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Drop the folder, poll, and do the two kills. Returns the samples, the rows seen after the import kill, and the (t at the kill, seconds down) of each restart."""
    t0 = clock()
    task = engine.drop(folder)
    samples: list[dict[str, Any]] = []
    down, rows_after_kill, killed_import, killed_thumbs = [], None, False, False
    best, moved_at = -1, clock()

    def restart() -> None:
        gone = clock()
        engine.kill()
        engine.start()
        engine.resume_held()
        down.append((round(gone - t0, 1), clock() - gone))

    while True:
        status = engine.import_status(task)
        s = {"t": round(clock() - t0, 1), "import_status": status["status"], "processed": int(status.get("processed") or 0),
             "thumbnails": engine.thumbnails(), "rss_mb": engine.rss_mb()}
        samples.append(s)
        progress = s["processed"] + s["thumbnails"]
        if progress > best:
            best, moved_at = progress, clock()
        if s["thumbnails"] >= pages or s["import_status"] in ("failed", "cancelled") or clock() - t0 > hours * 3600:
            return {"samples": samples, "rows_after_kill": rows_after_kill, "down": down, "stalled": False}
        if clock() - moved_at >= STALL_SECONDS:
            return {"samples": samples, "rows_after_kill": rows_after_kill, "down": down, "stalled": True}
        if not killed_import and s["import_status"] not in IMPORT_ENDED and s["processed"] >= kill_import_at:
            killed_import = True
            restart()
            rows_after_kill = engine.rows()
            task = engine.drop(folder)  # a link import skips what is already there
            moved_at = clock()
        elif not killed_thumbs and s["import_status"] == "completed" and s["thumbnails"] >= kill_thumbs_at:
            killed_thumbs = True
            restart()
            moved_at = clock()
        sleep(every)


def markdown(report: dict[str, Any]) -> str:
    v = report["verdict"]
    lines = [f"# Import soak: {report['pages']} pages, link", "", f"- verdict: **{'ok' if v['ok'] else 'RED'}**",
             f"- all rows: {v['rows_seconds']} s (budget {v['budget']['rows_seconds']:.0f} s)",
             f"- first thumbnail: {v['first_thumbnail_seconds']} s (budget {v['budget']['first_thumbnail_seconds']:.0f} s)",
             f"- every thumbnail: {v['all_thumbnails_seconds']} s (budget {v['budget']['all_thumbnails_seconds']:.0f} s)",
             f"- peak RSS: {v['peak_rss_mb']} MB; project grew {v['disk_mb']} MB; rows at the end {v['rows_final']}"]
    lines += [f"- RED: {r}" for r in v["reds"]]
    lines += ["", "| seconds | import | processed | thumbnails | RSS MB |", "|---|---|---|---|---|"]
    lines += [f"| {s['t']} | {s['import_status']} | {s['processed']} | {s['thumbnails']} | {s['rss_mb']} |" for s in report["samples"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--kill-import-at", type=int, default=None)
    ap.add_argument("--kill-thumbs-at", type=int, default=None)
    ap.add_argument("--every", type=float, default=5.0, help="seconds between readings")
    ap.add_argument("--hours", type=float, default=2.0, help="give up after this long")
    ap.add_argument("--out", type=Path, default=Path("import_soak.json"))
    a = ap.parse_args(argv)
    images = sr.page_images(a.folder, None)
    if not images:
        print(f"no page images in {a.folder}", file=sys.stderr)
        return 2
    pages = len(images)
    with tempfile.TemporaryDirectory(prefix="import-soak-") as tmp:
        engine = ImportEngine(Path(tmp))
        try:
            engine.start()
            engine.cli("library", "create", str(engine.library))
            before = dir_mb(engine.library)
            got = run(engine, a.folder, pages, kill_import_at=a.kill_import_at or pages // 2, kill_thumbs_at=a.kill_thumbs_at or pages // 2,
                      every=a.every, hours=a.hours)
            verdict = judge(got["samples"], pages, rows_after_kill=got["rows_after_kill"], rows_final=engine.rows(),
                            disk_mb=round(dir_mb(engine.library) - before, 1), down=got["down"], stalled=got["stalled"])
            report = {"pages": pages, "samples": got["samples"], "rows_after_kill": got["rows_after_kill"], "verdict": verdict}
        except RuntimeError as exc:
            print(f"import soak could not run: {exc}", file=sys.stderr)
            return 2
        finally:
            engine.kill()
    a.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    a.out.with_suffix(".md").write_text(markdown(report), encoding="utf-8")
    print(markdown(report))
    return 0 if report["verdict"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
