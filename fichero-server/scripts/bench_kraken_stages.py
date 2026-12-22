#!/usr/bin/env python3
"""Kraken stage benchmark (#8218): segmentation at native, 2048 and 1536 px (long side) and CPU against MPS, for the
segmentation and the recognition stage separately, on fixture pages. Each page is decoded ONCE and every variant reads
that decoded image. A variant is only recommended where its lines and texts equal the native CPU run's.

    python fichero-server/scripts/bench_kraken_stages.py --images DIR [--pages 5] [--model PATH_TO_READER]

Prints one JSON: per variant the seconds per stage (summed over the pages), whether its output equals the baseline, and the
fastest variant per stage that does. Needs Kraken in the interpreter (exit 2 when it is missing). Opt-in: never run by the app.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

SCALES = (None, 2048, 1536)  # long side in pixels; None is the native image
DEVICES = ("cpu", "gpu")  # Fichero's names; `gpu` is MPS


def reduced_size(width: int, height: int, long_side: int | None) -> tuple[int, int]:
    """The size with its long side at `long_side`; never larger than the image."""
    if not long_side or max(width, height) <= long_side:
        return width, height
    k = long_side / max(width, height)
    return max(1, round(width * k)), max(1, round(height * k))


def project_back(lines: list[dict], factor: float) -> list[dict]:
    """Segmentation lines measured on a reduced image, carried onto the original (`factor` = original / reduced)."""
    def pts(points):
        return [[x * factor, y * factor] for x, y in points]

    return [{**line, "baseline": pts(line["baseline"]), "polygon": pts(line["polygon"])} for line in lines]


def same_lines(base: list[dict], other: list[dict], tolerance: float) -> bool:
    """The same lines in the same order: equal count and each baseline's first point within `tolerance` pixels."""
    if len(base) != len(other):
        return False
    return all(abs(a["baseline"][0][0] - b["baseline"][0][0]) <= tolerance
               and abs(a["baseline"][0][1] - b["baseline"][0][1]) <= tolerance for a, b in zip(base, other))


def fastest_equal(variants: dict[str, dict], stage: str) -> str | None:
    """The variant with the fewest `stage` seconds among those whose output equals the baseline's."""
    ok = {name: v[f"{stage}_seconds"] for name, v in variants.items() if v.get(f"{stage}_equal") and f"{stage}_seconds" in v}
    return min(ok, key=ok.get) if ok else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", type=Path, required=True)
    ap.add_argument("--pages", type=int, default=5)
    ap.add_argument("--model", help="a recognition model path; without it only segmentation is timed")
    a = ap.parse_args(argv)
    try:
        from PIL import Image

        from fichero_server.llm import kraken_runtime as kr
        from kraken import blla
    except ImportError as exc:
        print(f"the benchmark could not run: {exc}", file=sys.stderr)
        return 2
    paths = sorted(p for p in a.images.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".tif", ".tiff"})[: a.pages]
    if not paths:
        print(f"{a.images} has no images", file=sys.stderr)
        return 2
    pages = []
    for path in paths:  # one decode per page, shared by every variant
        with Image.open(path) as opened:
            image = kr.upright(opened)
            image.load()
        pages.append(image)
    model = kr._segmenter()
    baseline: dict[int, tuple[list[dict], list[str]]] = {}
    variants: dict[str, dict] = {}
    for device in DEVICES:
        for scale in SCALES:
            name = f"{device}/{scale or 'native'}"
            seg_s = rec_s = 0.0
            seg_equal = rec_equal = True
            for i, page in enumerate(pages):
                size = reduced_size(page.width, page.height, scale)
                small = page if size == page.size else page.resize(size, Image.LANCZOS)
                t = time.monotonic()
                seg = blla.segment(small, model=model, device="mps" if device == "gpu" else "cpu")
                seg_s += time.monotonic() - t
                lines = project_back(kr._raw_lines(seg), page.width / small.width)
                texts: list[str] = []
                if a.model:
                    os.environ["FICHERO_COMPUTE_DEVICE"] = device
                    t = time.monotonic()
                    # recognition always reads the ORIGINAL-resolution page; the reduced run's lines are not used for it
                    result = kr._recognize_raw(paths[i], a.model)
                    rec_s += time.monotonic() - t
                    texts = [line["text"] for line in result["lines"]]
                if (device, scale) == ("cpu", None):
                    baseline[i] = (lines, texts)
                    continue
                if i in baseline:
                    seg_equal &= same_lines(baseline[i][0], lines, max(2.0, 0.002 * max(page.size)))
                    rec_equal &= baseline[i][1] == texts
            variants[name] = {"segment_seconds": round(seg_s, 2), "segment_equal": seg_equal or name == "cpu/native",
                              **({"recognise_seconds": round(rec_s, 2), "recognise_equal": rec_equal or name == "cpu/native"}
                                 if a.model else {})}
    report = {"pages": len(pages), "variants": variants,
              "fastest_equal": {s: fastest_equal(variants, s) for s in ("segment", "recognise")}}
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
