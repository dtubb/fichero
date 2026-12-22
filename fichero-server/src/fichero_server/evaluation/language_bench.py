#!/usr/bin/env python3
"""Language bench: score Fichero's own reading against ground-truth sets, through its own CLI (#8272, #8277, #8280).

  python -m fichero_server.evaluation.language_bench --sets DIR --history FILE.jsonl --mode fake-cloud [--only slug,slug]
         [--pages-per-set 3] [--threshold 0.02] [--work DIR]

One reusable harness for every language and script: nothing here names one, they appear only as ground-truth data.
For each set under --sets (a folder of page images, each beside its reference: PAGE XML, ALTO, hOCR, Tesseract box or a plain
text file of the same stem) it takes a stratified sample, starts a scratch engine (FICHERO_ENV=test, its own HOME and base path,
a UDS and a TCP port that is not 8765), and drives it ONLY through `python -m fichero_cli`: library create, import, the reading,
export of each page. The pages' text is scored against the reference by the engine's own evaluation code
(`training.evaluation.score_page` and `word_errors`: the one CER function, the one WER). One row per set is appended to
--history (a JSONL file) and the change against that set's last row in the same mode is printed; a set whose error rate rose
by more than --threshold on any pass is flagged, and the run exits 1.

Modes:
  --mode fake-cloud  token-free canned readings (the reference with every Nth character dropped, a second pass with fewer
                     dropped), imported as passes through the CLI: speed and plumbing, with a known score.
  --mode local       the recipe's own readers on this Mac (Apple Vision, Kraken, MLX): `recipes` commands through the CLI.
  --mode cloud       the same with cloud readers allowed under --cloud-cap-usd.
The ground-truth folder is only read; its images are copied into --work, never into the repository."""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable

IMAGES = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
REFERENCES = {".xml", ".hocr", ".box", ".txt"}
PASS_FIRST = "first-read"
FIRST_READ_DROP, REVIEW_DROP = 20, 50  # --mode fake-cloud: every Nth character of a line is dropped (CER about 1/N)


# --- the reference: lines of text from whatever the ground truth is written in -------------------------------------------

def _alto_lines(text: str) -> list[str]:
    root = _xml(text)
    out = []
    for line in (e for e in root.iter() if e.tag.rsplit("}", 1)[-1] == "TextLine"):
        words = [e.get("CONTENT") or "" for e in line.iter() if e.tag.rsplit("}", 1)[-1] == "String"]
        if any(words):
            out.append(" ".join(w for w in words if w))
    return out


def _xml(text: str):
    from fichero_server.security.xml_security import parse_xml_string

    return parse_xml_string(text)


def _page_lines(text: str) -> list[str]:
    from fichero_server.checking.line_check import page_lines

    return [ln["text"] for ln in page_lines(text) if ln["text"]]


def _hocr_lines(text: str) -> list[str]:
    out = []
    for m in re.finditer(r"<span[^>]*class=['\"]ocr_line['\"][^>]*>(.*?)</span>\s*(?=<span[^>]*class=['\"]ocr_line|</p>|</div>|$)",
                         text, re.S):
        words = re.sub(r"<[^>]+>", " ", m.group(1))
        words = " ".join(words.split())
        if words:
            out.append(words)
    return out


def _box_lines(text: str) -> list[str]:
    """A Tesseract box file is one row per character (`char left bottom right top page`): a new line starts where the
    row's vertical position moves by more than the character's own height."""
    lines: list[str] = []
    current, last_mid = "", None
    for row in text.splitlines():
        parts = row.split(" ")
        if len(parts) < 5:
            continue
        char, (_, b, _, t) = parts[0], (parts[1], int(parts[2]), parts[3], int(parts[4]))
        mid, height = (b + t) / 2, max(abs(t - b), 1)
        if last_mid is not None and abs(mid - last_mid) > height:
            lines.append(current)
            current = ""
        current += char
        last_mid = mid
    if current:
        lines.append(current)
    return [ln for ln in lines if ln.strip()]


