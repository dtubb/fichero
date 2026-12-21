"""Measure every engine Fichero runs: wall, CPU, peak RSS, units/s, a cProfile top-20, and the best variant (the ceiling).

Run with the app's bundled packages on sys.path (a python that can import kraken, mlx_vlm, ...). An engine whose package
or model file is absent is skipped and says why; nothing is downloaded. Inputs are drawn here or are public-domain text;
never private archive pages. Each variant runs `--repeat` times (default 3) and the median is reported with the load
average read before each run (a loaded Mac makes every number slower: re-run when `load_before` is high).

    python -I scripts/perf/engine_bench.py <app_packages> <models_dir> <out.json> [--repeat 3] [--only name,name]
"""
from __future__ import annotations

import cProfile
import io
import json
import os
import pstats
import resource
import statistics
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

TEXT = ("Gallia est omnis divisa in partes tres, quarum unam incolunt Belgae, aliam Aquitani, tertiam qui ipsorum "
        "lingua Celtae, nostra Galli appellantur. ")


class Skip(Exception):
    """An engine that cannot run here: its package or model is not on disk. The message is the reason."""


# An engine is `{variant name: settings}` plus `prepare(settings) -> run`, where `run()` returns the units it did (pages,
# tokens, seconds of audio). Preparing (the model load) is timed apart from running.
Engine = tuple[dict[str, dict[str, Any]], Callable[[dict[str, Any]], Callable[[], float]]]


def _peak_rss_mb() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (2**20 if sys.platform == "darwin" else 2**10), 1)  # bytes on macOS, KiB on Linux


def _top20(profile: cProfile.Profile) -> list[str]:
    out = io.StringIO()
    pstats.Stats(profile, stream=out).sort_stats("cumulative").print_stats(20)
    return [line for line in out.getvalue().splitlines() if line.strip()][-21:]


def measure_variant(prepare: Callable[[dict[str, Any]], Callable[[], float]], settings: dict[str, Any], repeat: int,
                    profile: bool = True) -> dict[str, Any]:
    started = time.perf_counter()
    run = prepare(settings)
    result: dict[str, Any] = {"settings": settings, "load_s": round(time.perf_counter() - started, 3), "runs": []}
    for _ in range(repeat):
        load = os.getloadavg()[0]
        wall, cpu = time.perf_counter(), time.process_time()
        units = run()
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        result["runs"].append({"wall_s": round(wall, 4), "cpu_s": round(cpu, 4), "units": units,
                               "units_per_s": round(units / wall, 3) if wall else 0.0, "load_before": round(load, 1)})
    result["median_units_per_s"] = statistics.median(r["units_per_s"] for r in result["runs"])
    result["median_wall_s"] = statistics.median(r["wall_s"] for r in result["runs"])
    result["median_cpu_s"] = statistics.median(r["cpu_s"] for r in result["runs"])
    result["peak_rss_mb"] = _peak_rss_mb()  # the process's high-water mark so far: an upper bound for this variant
    if profile:
        profiler = cProfile.Profile()
        profiler.runcall(run)
        result["profile_top20"] = _top20(profiler)
    return result


def measure_engine(engine: Engine, repeat: int, profile: bool = True) -> dict[str, Any]:
    variants, prepare = engine
    done = {name: measure_variant(prepare, settings, repeat, profile) for name, settings in variants.items()}
    best, base = max(done, key=lambda n: done[n]["median_units_per_s"]), next(iter(done))
    return {"variants": done,
            "ceiling": {"variant": best, "settings": done[best]["settings"],
                        "units_per_s": done[best]["median_units_per_s"],
                        "speedup_vs_first": round(done[best]["median_units_per_s"]
                                                  / max(done[base]["median_units_per_s"], 1e-9), 2)}}


