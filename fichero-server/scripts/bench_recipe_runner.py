#!/usr/bin/env python3
"""Recipe-runner benchmark (#8214): the same fixture pages, a warm model, one run per setting, each recording pages/minute,
CPU, GPU, peak memory and swap growth. Settings are the Kraken device (cpu or gpu, `FICHERO_COMPUTE_DEVICE`) and how many pages
are read at once. Numbers are for the Mac it runs on; nothing here picks a setting.

    PYTHONPATH=fichero-server/src python fichero-server/scripts/bench_recipe_runner.py --model MODEL_PATH --pages 100 --concurrency 1,2,4 --device cpu,gpu
"""
from __future__ import annotations

import argparse
import json
import os
import re
import resource
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

_GPU_UTILISATION = re.compile(rb'"Device Utilization %"\s*=\s*(\d+)')


def gpu_utilisation() -> int | None:
    """The GPU's busy percent now, from the IOKit accelerator entry; None where this Mac does not say."""
    try:
        out = subprocess.run(["ioreg", "-r", "-d", "1", "-c", "IOAccelerator"], capture_output=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    found = _GPU_UTILISATION.findall(out)
    return max(int(n) for n in found) if found else None


def _cpu_seconds() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return usage.ru_utime + usage.ru_stime


def measure(read_page: Callable[[Path], Any], pages: list[Path], concurrency: int, *,
            gpu: Callable[[], int | None] = gpu_utilisation, interval: float = 1.0) -> dict[str, Any]:
    """Read every page, `concurrency` at once: pages/minute, CPU (percent of one core, so 400 is four busy cores), GPU mean and
    peak percent, peak resident memory and swap growth (`throttle.PeakMemory`, the sampler a step's own record uses)."""
    from fichero_server.execution.throttle import PeakMemory

    peak, gpu_seen, stop = PeakMemory(interval=interval).start(), [], threading.Event()

    def sample_gpu() -> None:
        while not stop.is_set():
            value = gpu()
            if value is not None:
                gpu_seen.append(value)
            stop.wait(interval)

    watcher = threading.Thread(target=sample_gpu, daemon=True)
    watcher.start()
    cpu_before, started, latencies = _cpu_seconds(), time.perf_counter(), []

    def timed(path: Path) -> None:
        began = time.perf_counter()
        read_page(path)
        latencies.append(time.perf_counter() - began)

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(timed, pages))
    wall = time.perf_counter() - started
    cpu = _cpu_seconds() - cpu_before
    stop.set()
    watcher.join()
    peak.stop()
    latencies.sort()
    return {"pages": len(pages), "concurrency": concurrency, "wall_seconds": round(wall, 2),
            "pages_per_minute": round(len(pages) * 60 / wall, 1) if wall else None,
            "p50_page_seconds": round(latencies[len(latencies) // 2], 2) if latencies else None,
            "p95_page_seconds": round(latencies[int(len(latencies) * 0.95)], 2) if latencies else None,
            "cpu_percent": round(cpu * 100 / wall) if wall else None,
            "gpu_mean_percent": round(sum(gpu_seen) / len(gpu_seen)) if gpu_seen else None,
            "gpu_peak_percent": max(gpu_seen) if gpu_seen else None,
            **peak.pressure()}


def fixture_pages(directory: Path, count: int) -> list[Path]:
    """`count` page images of ruled, written-looking lines: the same pages for every setting."""
    from PIL import Image, ImageDraw

    out = []
    for n in range(count):
        image = Image.new("RGB", (1400, 1900), (244, 240, 230))
        draw = ImageDraw.Draw(image)
        for row in range(60, 1800, 70):
            draw.text((80, row), f"page {n} line {row} " + "una linea de texto " * 4, fill=(30, 30, 30))
        out.append(directory / f"page{n:04d}.png")
        image.save(out[-1])
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True, help="path of the recognition model, loaded once before any timing")
    parser.add_argument("--pages", type=int, default=100)
    parser.add_argument("--concurrency", default="1,2,4")
    parser.add_argument("--device", default="cpu,gpu")
    args = parser.parse_args(argv)
    from fichero_server.llm.kraken_runtime import recognize_lines

    with tempfile.TemporaryDirectory() as tmp:
        pages = fixture_pages(Path(tmp), args.pages)
        recognize_lines(pages[0], args.model)  # warm: the model resident before the first timed page
        rows = []
        for device in args.device.split(","):
            os.environ["FICHERO_COMPUTE_DEVICE"] = device
            for concurrency in (int(c) for c in args.concurrency.split(",")):
                rows.append({"device": device, **measure(lambda p: recognize_lines(p, args.model), pages, concurrency)})
                print(json.dumps(rows[-1]), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
