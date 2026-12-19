"""Time Kraken's line finder (blla) on generated pages: model load, seconds per page on CPU and MPS, RSS over a run.

Run with the Kraken bundled in the built app (a python with the worktree's fichero-server/src and the app's
app_packages on sys.path), never the Jesuit library. Pages are drawn here from a public-domain Latin text
(Caesar, De bello Gallico I.1). Prints one JSON object.

    python -I scripts/perf/kraken_segment.py <app_packages> <pages> [workdir]
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

TEXT = ("Gallia est omnis divisa in partes tres, quarum unam incolunt Belgae, aliam Aquitani, tertiam qui ipsorum "
        "lingua Celtae, nostra Galli appellantur. Hi omnes lingua, institutis, legibus inter se differunt. ")


def make_page(path: Path, seed: int, lines: int = 33, width: int = 1600, height: int = 2400) -> None:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("L", (width, height), 245)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=30)
    step = (height - 240) // lines
    for i in range(lines):
        text = (TEXT * 2)[(seed * 7 + i * 11) % 60:][:80]
        draw.text((120, 120 + i * step), text, fill=20, font=font)
    img.save(path)


def rss_mb() -> float:
    import psutil

    return psutil.Process().memory_info().rss / 2**20


def main() -> None:
    app_packages, pages = sys.argv[1], int(sys.argv[2])
    work = Path(sys.argv[3] if len(sys.argv) > 3 else tempfile.mkdtemp())
    sys.path[:0] = [app_packages, str(Path(__file__).resolve().parents[2] / "fichero-server" / "src")]
    out: dict = {"pages": pages, "rss_start_mb": round(rss_mb())}
    imgs = []
    for i in range(min(pages, 10)):
        p = work / f"p{i}.png"
        make_page(p, i)
        imgs.append(p)
    import torch
    from kraken import blla
    from PIL import Image
    from fichero_server.llm import kraken_runtime as k

    out["torch"] = torch.__version__
    t = time.perf_counter()
    model = k._segmenter()
    out["model_load_s"] = round(time.perf_counter() - t, 2)
    out["rss_after_load_mb"] = round(rss_mb())
    t = time.perf_counter()
    k._segmenter()
    out["resident_hit_s"] = round(time.perf_counter() - t, 4)

    def run(device: str, n: int) -> dict:
        times, rss, nlines = [], [], []
        for i in range(n):
            with Image.open(imgs[i % len(imgs)]) as im:
                t0 = time.perf_counter()
                seg = blla.segment(im, model=model, device=device)
                times.append(time.perf_counter() - t0)
            nlines.append(len(seg.lines))
            rss.append(rss_mb())
        s = sorted(times[1:] or times)
        return {"first_s": round(times[0], 2), "median_s": round(s[len(s) // 2], 2), "p95_s": round(s[int(len(s) * .95)], 2),
                "lines_per_page": nlines[-1], "rss_peak_mb": round(max(rss)), "rss_end_mb": round(rss[-1]),
                "rss_each_10": [round(r) for r in rss[9::10]]}

    out["cpu"] = run("cpu", pages)
    try:
        out["mps"] = run("mps", min(pages, 20))
    except Exception as exc:  # noqa: BLE001 - reported, not hidden
        out["mps"] = {"error": f"{type(exc).__name__}: {exc}"}
    t = time.perf_counter()
    r = k._segment_raw(imgs[0])
    out["engine_path"] = {"first_s": round(time.perf_counter() - t, 2), "lines": len(r["lines"])}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