def reference_lines(path: Path) -> list[str]:
    """The reference's lines in reading order: [] for a file with no text (a layout-only set)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    ext = path.suffix.lower()
    if ext == ".xml":
        if "<alto" in text[:2000].lower():
            return _alto_lines(text)
        if "PcGts" in text[:4000]:
            return _page_lines(text)
        return []
    if ext == ".hocr":
        return _hocr_lines(text)
    if ext == ".box":
        return _box_lines(text)
    if ext == ".txt":
        return [ln.strip() for ln in text.splitlines() if ln.strip()]
    return []


def script_of(lines: list[str]) -> str:
    """The script most of the letters are written in (the first word of the Unicode name: ARABIC, CHEROKEE, ...)."""
    counts: dict[str, int] = {}
    for ch in "".join(lines):
        if ch.isalpha():
            name = unicodedata.name(ch, "").split(" ")[0] or "UNKNOWN"
            counts[name] = counts.get(name, 0) + 1
    return max(counts, key=counts.get) if counts else "NONE"


# --- the sample ----------------------------------------------------------------------------------------------------

def pairs_in(folder: Path) -> list[tuple[Path, Path]]:
    """(image, reference) for each image with a reference of the same stem that holds text, in name order."""
    refs: dict[str, Path] = {}
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() in REFERENCES and not p.name.startswith("."):
            refs.setdefault(p.stem, p)
    found = []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() in IMAGES and p.stem in refs:
            found.append((p, refs[p.stem]))
    return [(i, r) for i, r in found if reference_lines(r)]


def stratified(items: list, n: int) -> list:
    """n items spread evenly over the sorted list (first, last and between), the same ones every run."""
    if n >= len(items):
        return list(items)
    if n <= 1:
        return items[:1]
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


# --- scoring ---------------------------------------------------------------------------------------------------------

def score_pass(pages: list[tuple[list[str], list[str]]]) -> dict[str, Any]:
    """CER and WER over (reference lines, read lines) pages, by the engine's own evaluation code. The CER is the
    micro average under the default policy: summed distance over summed reference characters."""
    from fichero_server.training.evaluation import score_page, word_errors
    from fichero_server.workflows.transcription_accuracy import DEFAULT_POLICY_NAME

    distance = chars = wdistance = words = 0
    for reference, reads in pages:
        s = score_page(reference, reads).get(DEFAULT_POLICY_NAME) or {}
        if s.get("cer") is None:
            continue
        distance += s["distance"]
        chars += s["reference_chars"]
        w = word_errors(reference, reads)
        wdistance += w["distance"]
        words += w["reference_words"]
    return {"cer": distance / chars if chars else None, "wer": wdistance / words if words else None,
            "reference_chars": chars, "pages": len(pages)}


# --- the history -----------------------------------------------------------------------------------------------------

def last_row(history: Path, slug: str, mode: str) -> dict[str, Any] | None:
    if not history.is_file():
        return None
    found = None
    for line in history.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("set") == slug and row.get("mode") == mode and not row.get("skipped"):
            found = row
    return found


def compare(previous: dict[str, Any] | None, row: dict[str, Any], threshold: float) -> dict[str, Any]:
    """Per pass, the change of CER and WER since the last run of the set (None without one), and the passes that got
    worse by more than the threshold (an absolute rate, 0.02 = two points)."""
    changes: dict[str, Any] = {}
    worse: list[str] = []
    for name, now in (row.get("passes") or {}).items():
        before = ((previous or {}).get("passes") or {}).get(name)
        change = {}
        for metric in ("cer", "wer"):
            a, b = (before or {}).get(metric), now.get(metric)
            change[metric] = None if a is None or b is None else b - a
        changes[name] = change
        if change["cer"] is not None and change["cer"] > threshold:
            worse.append(name)
    return {"changes": changes, "worse": worse, "had_previous": previous is not None}


def _pct(x: float | None) -> str:
    return "-" if x is None else f"{100 * x:.1f}%"


def _delta(x: float | None) -> str:
    return "new" if x is None else f"{100 * x:+.1f}"


def say(row: dict[str, Any], diff: dict[str, Any]) -> list[str]:
    if row.get("skipped"):
        return [f"{row['set']}: skipped - {row['skipped']}"]
    out = [f"{row['set']} [{row['script']}] {row['pages']} pages"]
    for name, now in row["passes"].items():
        ch = diff["changes"].get(name, {})
        flag = "  WORSE" if name in diff["worse"] else ""
        out.append(f"  {name}: CER {_pct(now['cer'])} ({_delta(ch.get('cer'))} pts)  WER {_pct(now['wer'])} "
                   f"({_delta(ch.get('wer'))} pts){flag}")
    return out


# --- the engine and the CLI --------------------------------------------------------------------------------------------

def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Cli:
    """`python -m fichero_cli --json ...` against one scratch engine: the only way this harness touches Fichero."""

    def __init__(self, env: dict[str, str], library: str):
        self.env, self.library = env, library

    def run(self, *args: str, library: bool = True, check: bool = True) -> Any:
        cmd = [sys.executable, "-m", "fichero_cli", "--json"] + (["--library", self.library] if library else []) + list(args)
        r = subprocess.run(cmd, env=self.env, capture_output=True, text=True)
        if check and r.returncode != 0:
            raise RuntimeError(f"fichero {' '.join(args[:3])} failed ({r.returncode}): {(r.stderr or r.stdout)[-600:]}")
        try:
            return json.loads(r.stdout) if r.stdout.strip() else None
        except ValueError:
            return r.stdout


class ScratchEngine:
    """A throwaway engine: FICHERO_ENV=test, its own HOME and base path, a UDS and a TCP port that is not 8765."""

    def __init__(self, work: Path):
        self.work, self.ep, self.env = work, None, {}

    def __enter__(self) -> "ScratchEngine":
        scripts = Path(__file__).resolve().parents[3] / "scripts"
        sys.path.insert(0, str(scripts))
        # dev-only helper from the repo's scripts/ (not a package the bundle carries), so it is loaded by name, not imported at module scope
        start_engine = importlib.import_module("_engine_harness").start_engine

        home = self.work / "home"
        (self.work / "tmp").mkdir(parents=True, exist_ok=True)
        home.mkdir(exist_ok=True)
        model_store = os.environ.get("FICHERO_MODEL_STORE_ROOT") or str(Path.home() / "Library" / "Application Support" / "Fichero")
        os.environ.update({"FICHERO_ENV": "test", "FICHERO_TCP_PORT": str(_free_port()), "HOME": str(home),
                           "FICHERO_MODEL_STORE_ROOT": model_store, "FICHERO_LIBRARY_ALLOWED_ROOTS": str(self.work),
                           "TMPDIR": str(self.work / "tmp")})
        self.ep = start_engine(transport="uds", log_dir=str(self.work), base_path=str(self.work / "base"), ready_timeout=180)
        self.env = dict(os.environ, FICHERO_UDS=self.ep.uds_path, FICHERO_API_KEY=self.ep.token)
        return self

    def __exit__(self, *_exc) -> None:
        if self.ep:
            self.ep.stop()


class StandInEngine:
    """--stand-in: no engine at all (an engine start and each CLI call take minutes on a loaded Mac, far past a guard's budget)."""

    env: dict[str, str] = {}

    def __init__(self, work: Path):
        pass

    def __enter__(self) -> "StandInEngine":
        return self

    def __exit__(self, *_exc) -> None:
        return None


class StandInCli:
    """What the CLI answers for the commands --mode fake-cloud sends: the imported images as documents, a pass per import-page,
    the pass's own PAGE text back from export. A command it does not know raises: the bench and this stand-in move together."""

    imports: list[str] = []

    def __init__(self, env: dict[str, str], library: str):
        self.library = library
        self.passes: dict[str, str] = {}

    def run(self, *args: str, library: bool = True, check: bool = True) -> Any:
        if args[0] == "library":
            return {"status": "created"}
        if args[0] == "import":
            StandInCli.imports = sorted(p.name for p in Path(args[1]).iterdir())
            return {"documents": StandInCli.imports}
        if args[:2] == ("docs", "list-documents"):
            return {"items": [{"id": f"doc-{n}", "name": n, "doc_type": "page"} for n in StandInCli.imports]
                    + [{"id": "folder", "name": "Sources", "doc_type": "folder"}]}
        if args[0] == "import-page":
            self.passes[f"{args[1]}:{args[-1]}"] = Path(args[2]).read_text(encoding="utf-8")
            return {"pass_id": args[-1]}
        if args[:2] == ("export", "page"):
            out = Path(args[args.index("--output") + 1])
            out.write_text(self.passes[f"{args[2]}:{args[args.index('--pass') + 1]}"], encoding="utf-8")
            return {"path": str(out)}
        raise AssertionError(f"the bench sent a command the stand-in does not know: {args}")


# --- reading: the modes ------------------------------------------------------------------------------------------------

def canned(lines: list[str], every: int) -> list[str]:
    """The reference with every Nth character of each line dropped: a reading with a known error rate (about 1/N)."""
    return ["".join(c for i, c in enumerate(ln, 1) if i % every) for ln in lines]


def canned_page_xml(lines: list[str]) -> str:
    """A PAGE file of lines stacked on a plain grid, for `import-page`: the text is what is scored, not the geometry."""
    from xml.sax.saxutils import escape

    h, w = 60, 1000
    rows = []
    for i, text in enumerate(lines):
        y = 10 + i * h
        box = f"10,{y} {w},{y} {w},{y + h - 10} 10,{y + h - 10}"
        rows.append(f'<TextLine id="l{i}"><Coords points="{box}"/><Baseline points="10,{y + h - 15} {w},{y + h - 15}"/>'
                    f"<TextEquiv><Unicode>{escape(text)}</Unicode></TextEquiv></TextLine>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15">'
            f'<Page imageFilename="x" imageWidth="{w + 20}" imageHeight="{10 + len(lines) * h}"><TextRegion id="r0">'
            + "".join(rows) + "</TextRegion></Page></PcGts>")


def page_documents(cli: Cli) -> dict[str, str]:
    """{file stem: document id} of the pages in the library, from `docs list-documents`."""
    answer = cli.run("docs", "list-documents", "--limit", "10000")
    items = answer.get("items") if isinstance(answer, dict) else answer
    return {Path(d["name"]).stem: d["id"] for d in items or [] if d.get("doc_type") != "folder" and d.get("name")}


def export_lines(cli: Cli, doc_id: str, out: Path, pass_id: str | None = None) -> list[str]:
    """One page's text for a pass, as the engine exports it (PAGE XML through `export page`)."""
    target = out / f"{doc_id}-{pass_id or 'working'}.xml"
    args = ["export", "page", doc_id, "--format", "pagexml", "--output", str(target)]
    if pass_id:
        args += ["--pass", pass_id]
    cli.run(*args)
    return _page_lines(target.read_text(encoding="utf-8"))


def read_fake(cli: Cli, docs: dict[str, str], sample: list[tuple[Path, Path]], work: Path) -> dict[str, dict[str, list[str]]]:
    """fake-cloud: import a canned pass and a better canned review pass per page, read each back by export."""
    passes: dict[str, dict[str, list[str]]] = {PASS_FIRST: {}, "review": {}}
    for image, ref in sample:
        doc = docs[image.stem]
        lines = reference_lines(ref)
        for name, every in ((PASS_FIRST, FIRST_READ_DROP), ("review", REVIEW_DROP)):
            f = work / f"{image.stem}-{name}.xml"
            f.write_text(canned_page_xml(canned(lines, every)), encoding="utf-8")
            answer = cli.run("import-page", doc, str(f), "--format", "pagexml", "--name", name)
            pass_id = (answer or {}).get("pass_id") or (answer or {}).get("id") if isinstance(answer, dict) else None
            passes[name][image.stem] = export_lines(cli, doc, work, pass_id)
    return passes


def read_recipe(cli: Cli, docs: dict[str, str], sample: list[tuple[Path, Path]], work: Path, *, cloud: bool,
                cap_usd: float, language: str = "", script: str = "") -> dict[str, dict[str, list[str]]]:
    """local / cloud: assemble the project's recipe for transcription, press Start, wait, export the working pass."""
    answers: dict[str, Any] = {"purposes": ["transcribe"], "materials": ["handwriting"], "cloud_allowed": cloud,
                               "pages": len(sample)}
    if language:
        answers["languages"] = [language]
    if script:
        answers["scripts"] = [script]
    if cloud:
        answers["cloud_spend_cap_usd"] = cap_usd
    cli.run("recipes", "save-project-setup", "--answers", json.dumps(answers))
    start = ["recipes", "start-project", "--documents", ",".join(docs[image.stem] for image, _ in sample)]
    if cloud:
        start += ["--allow-cloud-once", "--run-cap-usd", str(cap_usd)]
    started = cli.run(*start)
    job = ((started or {}).get("started") or {}).get("job_id")
    deadline = time.monotonic() + 7200
    while job:
        run = cli.run("recipes", "run-status", job)
        if (run.get("state") or "") not in ("", "queued", "running", "waiting", "paused", "pending"):
            break
        if time.monotonic() > deadline:
            raise TimeoutError(f"recipe run {job} did not finish")
        time.sleep(5)
    return {PASS_FIRST: {image.stem: export_lines(cli, docs[image.stem], work) for image, _ in sample}}


# --- one set, the whole run --------------------------------------------------------------------------------------------

def run_set(slug: str, folder: Path, args: argparse.Namespace, work: Path, engine_factory: Callable[[Path], Any] | None = None,
            reader: Callable[..., dict] | None = None) -> dict[str, Any]:
    row: dict[str, Any] = {"set": slug, "mode": args.mode, "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    pairs = pairs_in(folder)
    if not pairs:
        return {**row, "skipped": "no page with both an image and a reference that holds text"}
    sample = stratified(pairs, args.pages_per_set)
    refs = {image.stem: reference_lines(ref) for image, ref in sample}
    row.update(script=script_of([ln for lines in refs.values() for ln in lines]), pages=len(sample))
    staged = work / "images"
    staged.mkdir(parents=True)
    for image, _ in sample:
        shutil.copy2(image, staged / image.name)
    stand_in = getattr(args, "stand_in", False)
    factory = engine_factory or (StandInEngine if stand_in else ScratchEngine)
    with factory(work) as engine:
        cli = (StandInCli if stand_in else Cli)(engine.env, str(work / "bench.fichero"))
        cli.run("library", "create", cli.library, library=False)
        cli.run("import", str(staged))
        docs = page_documents(cli)
        missing = [image.stem for image, _ in sample if image.stem not in docs]
        if missing:
            raise RuntimeError(f"{slug}: the engine did not import {missing}")
        read = reader or (read_fake if args.mode == "fake-cloud" else
                          lambda c, d, s, w: read_recipe(c, d, s, w, cloud=args.mode == "cloud", cap_usd=args.cloud_cap_usd))
        passes = read(cli, docs, sample, work)
    row["passes"] = {name: score_pass([(refs[stem], reads[stem]) for stem in refs if stem in reads])
                     for name, reads in passes.items()}
    return row


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sets", required=True, help="folder of ground-truth sets (one sub-folder per set; read only)")
    ap.add_argument("--history", required=True, help="JSONL file: one row appended per set per run")
    ap.add_argument("--mode", choices=("fake-cloud", "local", "cloud"), default="fake-cloud")
    ap.add_argument("--only", default="", help="comma list of set folder names")
    ap.add_argument("--pages-per-set", type=int, default=3)
    ap.add_argument("--threshold", type=float, default=0.02, help="flag a set whose CER rose by more than this (absolute)")
    ap.add_argument("--cloud-cap-usd", type=float, default=0.5)
    ap.add_argument("--stand-in", action="store_true", help="fake-cloud against a stand-in CLI, no engine (the guard's plumbing check)")
    ap.add_argument("--work", default="", help="scratch folder (default: a new temp folder, removed afterwards)")
    args = ap.parse_args(argv)
    sets = Path(args.sets)
    history = Path(args.history)
    only = {s for s in args.only.split(",") if s}
    names = sorted(p.name for p in sets.iterdir() if p.is_dir() and (not only or p.name in only))
    base = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="langbench_"))
    flagged: list[str] = []
    for slug in names:
        work = base / slug
        try:
            row = run_set(slug, sets / slug, args, work)
        except Exception as exc:  # noqa: BLE001 -- one set's failure is its row, the run goes on
            row = {"set": slug, "mode": args.mode, "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "skipped": f"failed: {exc}"[:400]}
        diff = compare(last_row(history, slug, args.mode), row, args.threshold) if not row.get("skipped") else {"changes": {}, "worse": []}
        history.parent.mkdir(parents=True, exist_ok=True)
        with history.open("a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print("\n".join(say(row, diff)), flush=True)
        if diff["worse"]:
            flagged.append(slug)
        shutil.rmtree(work, ignore_errors=True)
    if not args.work:
        shutil.rmtree(base, ignore_errors=True)
    if flagged:
        print(f"\nWORSE by more than {100 * args.threshold:.1f} points: {', '.join(flagged)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
