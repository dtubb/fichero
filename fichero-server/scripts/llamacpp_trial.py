"""A measured trial of llama.cpp (GGUF) against MLX on the same inputs (#8275). It changes no product code.

Run it from a scratch venv that has `mlx-lm`, `mlx-vlm` and `llama-cpp-python` (built with Metal); never from the app's
bundle. One worker process per (runtime, kind) so each peak memory is that runtime's own:

    python fichero-server/scripts/llamacpp_trial.py run --set <gt set dir> --out results.json \
        --mlx-text <dir> --mlx-vision <dir> --gguf-text <file> --gguf-vision <file> --gguf-mmproj <file>
    python fichero-server/scripts/llamacpp_trial.py report results.json      # the markdown tables

Inputs: `--lines` (50) text lines of a public PAGE-XML ground-truth set, cropped from their page images and read by a
vision-language model, plus one page; and one fixed text task. Every call is greedy (temperature 0).
"""
from __future__ import annotations

import argparse
import json
import re
import resource
import statistics
import subprocess
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterator, Protocol

VISION_PROMPT = "Transcribe the text in this image exactly as printed, in one line. Reply with the text only."
TEXT_PROMPT = (
    "Correct the spelling mistakes in this sentence and reply with the corrected sentence only: "
    "'The quik brown fox jumpd over the lazzy dog, and the old scribe wrot his name in the marign of the pge.'"
)
PAGE_MAX_TOKENS = 256
LINE_MAX_TOKENS = 96
TEXT_MAX_TOKENS = 64
TEXT_REPEATS = 5


@dataclass
class Generation:
    text: str
    first_token_s: float
    tokens: int
    total_s: float


class Runtime(Protocol):
    name: str

    def load(self) -> None: ...

    def generate(self, prompt: str, image: Path | None, max_tokens: int) -> Generation: ...

    def close(self) -> None: ...


