"""The generated library the scale workloads W11-W14 run on (#6896). Rows only, written by `Database.save_many` into the
test's own temporary package; nothing reads or writes an app database. `FICHERO_PERF_PAGES` sets the folder size (5,000 by
default, 50,000 for the nightly)."""

from __future__ import annotations

import os
import resource
import statistics
import time
from typing import Callable

from fichero_server.models import DocType, Document, FileType, Status

PAGES = int(os.environ.get("FICHERO_PERF_PAGES", "5000"))
BIG = PAGES >= 50_000
_WORDS = "ledger harbour letter garden river market bell church field mill road tower salt wool grain cart lamp".split()


def page_text(i: int, text_bytes: int = 1500, extra: str = "") -> str:
    """Deterministic text of about `text_bytes`, pure ASCII; `extra` is added to it."""
    body = " ".join(_WORDS[(i * 7 + k * 3) % len(_WORDS)] for k in range(text_bytes // 7))
    return f"{body} {extra}".strip()


def seed_folder(db, pages: int = PAGES, text_bytes: int = 1500, texts: dict[int, str] | None = None) -> Document:
    """One folder of `pages` image pages (sort_order = position, text, no vectors); returns the folder."""
    folder = Document(name="Scale folder", doc_type=DocType.folder, status=Status.completed)
    db.save(folder)
    texts = texts or {}
    rows = [
        Document(name=f"Page {i}", doc_type=DocType.file, file_type=FileType.image, parent_id=folder.id, sort_order=i,
                 status=Status.completed, page_content=texts.get(i) or page_text(i, text_bytes))
        for i in range(pages)
    ]
    for start in range(0, len(rows), 2000):
        db.save_many(rows[start:start + 2000])
    return folder


def peak_rss_mb() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if os.uname().sysname == "Darwin" else peak / 1024


def measure(label: str, call: Callable[[], object], runs: int = 4) -> tuple[float, int]:
    """(p50 ms of the runs after the first, answer bytes); prints one `[perf]` line."""
    times, size = [], 0
    for n in range(runs + 1):
        started = time.perf_counter()
        response = call()
        elapsed = (time.perf_counter() - started) * 1000
        assert response.status_code == 200, (label, response.status_code, response.text[:200])
        if n:
            times.append(elapsed)
        size = len(response.content)
    p50 = statistics.median(times)
    print(f"\n[perf] {label}: p50 {p50:.0f} ms, {size} bytes, peak RSS {peak_rss_mb():.0f} MB, {PAGES} pages")
    return p50, size
