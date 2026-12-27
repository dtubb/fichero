#!/usr/bin/env python3
"""Stress corpus fetch (#8300, spec stress-corpus.md, "The fetch"): public ground-truth sets into a scratch library.

  python -m fichero_server.evaluation.stress_corpus fetch --cells script.latn,mix --cache DIR --scratch DIR
         [--catalogue FILE.yaml] [--rebuild]

Reads the catalogue's `stress` blocks, takes the rows asked for (a cell id, an axis name such as `script`, or `all`), refuses a row
that fails the catalogue rules (`judge_entry`; scripts/check_stress_catalogue.py keeps a copy, pinned equal by a test), downloads only the files the
row lists (address: the row's url, then its pin, then the file's path) into a cache keyed by SHA-256 (a hash that does not match, or a
download past `max_mb`, is that row's finding), and imports each page, through the CLI like a person does, into a scratch library
under --scratch: the image through `import`, its truth through `import-page --ground-truth`, so the engine's own importers convert
it. The convention record and the provenance (set, pin, licence, hash) of each page are written beside it as `<page>.truth.json`.
A row's refusal does not stop the others. Nothing is written outside --cache and --scratch, and nothing is committed. Languages and
scripts are data in the catalogue: no name of one appears in this module."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path
from typing import Any, Callable

from fichero_server.core.egress import check_egress

AXES = ("script", "mix", "hand", "doc", "model")
ALLOWED_LICENCES = ("CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "public-domain", "Etalab-2.0", "OGL-UK-3.0")
CONVENTION_FIELDS = ("level", "abbreviations", "unicode_form", "private_use", "line_breaks", "deletions_additions",
                     "illegible", "case_punctuation", "order", "truth_level", "source")
STRESS_FIELDS = ("cells", "pin", "pages", "files", "licence_id", "convention", "language", "script", "direction",
                 "hand", "doc_type", "max_mb")
MIN_PAGES = 3
PRIVATE_WORDS = re.compile(r"private archive|person'?s library|my library", re.I)
CELL_ID = re.compile(r"^(%s)\.[a-z0-9]+(-[a-z0-9]+)*$" % "|".join(AXES))
SHA256 = re.compile(r"^[0-9a-f]{64}$")
DEFAULT_CATALOGUE = (Path(__file__).resolve().parents[4] / "docs" / "contributor_manual" / "testing"
                     / "ground-truth-catalogue.yaml")


# --- the rules of a row (shared with scripts/check_stress_catalogue.py) -----------------------------------------------------

def _digest(node: Any) -> Any:
    return node.get("sha256") if isinstance(node, dict) else node


def judge_entry(entry: dict) -> list[str]:
    """The problems of one catalogue entry's stress block (empty when it has none or is sound)."""
    stress = entry.get("stress")
    if stress is None:
        return []
    eid = entry.get("id", "?")
    out = []
    if entry.get("status") != "VERIFIED":
        out.append(f"{eid}: fills cells but its status is {entry.get('status')!r}, not VERIFIED")
    if PRIVATE_WORDS.search(" ".join(str(entry.get(k, "")) for k in ("name", "url", "notes"))):
        out.append(f"{eid}: names a private archive or a person's library")
    for field in STRESS_FIELDS:
        if stress.get(field) in (None, "", [], {}):
            out.append(f"{eid}: stress.{field} is missing")
    for cell in stress.get("cells") or []:
        if not CELL_ID.match(str(cell)):
            out.append(f"{eid}: {cell!r} is not a cell id <axis>.<value>")
    if stress.get("licence_id") and stress["licence_id"] not in ALLOWED_LICENCES:
        out.append(f"{eid}: licence {stress['licence_id']!r} is not on the allowed list")
    pages = stress.get("pages") or []
    if 0 < len(pages) < MIN_PAGES:
        out.append(f"{eid}: {len(pages)} pages, at least {MIN_PAGES} needed")
    files = stress.get("files") or {}
    for page in pages:
        node = files.get(page)
        if not (isinstance(_digest(node), str) and SHA256.match(_digest(node))):
            out.append(f"{eid}: page {page!r} has no SHA-256")
        truth = node.get("truth") if isinstance(node, dict) else None
        if truth is not None and not (isinstance(_digest(truth), str) and SHA256.match(_digest(truth))):
            out.append(f"{eid}: page {page!r} has a truth file with no SHA-256")
    convention = stress.get("convention") or {}
    for field in CONVENTION_FIELDS:
        if convention.get(field) in (None, ""):
            out.append(f"{eid}: convention.{field} is missing")
    return out