def run_all(engines: dict[str, Callable[[], Engine]], repeat: int = 3, only: set[str] | None = None,
            profile: bool = True) -> dict[str, Any]:
    report: dict[str, Any] = {"load_average_start": [round(x, 1) for x in os.getloadavg()], "repeat": repeat,
                              "engines": {}}
    for name, build in engines.items():
        if only and name not in only:
            continue
        try:
            report["engines"][name] = measure_engine(build(), repeat, profile)
        except Skip as why:
            report["engines"][name] = {"skipped": str(why)}
        except Exception as exc:  # one engine failing must not hide the others' numbers
            report["engines"][name] = {"failed": f"{type(exc).__name__}: {exc}"}
    return report


def ranked(report: dict[str, Any]) -> list[tuple[str, float]]:
    """Engines that have a ceiling, the biggest speed-up over their first variant first."""
    rows = [(name, e["ceiling"]["speedup_vs_first"]) for name, e in report["engines"].items() if "ceiling" in e]
    return sorted(rows, key=lambda row: -row[1])


# --- inputs ------------------------------------------------------------------------------------------

def make_page(path: Path, seed: int, lines: int = 33, width: int = 1600, height: int = 2400) -> None:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("L", (width, height), 245)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=30)
    step = (height - 240) // lines
    for i in range(lines):
        draw.text((120, 120 + i * step), (TEXT * 2)[(seed * 7 + i * 11) % 60:][:80], fill=20, font=font)
    img.save(path)


def _pages(work: Path, n: int = 4) -> list[Path]:
    paths = []
    for i in range(n):
        path = work / f"page{i}.png"
        make_page(path, i)
        paths.append(path)
    return paths


def _need(module: str) -> None:
    try:
        __import__(module)
    except ImportError as exc:
        raise Skip(f"{module} is not importable: {exc}") from exc


# --- the real engines (heavy imports inside; each skips when its package or model is absent) ---------------

def kraken_segmentation(work: Path, models: Path) -> Engine:
    _need("kraken")
    _need("torch")

    def prepare(settings: dict[str, Any]) -> Callable[[], float]:
        from importlib import resources

        import torch
        from kraken import blla
        from kraken.lib import vgsl
        from PIL import Image

        torch.set_num_threads(settings["threads"])
        model = vgsl.TorchVGSLModel.load_model(resources.files("kraken").joinpath("blla.mlmodel"))
        pages = [Image.open(p).convert("RGB") for p in _pages(work)]

        def run() -> float:
            for page in pages:
                blla.segment(page, model=model, device=settings["device"])
            return float(len(pages))

        return run

    return ({"cpu-4": {"device": "cpu", "threads": 4}, "cpu-8": {"device": "cpu", "threads": 8},
             "mps": {"device": "mps", "threads": 4}}, prepare)


def pdf_render(work: Path, models: Path) -> Engine:
    _need("pypdfium2")

    def prepare(settings: dict[str, Any]) -> Callable[[], float]:
        import pypdfium2 as pdfium
        from PIL import Image

        _pages(work)
        pdf_path = work / "bench.pdf"
        Image.open(work / "page0.png").convert("RGB").save(
            pdf_path, save_all=True, append_images=[Image.open(work / "page1.png").convert("RGB")])
        pdf = pdfium.PdfDocument(str(pdf_path))

        def run() -> float:
            for index in range(len(pdf)):
                pdf[index].render(scale=settings["scale"]).to_pil()
            return float(len(pdf))

        return run

    return ({"scale-1.0": {"scale": 1.0}, "scale-1.5": {"scale": 1.5}, "scale-2.0": {"scale": 2.0}}, prepare)


def embedder(work: Path, models: Path) -> Engine:
    _need("fastembed")
    cache = models / "embeddings"
    if not cache.exists():
        raise Skip(f"no embedder cache at {cache}")

    def prepare(settings: dict[str, Any]) -> Callable[[], float]:
        from fastembed import TextEmbedding

        model = TextEmbedding("intfloat/multilingual-e5-large", cache_dir=str(cache), local_files_only=True)
        chunks = [(TEXT * 8)[i:i + 700] for i in range(32)]

        def run() -> float:
            list(model.embed(chunks, batch_size=settings["batch"]))
            return float(len(chunks))

        return run

    return ({"batch-8": {"batch": 8}, "batch-32": {"batch": 32}}, prepare)


