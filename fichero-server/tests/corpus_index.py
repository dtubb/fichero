#!/usr/bin/env python3
"""Index the test corpus (#8327): read every set's set.yaml, check it, write INDEX.md, GAPS.md and by/ symlinks.

Spec: docs/contributor_manual/specs/testing/test-corpus.md. Engine-free: yaml and jsonschema only.

Run: python3 fichero-server/tests/corpus_index.py <corpus folder>
Exit 1 when any set folder has no set.yaml or a set.yaml that fails the schema; nothing is written then.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

import jsonschema
import yaml

SCHEMA = Path(__file__).resolve().parents[2] / "docs/contributor_manual/specs/testing/set.schema.json"
GENERATED = ("by", "INDEX.md", "GAPS.md")

# ISO 15924 codes a set may name. A code outside this list fails: add it here when a set needs it.
SCRIPTS = frozenset("""Adlm Arab Armn Avst Bali Beng Bopo Brah Cakm Cans Cher Copt Cprt Cyrl Deva Dsrt Egyd Egyh Egyp Ethi
Geor Glag Goth Grek Gujr Guru Hang Hani Hans Hant Hebr Hira Hluw Ital Java Jpan Kana Khmr Knda Kore Laoo Latf Latg Latn
Linb Lisu Maya Mlym Mong Mymr Nkoo Ogam Orkh Orya Phag Phnx Runr Samr Sinh Sund Syrc Syre Syrj Syrn Taml Telu Tfng Tglg
Thaa Thai Tibt Xsux Yiii Zinh Zxxx Zyyy""".split())

TARGET_SCRIPTS = ("Arab", "Hebr", "Syrc", "Grek", "Cyrl", "Geor", "Ethi", "Copt", "Glag", "Mong", "Kore", "Hani",
                  "Hira", "Deva", "Taml", "Thai", "Runr", "Xsux", "Egyp", "Egyh", "Linb", "Maya")
TARGET_DIRECTIONS = ("rtl", "ttb", "btt", "mixed")
TARGET_FEATURES = ("interlinear", "marginalia", "rotated", "columns", "tables", "boustrophedon", "damage")
TARGET_FORMATS = ("pagexml", "alto2", "alto4", "hocr", "tei", "gt-txt", "tesseract-box", "yolo", "iiif")


def _century(year: int) -> str:
    return f"{year // 100 * 100}-{year // 100 * 100 + 99}"


def load(corpus: Path) -> tuple[list[dict], list[str]]:
    """Every set folder's checked set.yaml, and the problems found (a folder without one is a problem)."""
    schema = json.loads(SCHEMA.read_text())
    sets: list[dict] = []
    problems: list[str] = []
    seen: dict[str, str] = {}
    for folder in sorted(p for p in corpus.iterdir() if p.is_dir() and p.name not in GENERATED):
        f = folder / "set.yaml"
        if not f.is_file():
            problems.append(f"{folder.name}: no set.yaml")
            continue
        try:
            data = yaml.safe_load(f.read_text())
        except yaml.YAMLError as e:
            problems.append(f"{folder.name}: set.yaml is not YAML ({e})")
            continue
        errs = [f"{folder.name}: {'/'.join(map(str, e.absolute_path)) or 'set.yaml'}: {e.message}"
                for e in sorted(jsonschema.Draft202012Validator(schema).iter_errors(data), key=str)] \
            if isinstance(data, dict) else [f"{folder.name}: set.yaml is not a mapping"]
        if not errs:
            errs += [f"{folder.name}: scripts: unknown ISO 15924 code {s!r}"
                     for s in data["suits"]["scripts"] if s not in SCRIPTS]
            if data["id"] in seen:
                errs.append(f"{folder.name}: id {data['id']!r} is also used by {seen[data['id']]}")
            if "train" in data["use"] and not data["ground_truth"]["checked"]:
                errs.append(f"{folder.name}: use has train, but the ground truth is not checked")
            if data["licence"] == "owner-private" and "publish" in data["use"]:
                errs.append(f"{folder.name}: an owner-private set is never published")
            if data["licence"] == "research-only" and data["use"] != ["test"]:
                errs.append(f"{folder.name}: a research-only set is test only")
        if errs:
            problems += errs
            continue
        seen[data["id"]] = folder.name
        data["_folder"] = folder.name
        sets.append(data)
    return sets, problems