# --- selecting rows ------------------------------------------------------------------------------------------------------

def load_catalogue(path: Path = DEFAULT_CATALOGUE) -> list[dict]:
    import yaml

    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))["entries"]


def select(entries: list[dict], cells: list[str]) -> list[dict]:
    """The rows with a stress block that fill any asked cell: `all`, an axis (`script`) or a cell id (`script.latn`)."""
    def wanted(cell: str) -> bool:
        return any(t == "all" or t == cell or cell.startswith(t + ".") for t in cells)
    return [e for e in entries if e.get("stress") and any(wanted(str(c)) for c in e["stress"].get("cells") or [])]


# --- downloading -----------------------------------------------------------------------------------------------------------

class Finding(Exception):
    """A fact about a row that stops its fetch (a changed upstream, a size over the cap); reported, never papered over."""


def download(url: str, want: str, cache: Path, budget: dict[str, int]) -> Path:
    """The file at `url`, kept in the cache under its SHA-256; `budget['left']` is the row's remaining bytes."""
    hit = cache / want
    if hit.is_file():
        return hit
    if not url.startswith(("http://", "https://")):
        raise Finding(f"{url} is not an http(s) address")
    check_egress("cloud", what="the request for a public ground-truth file", to=url)
    cache.mkdir(parents=True, exist_ok=True)
    tmp = cache / f".{want}.part"
    h = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=60) as r, tmp.open("wb") as out:  # noqa: S310 -- scheme checked above
        for chunk in iter(lambda: r.read(1 << 16), b""):
            budget["left"] -= len(chunk)
            if budget["left"] < 0:
                tmp.unlink(missing_ok=True)
                raise Finding(f"over max_mb while fetching {url}")
            h.update(chunk)
            out.write(chunk)
    if h.hexdigest() != want:
        tmp.unlink(missing_ok=True)
        raise Finding(f"{url}: SHA-256 is {h.hexdigest()[:12]}, the catalogue says {want[:12]}: upstream changed under its pin")
    tmp.rename(hit)
    return hit


def _address(entry: dict, relative: str) -> str:
    return "/".join((entry["url"].rstrip("/"), str(entry["stress"]["pin"]), relative.lstrip("/")))


