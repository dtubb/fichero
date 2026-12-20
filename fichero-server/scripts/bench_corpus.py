#!/usr/bin/env python3
"""The public-only 100-page benchmark corpus (#8263, step 1 of the engine benchmark plan): the same bytes every time from
a seed, with the truth beside each page. Nothing here reads a private archive: the text is made from the word lists below,
the fonts are the SIL OFL fonts the engine ships, and every name is invented.

    python fichero-server/scripts/bench_corpus.py OUT_DIR [--dpi 300] [--pages 100]

Writes OUT_DIR/pages/NNN.png and NNN.xml (PAGE XML), NNN.json (truth: text, entity spans, retrieval queries) and
OUT_DIR/manifest.json (the SHA-256 of every file and of the whole corpus). 100 pages are 40 print (20 one column, 20 two),
30 handwriting-like, 15 ledger tables and 15 Syriac (right to left).

ponytail: no handwriting font and no Arabic font ship with the engine, so "handwriting" is the Latin font with a wavering
baseline, a tilt per word and paper grain, and the right-to-left pages are Syriac only. Real HTR-United specimens and an
Arabic font can join `COMPOSITION` once their provenance is recorded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont

SEED = 8263
A4_MM = (210, 297)
FONTS = Path(__file__).resolve().parents[1] / "src" / "fichero_server" / "resources" / "fonts"
LATIN_FONT = FONTS / "Junicode-Regular.otf"
SYRIAC_FONT = FONTS / "NotoSansSyriac-Regular.otf"
#: (kind, pages) of the 100: print one column, print two columns, handwriting-like, table, Syriac.
COMPOSITION = (("print1", 20), ("print2", 20), ("hand", 30), ("table", 15), ("syriac", 15))
PROVENANCE = {
    "text": "generated from the word lists in bench_corpus.py (no source text)",
    "names": "invented from the first-name, surname and place lists in bench_corpus.py",
    "fonts": "Junicode and Noto Sans Syriac, SIL Open Font License, shipped in fichero_server/resources/fonts",
    "private_material": "none",
}

FIRST = ("Ada", "Bertram", "Clara", "Dorian", "Edith", "Felix", "Greta", "Hugo", "Iris", "Jonas", "Klara", "Leopold")
LAST = ("Aldwin", "Brightwell", "Corrow", "Dunmere", "Eastley", "Farrow", "Gantry", "Holloway", "Ivory", "Kestrel")
PLACES = ("Ashford", "Bramley", "Carrow", "Dunmouth", "Elmstead", "Fenwick", "Garrow", "Hollin", "Ketton", "Larkfield")
MONTHS = ("January", "March", "May", "July", "September", "November")
WORDS = ("the", "river", "market", "letter", "garden", "winter", "bridge", "harvest", "council", "ledger", "parish",
         "lantern", "carriage", "morning", "village", "orchard", "school", "church", "meadow", "season", "journey")
VERBS = ("wrote to", "met", "walked with", "sent word to", "dined with", "travelled beside")
SYRIAC_WORDS = ("ܫܠܡܐ", "ܡܠܟܐ", "ܒܝܬܐ", "ܟܬܒܐ", "ܐܠܗܐ", "ܡܕܝܢܬܐ", "ܝܘܡܐ", "ܠܒܐ", "ܩܠܐ", "ܫܡܝܐ")


@dataclass
class Line:
    text: str
    box: tuple[int, int, int, int]  # left, top, right, bottom in pixels


@dataclass
class Page:
    number: int
    kind: str
    image: Image.Image
    lines: list[Line] = field(default_factory=list)
    entities: list[dict] = field(default_factory=list)  # {"text", "label", "start", "end"} into the page text
    queries: list[dict] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


def _person(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def _sentence(rng: random.Random) -> tuple[str, list[tuple[str, str]]]:
    """One sentence and the entities in it, as (text, label) in reading order."""
    a, b, place = _person(rng), _person(rng), rng.choice(PLACES)
    date = f"{rng.randint(1, 28)} {rng.choice(MONTHS)} {rng.randint(1790, 1899)}"
    filler = " ".join(rng.choice(WORDS) for _ in range(rng.randint(3, 6)))
    return (f"{a} {rng.choice(VERBS)} {b} at {place} on {date}, near {filler}.",
            [(a, "PERSON"), (b, "PERSON"), (place, "PLACE"), (date, "DATE")])


def _wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if current and font.getlength(trial) > width:
            lines.append(current)
            current = word
        else:
            current = trial
    return [*lines, current] if current else lines


def _paper(rng: random.Random, size: tuple[int, int]) -> Image.Image:
    """White paper with mild grain; the grain is the seeded generator's bytes, never the C library's noise."""
    grain = Image.frombytes("L", size, rng.randbytes(size[0] * size[1])).point(lambda v: 235 + v // 16)
    return grain


def _px(dpi: int) -> tuple[int, int]:
    return round(A4_MM[0] / 25.4 * dpi), round(A4_MM[1] / 25.4 * dpi)


def _make_page(rng: random.Random, kind: str, number: int, dpi: int) -> Page:
    size = _px(dpi)
    page = Page(number, kind, _paper(rng, size))
    draw = ImageDraw.Draw(page.image)
    margin = size[0] // 8
    if kind == "syriac":
        font = ImageFont.truetype(str(SYRIAC_FONT), dpi // 6)
        step = int(dpi * 0.32)
        for row in range((size[1] - 2 * margin) // step):
            text = " ".join(rng.choice(SYRIAC_WORDS) for _ in range(rng.randint(4, 7)))
            shown = text[::-1]  # no text shaping library: the line is laid out right to left by hand
            width = font.getlength(shown)
            top = margin + row * step
            left = size[0] - margin - int(width)
            draw.text((left, top), shown, font=font, fill=20)
            page.lines.append(Line(text, (left, top, left + int(width), top + step)))
        words = [w for line in page.lines for w in line.text.split()]
        page.queries = [{"query": rng.choice(words), "expects": number}]
        return _finish(page, rng)
    if kind == "table":
        font = ImageFont.truetype(str(LATIN_FONT), dpi // 8)
        row_h, cols = int(dpi * 0.3), 4
        col_w = (size[0] - 2 * margin) // cols
        rows = (size[1] - 2 * margin) // row_h
        for r in range(rows):
            cells = [_person(rng), rng.choice(PLACES), f"{rng.randint(1, 28)} {rng.choice(MONTHS)} 18{rng.randint(10, 99)}",
                     f"{rng.randint(1, 999)}.{rng.randint(0, 99):02d}"]
            top = margin + r * row_h
            draw.line([(margin, top), (size[0] - margin, top)], fill=60, width=max(1, dpi // 150))
            page.lines.append(Line(" | ".join(cells), (margin, top, size[0] - margin, top + row_h)))
            for c, cell in enumerate(cells):
                draw.text((margin + c * col_w + 8, top + row_h // 6), cell, font=font, fill=20)
            page.entities += [{"text": cells[0], "label": "PERSON", "row": r}, {"text": cells[1], "label": "PLACE", "row": r}]
        page.queries = [{"query": page.entities[0]["text"], "expects": number}]
        return _finish(page, rng)
    columns = 2 if kind == "print2" else 1
    font = ImageFont.truetype(str(LATIN_FONT), dpi // 6 if kind != "hand" else int(dpi / 5.5))
    gutter = size[0] // 20
    col_w = (size[0] - 2 * margin - gutter * (columns - 1)) // columns
    lead = int(font.size * 1.5)
    per_col = (size[1] - 2 * margin) // lead
    wanted = per_col * columns
    pool: list[str] = []
    sentence_ents: list[tuple[str, str]] = []
    while len(pool) < wanted:
        sentence, ents = _sentence(rng)
        sentence_ents += ents
        pool += _wrap(sentence, font, col_w)
    texts = pool[:wanted]
    for i, text in enumerate(texts):
        col, row = divmod(i, per_col)
        left, top = margin + col * (col_w + gutter), margin + row * lead
        if kind == "hand":  # a wavering baseline and a slight tilt per word stand in for a hand
            x = left
            for word in text.split(" "):
                dy = int(rng.uniform(-0.12, 0.12) * font.size)
                draw.text((x, top + dy), word, font=font, fill=rng.randint(10, 70))
                x += int(font.getlength(word + " "))
            right = x
        else:
            draw.text((left, top), text, font=font, fill=20)
            right = left + int(font.getlength(text))
        page.lines.append(Line(text, (left, top, right, top + lead)))
    page.entities = _find_spans(page.text, sentence_ents)
    named = [e for e in page.entities if e["label"] == "PERSON"]
    page.queries = [{"query": named[0]["text"], "expects": number}] if named else []
    return _finish(page, rng, tilt=0.4 if kind != "hand" else 0.8)


def _finish(page: Page, rng: random.Random, tilt: float = 0.3) -> Page:
    page.image = page.image.rotate(rng.uniform(-tilt, tilt), resample=Image.Resampling.BICUBIC, fillcolor=240)
    return page


def _find_spans(text: str, entities: list[tuple[str, str]]) -> list[dict]:
    """Each entity's offsets in the page text, in reading order; one the wrap split across two lines is left out of the truth."""
    spans, cursor = [], 0
    for name, label in entities:
        at = text.find(name, cursor)
        if at < 0:
            continue
        spans.append({"text": name, "label": label, "start": at, "end": at + len(name)})
        cursor = at + len(name)
    return spans