def views(s: dict) -> dict[str, list[str]]:
    """The by/ values one set appears under."""
    period = s["suits"].get("period")
    periods = sorted({_century(y) for y in range(period[0], period[1] + 1, 1)}) if period else []
    return {
        "script": s["suits"]["scripts"], "language": s["suits"]["languages"], "material": s["suits"]["material"],
        "direction": s["layout"]["direction"], "format": s["ground_truth"]["formats"], "period": periods,
    }


def gaps(sets: list[dict]) -> list[str]:
    """Targets no set with checked ground truth meets."""
    ok = [s for s in sets if s["ground_truth"]["checked"]]
    have = {
        "script": {x for s in ok for x in s["suits"]["scripts"]},
        "direction": {x for s in ok for x in s["layout"]["direction"]},
        "feature": {x for s in ok for x in s["layout"].get("features", [])},
        "format": {x for s in ok for x in s["ground_truth"]["formats"]},
    }
    out: list[str] = []
    if not any("print" in s["suits"]["material"] and (s["suits"].get("period") or [9999])[0] < 1800 for s in ok):
        out.append("material: early print (a print set with a period before 1800)")
    for m in ("handwriting", "print", "typescript"):
        if not any(m in s["suits"]["material"] for s in ok):
            out.append(f"material: {m}")
    for kind, wanted in (("script", TARGET_SCRIPTS), ("direction", TARGET_DIRECTIONS),
                         ("feature", TARGET_FEATURES), ("format", TARGET_FORMATS)):
        out += [f"{kind}: {w}" for w in wanted if w not in have[kind]]
    for fmt in TARGET_FORMATS:
        tools = {s["ground_truth"].get("tool") for s in ok if fmt in s["ground_truth"]["formats"]}
        if fmt in have["format"] and len(tools - {None}) < 2:
            out.append(f"format: {fmt} from a second tool")
    if not any(s.get("pages", 0) >= 1000 for s in ok):
        out.append("kind: one long document (1,000+ pages)")
    return out


def _counts(sets: list[dict]) -> list[str]:
    lines: list[str] = []
    for name in ("script", "language", "material", "direction", "format", "period"):
        c = Counter(v for s in sets for v in views(s)[name])
        lines += [f"\n## By {name}\n", *(f"- {k}: {n}" for k, n in sorted(c.items()))]
    c = Counter(s["ground_truth"]["level"] for s in sets)
    return lines + ["\n## By ground-truth level\n", *(f"- {k}: {n}" for k, n in sorted(c.items()))]


def write(corpus: Path, sets: list[dict]) -> None:
    rows = ["| Set | Languages | Scripts | Material | Direction | Ground truth | Checked | Licence | Use |",
            "|---|---|---|---|---|---|---|---|---|"]
    for s in sets:
        g = s["ground_truth"]
        rows.append(f"| {s['_folder']} | {', '.join(s['suits']['languages'])} | {', '.join(s['suits']['scripts'])} "
                    f"| {', '.join(s['suits']['material'])} | {', '.join(s['layout']['direction'])} "
                    f"| {g['level']} ({', '.join(g['formats'])}) | {'yes' if g['checked'] else 'no'} "
                    f"| {s['licence']} | {', '.join(s['use'])} |")
    (corpus / "INDEX.md").write_text("\n".join(["# Test corpus index (generated)\n", *rows, *_counts(sets)]) + "\n")
    g = gaps(sets)
    (corpus / "GAPS.md").write_text("\n".join(["# Test corpus gaps (generated)\n",
                                               *(f"- {x}" for x in g or ["none"])]) + "\n")
    by = corpus / "by"
    if by.exists():
        shutil.rmtree(by)
    for s in sets:
        for name, values in views(s).items():
            for v in values:
                d = by / name / re.sub(r"[/\s]", "_", v)
                d.mkdir(parents=True, exist_ok=True)
                (d / s["_folder"]).symlink_to(Path("..") / ".." / ".." / s["_folder"])


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not Path(argv[1]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    corpus = Path(argv[1])
    sets, problems = load(corpus)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    write(corpus, sets)
    print(f"{len(sets)} sets indexed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