# --- the data -------------------------------------------------------------------------------------------------------


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def edit_distance(a: str, b: str) -> int:
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        row = [i]
        for j, cb in enumerate(b, 1):
            row.append(min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = row
    return previous[-1]


def cer(reference: str, hypothesis: str) -> float:
    """Character error rate after NFC and whitespace folding: edits over the reference's length."""
    ref, hyp = _norm(reference), _norm(hypothesis)
    return edit_distance(ref, hyp) / len(ref) if ref else float(bool(hyp))


def page_lines(xml_path: Path) -> list[tuple[tuple[int, int, int, int], str]]:
    """(left, top, right, bottom), text of every PAGE-XML TextLine that has its own text."""
    lines = []
    for el in ET.parse(xml_path).getroot().iter():
        if el.tag.rsplit("}", 1)[-1] != "TextLine":
            continue
        ns = el.tag[: el.tag.index("}") + 1] if "}" in el.tag else ""
        coords, equiv = el.find(f"{ns}Coords"), el.find(f"{ns}TextEquiv/{ns}Unicode")
        if coords is None or equiv is None or not (equiv.text or "").strip():
            continue
        points = [tuple(int(float(v)) for v in p.split(",")) for p in coords.get("points", "").split()]
        if points:
            xs, ys = [p[0] for p in points], [p[1] for p in points]
            lines.append(((min(xs), min(ys), max(xs), max(ys)), equiv.text.strip()))
    return lines


def pick_lines(set_dir: Path, count: int, min_chars: int = 25) -> list[tuple[Path, tuple[int, int, int, int], str]]:
    """`count` lines spread evenly over the set's pages (page image, box, ground truth), the same every run."""
    pool: list[list[tuple[Path, tuple[int, int, int, int], str]]] = []
    for xml in sorted(set_dir.glob("*.xml")):
        image = next((xml.with_suffix(s) for s in (".jpg", ".png", ".tif") if xml.with_suffix(s).exists()), None)
        found = [(image, box, text) for box, text in page_lines(xml) if len(text) >= min_chars and box[2] - box[0] > 200]
        if image is not None and found:
            pool.append(found)
    if not pool:
        raise SystemExit(f"no usable lines in {set_dir}")
    chosen = []
    for k in range(count):
        page = pool[k % len(pool)]
        chosen.append(page[(k // len(pool)) * 7 % len(page)])
    return chosen


def crop_lines(chosen, out_dir: Path) -> list[Path]:
    from PIL import Image

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, (image, box, _) in enumerate(chosen):
        target = out_dir / f"line-{i:02d}.png"
        with Image.open(image) as page:
            left, top, right, bottom = box
            page.convert("RGB").crop((max(0, left - 4), max(0, top - 4), right + 4, bottom + 4)).save(target)
        paths.append(target)
    return paths


def shrink_page(image: Path, out: Path, width: int = 1000) -> Path:
    from PIL import Image

    with Image.open(image) as page:
        page = page.convert("RGB")
        page.resize((width, round(page.height * width / page.width))).save(out)
    return out


# --- measuring ------------------------------------------------------------------------------------------------------


@dataclass
class Result:
    runtime: str
    kind: str
    load_s: float = 0.0
    first_token_ms: float = 0.0
    tokens_per_s: float = 0.0
    page_latency_s: float | None = None
    peak_memory_mb: float = 0.0
    cer: float | None = None
    outputs: list[str] = field(default_factory=list)


def peak_memory_mb() -> float:
    """The process's own high-water mark (macOS reports bytes, Linux kilobytes)."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 1e6 if sys.platform == "darwin" else peak / 1e3


def measure(runtime: Runtime, kind: str, *, lines=(), truths=(), page: Path | None = None) -> Result:
    """Load, warm up once, then run every input; the numbers are medians over the inputs."""
    started = time.perf_counter()
    runtime.load()
    result = Result(runtime=runtime.name, kind=kind, load_s=time.perf_counter() - started)
    if kind == "vision":
        runtime.generate(VISION_PROMPT, lines[0], 8)  # the first image call compiles kernels: not a result
        runs = [runtime.generate(VISION_PROMPT, line, LINE_MAX_TOKENS) for line in lines]
        if page is not None:
            began = time.perf_counter()
            runtime.generate(VISION_PROMPT, page, PAGE_MAX_TOKENS)
            result.page_latency_s = time.perf_counter() - began
        result.cer = statistics.fmean(cer(t, g.text) for t, g in zip(truths, runs)) if truths else None
    else:
        runtime.generate(TEXT_PROMPT, None, 8)
        runs = [runtime.generate(TEXT_PROMPT, None, TEXT_MAX_TOKENS) for _ in range(TEXT_REPEATS)]
    result.outputs = [g.text for g in runs]
    result.first_token_ms = statistics.median(g.first_token_s for g in runs) * 1000
    rates = [(g.tokens - 1) / (g.total_s - g.first_token_s) for g in runs if g.tokens > 1 and g.total_s > g.first_token_s]
    result.tokens_per_s = statistics.median(rates) if rates else 0.0
    result.peak_memory_mb = peak_memory_mb()
    runtime.close()
    return result


def agreement(a: Result, b: Result) -> dict[str, float]:
    """How alike two runtimes' outputs are on the same inputs: the identical share and the mean CER of one against the other."""
    pairs = list(zip(a.outputs, b.outputs))
    return {
        "identical": sum(_norm(x) == _norm(y) for x, y in pairs) / len(pairs),
        "cer_between": statistics.fmean(cer(x, y) for x, y in pairs),
    }


# --- the two runtimes -----------------------------------------------------------------------------------------------


def _timed(stream: Iterator, text_of) -> Generation:
    """First-token latency is the time to the first non-empty piece; tokens are the non-empty pieces."""
    began, first, tokens, parts = time.perf_counter(), None, 0, []
    for item in stream:
        piece = text_of(item)
        if not piece:
            continue
        if first is None:
            first = time.perf_counter() - began
        tokens += 1
        parts.append(piece)
    total = time.perf_counter() - began
    return Generation("".join(parts).strip(), first if first is not None else total, tokens, total)


class MlxText:
    name = "mlx"

    def __init__(self, path: str):
        self.path = path

    def load(self) -> None:
        from mlx_lm import load

        self.model, self.tokenizer = load(self.path)

    def generate(self, prompt: str, image: Path | None, max_tokens: int) -> Generation:
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        chat = self.tokenizer.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, tokenize=False)
        stream = stream_generate(self.model, self.tokenizer, chat, max_tokens=max_tokens, sampler=make_sampler(temp=0.0))
        return _timed(stream, lambda r: r.text)

    def close(self) -> None:
        self.model = self.tokenizer = None


class MlxVision:
    name = "mlx"

    def __init__(self, path: str):
        self.path = path

    def load(self) -> None:
        from mlx_vlm import load

        self.model, self.processor = load(self.path)
        self.config = self.model.config

    def generate(self, prompt: str, image: Path | None, max_tokens: int) -> Generation:
        from mlx_vlm import stream_generate
        from mlx_vlm.prompt_utils import apply_chat_template

        chat = apply_chat_template(self.processor, self.config, prompt, num_images=1)
        stream = stream_generate(self.model, self.processor, chat, image=[str(image)], max_tokens=max_tokens, temperature=0.0)
        return _timed(stream, lambda r: r.text)

    def close(self) -> None:
        self.model = self.processor = None


class LlamaCpp:
    name = "llama.cpp"

    def __init__(self, path: str, mmproj: str | None = None):
        self.path, self.mmproj = path, mmproj

    def load(self) -> None:
        from llama_cpp import Llama

        handler = None
        if self.mmproj:
            from llama_cpp.llama_chat_format import Qwen25VLChatHandler

            handler = Qwen25VLChatHandler(clip_model_path=self.mmproj, verbose=False)
        self.llm = Llama(model_path=self.path, n_gpu_layers=-1, n_ctx=8192, chat_handler=handler, verbose=False)

    def generate(self, prompt: str, image: Path | None, max_tokens: int) -> Generation:
        import base64

        content: str | list[dict] = prompt  # the text-only chat template concatenates a plain string
        if image is not None:
            content = [{"type": "text", "text": prompt}]
            uri = "data:image/png;base64," + base64.b64encode(image.read_bytes()).decode()
            content.insert(0, {"type": "image_url", "image_url": {"url": uri}})
        stream = self.llm.create_chat_completion(
            messages=[{"role": "user", "content": content}], max_tokens=max_tokens, temperature=0.0, stream=True
        )
        return _timed(stream, lambda chunk: chunk["choices"][0]["delta"].get("content") or "")

    def close(self) -> None:
        self.llm.close()


# --- command line ---------------------------------------------------------------------------------------------------


def _worker(args) -> None:
    lines = sorted(Path(args.lines_dir).glob("line-*.png")) if args.lines_dir else []
    truths = json.loads(Path(args.truths).read_text()) if args.truths else []
    page = Path(args.page) if args.page else None
    if args.worker == "mlx-text":
        runtime, kind = MlxText(args.model), "text"
    elif args.worker == "mlx-vision":
        runtime, kind = MlxVision(args.model), "vision"
    elif args.worker == "gguf-text":
        runtime, kind = LlamaCpp(args.model), "text"
    else:
        runtime, kind = LlamaCpp(args.model, args.mmproj), "vision"
    print("RESULT " + json.dumps(asdict(measure(runtime, kind, lines=lines, truths=truths, page=page))))


def _run(args) -> None:
    out = Path(args.out)
    work = out.parent / "trial-inputs"
    chosen = pick_lines(Path(args.set), args.lines)
    crop_lines(chosen, work / "lines")
    truths = work / "truths.json"
    truths.write_text(json.dumps([t for _, _, t in chosen], ensure_ascii=False))
    page = shrink_page(chosen[0][0], work / "page.png")
    common = ["--lines-dir", str(work / "lines"), "--truths", str(truths), "--page", str(page)]
    jobs = [
        ("mlx-text", args.mlx_text, [], []),
        ("gguf-text", args.gguf_text, [], []),
        ("mlx-vision", args.mlx_vision, common, []),
        ("gguf-vision", args.gguf_vision, common, ["--mmproj", args.gguf_mmproj]),
    ]
    results = {}
    for name, model, extra, more in jobs:
        proc = subprocess.run(
            [sys.executable, __file__, "worker", name, "--model", model, *extra, *more], capture_output=True, text=True
        )
        row = next((ln for ln in proc.stdout.splitlines() if ln.startswith("RESULT ")), None)
        if row is None:
            sys.stderr.write(proc.stderr[-2000:])
            raise SystemExit(f"{name} produced no result (exit {proc.returncode})")
        results[name] = json.loads(row[7:])
    results["truths"] = json.loads(truths.read_text())
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1))


def report(results: dict) -> str:
    rows = ["| runtime | kind | load s | first token ms | tokens/s | page s | peak MB | CER |", "|---|---|---|---|---|---|---|---|"]
    for key in ("mlx-text", "gguf-text", "mlx-vision", "gguf-vision"):
        r = results[key]
        page = f"{r['page_latency_s']:.1f}" if r["page_latency_s"] is not None else "-"
        c = f"{r['cer']:.3f}" if r["cer"] is not None else "-"
        rows.append(
            f"| {r['runtime']} | {r['kind']} | {r['load_s']:.1f} | {r['first_token_ms']:.0f} | {r['tokens_per_s']:.1f} | {page} | "
            f"{r['peak_memory_mb']:.0f} | {c} |"
        )
    for kind in ("text", "vision"):
        ag = agreement(Result(**results[f"mlx-{kind}"]), Result(**results[f"gguf-{kind}"]))
        rows.append(f"\n{kind}: {ag['identical'] * 100:.0f}% of outputs identical, mean CER between the two {ag['cer_between']:.3f}")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--set", required=True)
    run.add_argument("--out", required=True)
    run.add_argument("--lines", type=int, default=50)
    for flag in ("mlx-text", "mlx-vision", "gguf-text", "gguf-vision", "gguf-mmproj"):
        run.add_argument(f"--{flag}", required=True)
    worker = sub.add_parser("worker")
    worker.add_argument("worker", choices=["mlx-text", "gguf-text", "mlx-vision", "gguf-vision"])
    worker.add_argument("--model", required=True)
    worker.add_argument("--mmproj")
    worker.add_argument("--lines-dir")
    worker.add_argument("--truths")
    worker.add_argument("--page")
    rep = sub.add_parser("report")
    rep.add_argument("results")
    args = parser.parse_args(argv)
    if args.command == "run":
        _run(args)
    elif args.command == "worker":
        _worker(args)
    else:
        print(report(json.loads(Path(args.results).read_text())))


if __name__ == "__main__":
    main()
