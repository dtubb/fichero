"""readers.page.order-is-scored (#6865): the corpus measure, one command, per script and reader.

Run on purpose, not in a gate. It needs the test corpus on the machine, named by READERS_CORPUS: a JSON file
{"cells": [{"script": "Latn", "material": "print", "reader": "<kraken model pin>", "pages": [{"name", "photo", "frame",
"lines": [{"polygon", "text"}]}]}]}, the page shape `training.evaluation.reference_page` returns. For each cell it reads
the checked lines (CER on given lines), finds the lines and reads the page as a run does (page CER, order kept) and
writes one row: CER on lines, page CER, share of neighbours kept in order, seconds a page and peak engine memory in
bytes. The rows go to READERS_BASELINE_OUT (default: printed only) as the baseline later reader changes are judged
against. Without READERS_CORPUS the command exits with an error: it measures nothing, and says so. It is run as a command,
not collected as a test, so no gate meets a missing corpus.

    READERS_CORPUS=corpus.json READERS_BASELINE_OUT=out.json PYTHONPATH=src:. python tests/perf/test_readers_corpus_measure_perf.py
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable

import pytest

from fichero_server.training import evaluation
from fichero_server.workflows.transcription_accuracy import DEFAULT_POLICY_NAME

pytestmark = [pytest.mark.timing, pytest.mark.slow]


def measure_cell(cell: dict[str, Any], read_lines: Callable[[dict[str, Any], list[dict[str, Any]]], list[str]],
                 find_lines: Callable[[str], list[dict[str, Any]]]) -> dict[str, Any]:
    """One script and reader: the row. `read_lines(page, lines)` reads those lines of the page; `find_lines(photo)`
    is the line finder's lines (each with a polygon)."""
    per_page: list[dict[str, Any]] = []
    seconds, peak = 0.0, 0
    for page in cell["pages"]:
        reference = [ln["text"] for ln in page["lines"]]
        began = time.monotonic()
        reads, given_peak = evaluation.read_peak(lambda: read_lines(page, page["lines"]))
        found = [{**ln, "id": f"found-{i}"} for i, ln in enumerate(find_lines(page["photo"]))]
        whole, whole_peak = evaluation.read_peak(
            lambda: evaluation.read_whole_page(page, found, lambda lines, frame: read_lines(page, lines)))
        seconds += time.monotonic() - began
        peak = max(peak, given_peak, whole_peak)
        per_page.append({"scores": evaluation.score_page(reference, reads), **whole})
    pairs = sum(p["order_kept"]["pairs"] for p in per_page)
    kept = sum(p["order_kept"]["kept"] for p in per_page)
    return {"script": cell["script"], "material": cell.get("material"), "reader": cell["reader"],
            "pages": len(per_page),
            "lines_cer": evaluation.totals(per_page)[DEFAULT_POLICY_NAME]["cer"],
            "page_cer": evaluation.totals(per_page, "page_text")[DEFAULT_POLICY_NAME]["cer"],
            "order_kept": kept / pairs if pairs else None,
            "seconds_per_page": seconds / len(per_page) if per_page else None,
            "peak_bytes": peak}


def test_a_cell_is_one_row_with_the_five_figures(monkeypatch):
    boxes = [(0, 0, 40, 45), (0, 48, 40, 93), (60, 0, 100, 45), (60, 48, 100, 93)]
    lines = [{"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "text": f"line {i}"}
             for i, (x0, y0, x1, y1) in enumerate(boxes)]
    cell = {"script": "Latn", "material": "print", "reader": "fake",
            "pages": [{"name": "p1", "photo": "p1.jpg", "frame": None, "lines": lines}]}
    monkeypatch.setattr(evaluation, "engine_bytes", lambda: 123)
    row = measure_cell(cell, lambda page, ls: [f"line {i}" for i in range(len(ls))],
                       lambda photo: [{"polygon": ln["polygon"]} for ln in lines])
    assert (row["script"], row["reader"], row["pages"]) == ("Latn", "fake", 1)
    assert row["lines_cer"] == 0 and row["page_cer"] == 0 and row["order_kept"] == 1.0
    assert row["seconds_per_page"] >= 0 and row["peak_bytes"] == 123


def main() -> int:
    """The corpus run: not a collected test, so no gate meets a missing corpus."""
    from fichero_server.llm import kraken_runtime

    corpus = os.environ.get("READERS_CORPUS")
    if not corpus:
        raise SystemExit("READERS_CORPUS names no corpus file: nothing was measured")
    cells = json.loads(Path(corpus).read_text(encoding="utf-8"))["cells"]
    rows = [measure_cell(c, lambda page, ls, c=c: evaluation.read_with_kraken(page["photo"], c["reader"], ls,
                                                                              page.get("frame"))[0],
                         lambda photo: kraken_runtime.segment_lines(photo)["lines"]) for c in cells]
    out = os.environ.get("READERS_BASELINE_OUT")
    if out:
        Path(out).write_text(json.dumps({"rows": rows}, indent=2), encoding="utf-8")
    print(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