def mlx_whisper(work: Path, models: Path) -> Engine:
    _need("mlx_whisper")
    found = sorted((models / "whisper").glob("*"))
    clip = work / "clip.wav"
    if not found:
        raise Skip(f"no whisper model under {models / 'whisper'}")
    if not clip.exists():
        raise Skip("no public audio clip: put a short public-domain clip at clip.wav in the work folder")

    def prepare(settings: dict[str, Any]) -> Callable[[], float]:
        import mlx_whisper as mw

        def run() -> float:
            out = mw.transcribe(str(clip), path_or_hf_repo=str(found[0]), fp16=settings["fp16"])
            return float(out["segments"][-1]["end"]) if out.get("segments") else 0.0  # seconds of audio

        return run

    return ({"fp16": {"fp16": True}, "fp32": {"fp16": False}}, prepare)


def mlx_vision(work: Path, models: Path) -> Engine:
    _need("mlx_vlm")
    cards = sorted((models / "hf" / "hub").glob("models--mlx-community--*"))
    if not cards:
        raise Skip(f"no mlx-community vision model under {models / 'hf' / 'hub'}")
    variants = {c.name.split("--", 2)[-1]: {"card": c.name.removeprefix("models--").replace("--", "/")}
                for c in cards[:4]}  # 4-bit and 8-bit builds of a card show as separate names

    def prepare(settings: dict[str, Any]) -> Callable[[], float]:
        from mlx_vlm import generate, load

        model, processor = load(settings["card"])
        pages = [str(p) for p in _pages(work, 2)]

        def run() -> float:
            tokens = 0
            for page in pages:
                result = generate(model, processor, "Transcribe the text.", image=[page], max_tokens=128, verbose=False)
                tokens += int(getattr(result, "generation_tokens", 0))
            return float(tokens)  # tokens, so units/s is tokens/s

        return run

    return variants, prepare


def apple_vision(work: Path, models: Path) -> Engine:
    _need("Vision")

    def prepare(settings: dict[str, Any]) -> Callable[[], float]:
        import Vision
        from Foundation import NSURL

        pages = _pages(work)

        def run() -> float:
            for page in pages:
                request = Vision.VNRecognizeTextRequest.alloc().init()
                request.setRecognitionLevel_(settings["level"])
                handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(
                    NSURL.fileURLWithPath_(str(page)), None)
                handler.performRequests_error_([request], None)
            return float(len(pages))

        return run

    return ({"fast": {"level": 1}, "accurate": {"level": 0}}, prepare)  # VNRequestTextRecognitionLevelFast is 1


def engines(work: Path, models: Path) -> dict[str, Callable[[], Engine]]:
    return {"kraken-segmentation": lambda: kraken_segmentation(work, models),
            "pdf-render": lambda: pdf_render(work, models), "embedder": lambda: embedder(work, models),
            "mlx-whisper": lambda: mlx_whisper(work, models), "mlx-vision": lambda: mlx_vision(work, models),
            "apple-vision": lambda: apple_vision(work, models)}


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]

    def flag(name: str, default: str) -> str:
        return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

    app_packages, models, out = args[0], Path(args[1]), Path(args[2])
    sys.path[:0] = [app_packages]
    only = set(flag("--only", "").split(",")) - {""}
    work = Path(tempfile.mkdtemp(prefix="engine-bench-"))
    report = run_all(engines(work, models), int(flag("--repeat", "3")), only or None)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({n: e.get("ceiling") or e for n, e in report["engines"].items()}, indent=2))


if __name__ == "__main__":
    main()