def stage_row(entry: dict, cache: Path, staged: Path, meta: Path) -> list[str]:
    """Download one row's listed files and lay them out as an image per page in `staged`, its truth in `meta` and its
    `<page>.truth.json` (convention and provenance) beside the truth. Returns the page ids in catalogue order."""
    stress = entry["stress"]
    budget = {"left": int(float(stress["max_mb"]) * 1024 * 1024)}
    staged.mkdir(parents=True, exist_ok=True)
    meta.mkdir(parents=True, exist_ok=True)
    for page in stress["pages"]:
        node = stress["files"][page]
        if not isinstance(node.get("truth"), dict):
            raise Finding(f"page {page!r} lists no truth file")
        image_rel = node.get("path", page)
        image = download(_address(entry, image_rel), node["sha256"], cache, budget)
        shutil.copy2(image, staged / f"{page}{Path(image_rel).suffix}")
        truth_rel = node["truth"]["path"]
        truth = download(_address(entry, truth_rel), node["truth"]["sha256"], cache, budget)
        shutil.copy2(truth, meta / f"{page}{Path(truth_rel).suffix}")
        (meta / f"{page}.truth.json").write_text(json.dumps({
            "page": page, "set": entry["id"], "pin": stress["pin"], "licence": stress["licence_id"],
            "sha256": node["sha256"], "truth_sha256": node["truth"]["sha256"], "url": _address(entry, image_rel),
            "language": stress["language"], "script": stress["script"], "direction": stress["direction"],
            "hand": stress["hand"], "doc_type": stress["doc_type"], "cells": stress["cells"],
            "convention": stress["convention"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    return list(stress["pages"])


# --- the fetch --------------------------------------------------------------------------------------------------------------

def fetch(entries: list[dict], cells: list[str], cache: Path, scratch: Path, *, rebuild: bool = False,
          engine_factory: Callable[[Path], Any] | None = None, cli_factory: Callable[[dict, str], Any] | None = None) -> list[dict]:
    """Fetch the rows asked for into one scratch library under `scratch`. One result per row: fetched, or refused with reasons."""
    from fichero_server.evaluation.language_bench import Cli, ScratchEngine, page_documents

    cache, scratch = Path(cache).resolve(), Path(scratch).resolve()
    if rebuild and scratch.exists():
        shutil.rmtree(scratch)
    results: list[dict] = []
    ready: list[tuple[dict, list[str], Path]] = []
    for entry in select(entries, cells):
        problems = judge_entry(entry)
        if problems:
            results.append({"set": entry["id"], "status": "refused", "reasons": problems})
            continue
        base = scratch / "sets" / entry["id"]
        try:
            ready.append((entry, stage_row(entry, cache, base / "images", base / "truth"), base))
        except Exception as exc:  # noqa: BLE001 -- one row's failure is its result, the others go on
            shutil.rmtree(base, ignore_errors=True)
            results.append({"set": entry["id"], "status": "refused", "reasons": [f"{entry['id']}: {exc}"]})
    if not ready:
        return results
    library = scratch / "stress.fichero"
    with (engine_factory or ScratchEngine)(scratch / "engine") as engine:
        cli = (cli_factory or Cli)(engine.env, str(library))
        if not library.exists():
            cli.run("library", "create", str(library), library=False)
        for entry, pages, base in ready:
            try:
                cli.run("import", str(base / "images"))
                docs = page_documents(cli)
                for page in pages:
                    if page not in docs:
                        raise RuntimeError(f"the engine did not import page {page}")
                    truth = next(p for p in sorted((base / "truth").glob(f"{page}.*")) if not p.name.endswith(".truth.json"))
                    cli.run("import-page", docs[page], str(truth), "--ground-truth", "--name", f"ground truth ({entry['id']})")
                results.append({"set": entry["id"], "status": "fetched", "pages": pages, "reasons": []})
            except Exception as exc:  # noqa: BLE001
                results.append({"set": entry["id"], "status": "refused", "reasons": [f"{entry['id']}: {exc}"]})
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fetch", help="fetch the chosen cells into a scratch library")
    f.add_argument("--cells", required=True, help="comma list: cell ids, axis names (script, mix, hand, doc, model) or all")
    f.add_argument("--cache", required=True, help="download cache, keyed by SHA-256 (kept between runs)")
    f.add_argument("--scratch", required=True, help="scratch folder holding the scratch library (the only library written)")
    f.add_argument("--catalogue", default=str(DEFAULT_CATALOGUE))
    f.add_argument("--rebuild", action="store_true", help="delete the scratch folder first and rebuild it from the cache")
    args = ap.parse_args(argv)
    cells = [c for c in args.cells.split(",") if c]
    results = fetch(load_catalogue(Path(args.catalogue)), cells, Path(args.cache), Path(args.scratch), rebuild=args.rebuild)
    if not results:
        print(f"no catalogue row fills {', '.join(cells)}: nothing fetched")
        return 1
    for r in results:
        print(f"{r['set']}: {r['status']}" + (f" ({len(r['pages'])} pages)" if r["status"] == "fetched" else ""))
        for reason in r["reasons"]:
            print(f"  REFUSED: {reason}")
    return 1 if any(r["status"] != "fetched" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