def page_xml(page: Page) -> str:
    height, width = page.image.height, page.image.width
    rows = []
    for i, line in enumerate(page.lines):
        x0, t, r, b = line.box
        pts = f"{x0},{t} {r},{t} {r},{b} {x0},{b}"
        rows.append(f'<TextLine id="l{i}"><Coords points="{pts}"/><TextEquiv><Unicode>{escape(line.text)}</Unicode></TextEquiv></TextLine>')
    direction = ' readingDirection="right-to-left"' if page.kind == "syriac" else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"><Page imageFilename="'
            f'{page.number:03d}.png" imageWidth="{width}" imageHeight="{height}"><TextRegion id="r0"{direction}>'
            + "".join(rows) + "</TextRegion></Page></PcGts>\n")


def truth(page: Page) -> dict:
    return {"page": page.number, "kind": page.kind, "text": page.text, "entities": page.entities, "queries": page.queries,
            "provenance": PROVENANCE}


def pages(count: int = 100, dpi: int = 300) -> list[Page]:
    """The corpus's pages: the 40/30/15/15 composition when `count` is 100, else the same kinds in turn."""
    kinds = [kind for kind, n in COMPOSITION for _ in range(n)]
    if count != len(kinds):
        kinds = [COMPOSITION[i % len(COMPOSITION)][0] for i in range(count)]
    return [_make_page(random.Random(f"{SEED}:{i}"), kind, i + 1, dpi) for i, kind in enumerate(kinds)]


def generate(out: Path, count: int = 100, dpi: int = 300) -> dict:
    """Write the corpus under `out` and return its manifest (also written as manifest.json)."""
    folder = out / "pages"
    folder.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    for page in pages(count, dpi):
        stem = f"{page.number:03d}"
        page.image.save(folder / f"{stem}.png", format="PNG", optimize=False, compress_level=6)
        (folder / f"{stem}.xml").write_text(page_xml(page), encoding="utf-8")
        (folder / f"{stem}.json").write_text(json.dumps(truth(page), ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8")
        for suffix in ("png", "xml", "json"):
            files[f"pages/{stem}.{suffix}"] = hashlib.sha256((folder / f"{stem}.{suffix}").read_bytes()).hexdigest()
    corpus = hashlib.sha256("".join(f"{name}:{files[name]}\n" for name in sorted(files)).encode()).hexdigest()
    manifest = {"seed": SEED, "pages": count, "dpi": dpi, "provenance": PROVENANCE, "corpus_sha256": corpus, "files": files}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--pages", type=int, default=100)
    ap.add_argument("--dpi", type=int, default=300)
    args = ap.parse_args(argv)
    manifest = generate(args.out, args.pages, args.dpi)
    print(f"corpus_sha256 {manifest['corpus_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
