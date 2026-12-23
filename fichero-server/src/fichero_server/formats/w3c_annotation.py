"""W3C Web Annotations, in (#4946; `source.format.w3c-in`).

An `AnnotationPage` (or one `Annotation`) as JSON-LD. Each annotation that states a shape on its
target becomes a segment:

* **The shape is the target's.** A Media Fragments box (`#xywh=` on the target, or a
  `FragmentSelector`), in pixels or `pct:`, or an `SvgSelector` whose outline is a polygon, a
  rect (read by the georeference format's `_svg_polygon`) or, here only, a straight path. An annotation on
  the whole canvas, or with a selector not read here (a curve, a time range), is kept verbatim
  in `page.foreign["w3c:unplaced"]` and gets no segment: no shape is invented for it.
* **Pixels need a size.** The target's own `width` and `height` when it states them, otherwise
  the size the caller gives (the library gives the page's recorded size); with neither, a pixel
  shape is refused. A `pct:` box needs none. A size that is not positive is no size.
* **A malformed file is a `ValueError`**, which the import answers as 422: a baseline that is not
  pairs of numbers, a rect with no width, numbers that do not parse.
* **Only a transcription is a reading.** A `supplementing` annotation's `TextualBody` is the
  segment's reading, with its language and, when `creator` is a Person or Software with a name,
  its maker: the shape `GET /api/iiif/iiif/lines/{id}` writes. Any other body (a comment, a tag)
  is kept verbatim in `foreign["w3c:body"]`.
* `textGranularity` (the IIIF extension) gives the level; without it the segment is a region.

Read only: the engine's writers of annotations are the IIIF routes (`api/routes/ingest/iiif.py`).
A georeferencing annotation is the `iiif-georef` format's and is not sniffed here.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any

from fichero_server.formats import register
from fichero_server.formats.harness import FormatSpec, PageSegment, SourcePage
from fichero_server.formats.iiif_georef import _annotations, _image, _source_and_selector, _svg_polygon

UNPLACED_KEY = "w3c:unplaced"
BODY_KEY = "w3c:body"
_KIND = {"line": "line", "word": "word", "glyph": "character"}
_XYWH = re.compile(r"xywh=(?:(pixel|pct|percent):)?([\d.]+),([\d.]+),([\d.]+),([\d.]+)")


def _document(data: bytes) -> dict | None:
    try:
        doc = json.loads(data)
    except (ValueError, UnicodeDecodeError):
        return None
    if (isinstance(doc, dict) and doc.get("type") in ("AnnotationPage", "Annotation")
            and isinstance(doc.get("items") or [], list)):
        return doc
    return None


def _positive(size: tuple[int, int] | None) -> tuple[int, int] | None:
    return size if size and size[0] > 0 and size[1] > 0 else None


def _outline(selector: dict) -> list[list[float]] | None:
    """An SvgSelector's outline in the SVG's own units: a polygon or rect, or a path of straight
    absolute segments (`M`, `L`, `Z`). None for anything else (a curve, a circle)."""
    svg = str(selector.get("value", "")).replace("'", '"')
    try:
        corners = _svg_polygon({"value": svg}, 1, 1)
    except KeyError as exc:
        raise ValueError(f"an SVG rect states no {exc.args[0]}") from exc
    path = re.search(r'<path[^>]*\bd="([^"]+)"', svg)
    if corners is not None or path is None:
        return corners
    corners = []
    for command, numbers in re.findall(r"([A-Za-z])([^A-Za-z]*)", path.group(1)):
        if command in "Zz":
            continue
        values = [float(n) for n in re.split(r"[\s,]+", numbers.strip()) if n]
        if command not in "ML" or len(values) % 2:
            return None
        corners += [[values[i], values[i + 1]] for i in range(0, len(values), 2)]
    if len(corners) > 1 and corners[-1] == corners[0]:
        corners.pop()  # a path drawn back to its start states that corner once
    return corners or None


def _baseline(value: list, width: int, height: int) -> list[list[float]]:
    def number(v: Any) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

    if not all(isinstance(p, list) and len(p) == 2 and number(p[0]) and number(p[1]) for p in value):
        raise ValueError("a baseline must be a list of [x, y] pairs of numbers")
    return [[px / width, py / height] for px, py in value]


def _sniff(data: bytes) -> bool:
    if not data[:4096].lstrip().startswith(b"{"):
        return False
    doc = _document(data)
    return doc is not None and not any(
        isinstance(a, dict) and a.get("motivation") == "georeferencing" for a in _annotations(doc)
    )


def read_annotations(data: bytes, image_size: tuple[int, int] | None = None) -> SourcePage:
    doc = _document(data)
    if doc is None:
        raise ValueError("not a W3C AnnotationPage or Annotation in JSON")
    page = SourcePage()
    page.foreign["w3c:top"] = {key: doc[key] for key in ("id", "@context") if key in doc}
    unplaced: list[Any] = []
    for index, annotation in enumerate(_annotations(doc)):
        segment = _segment(page, annotation, index, image_size) if isinstance(annotation, dict) else None
        if segment is None:
            unplaced.append(annotation)
        else:
            page.segments.append(segment)
    if unplaced:
        page.foreign[UNPLACED_KEY] = unplaced
    if page.image_size is None:
        page.image_size = image_size
    return page


def read(data: bytes) -> SourcePage:
    return read_annotations(data, None)


def _segment(page: SourcePage, annotation: dict, index: int,
             fallback: tuple[int, int] | None) -> PageSegment | None:
    source, selector = _source_and_selector(annotation.get("target"))
    name, stated = _image(source, selector)
    stated, fallback = _positive(stated), _positive(fallback)

    def size() -> tuple[int, int]:
        if stated is None and fallback is None:
            raise ValueError(
                f"annotation {annotation.get('id', index)!r} gives its shape in pixels and its target "
                "states no size, so it cannot be placed on the page"
            )
        return stated or fallback

    granularity = annotation.get("textGranularity")
    if not isinstance(granularity, str):
        granularity = None
    segment = PageSegment(kind=_KIND.get(granularity, "region"), ref=f"a{index}", kind_raw=granularity)
    if selector is not None and selector.get("type") == "SvgSelector":
        corners = _outline(selector)
        if corners is None:
            return None
        width, height = size()
        segment.polygon = [[x / width, y / height] for x, y in corners]
    else:
        fragment = _XYWH.search(str(selector.get("value", "")) if selector is not None else str(name or ""))
        if fragment is None:
            return None
        x, y, w, h = (float(v) for v in fragment.groups()[1:])
        across, down = (100.0, 100.0) if fragment.group(1) in ("pct", "percent") else size()
        segment.rect = [x / across, y / down, w / across, h / down]
    if isinstance(annotation.get("baseline"), list):
        segment.baseline = _baseline(annotation["baseline"], *size())

    if stated is not None and page.image_size is None:
        page.image_size = stated
    if name and page.image_name is None:
        page.image_name = str(name).split("#", 1)[0]

    for key in ("id", "motivation"):
        if key in annotation:
            segment.foreign[f"w3c:{key}"] = annotation[key]
    body, creator = annotation.get("body"), annotation.get("creator")
    motivation = annotation.get("motivation")
    transcribes = "supplementing" in (motivation if isinstance(motivation, list) else [motivation])
    if transcribes and isinstance(body, dict) and body.get("type") == "TextualBody" and isinstance(body.get("value"), str):
        segment.readings.append(("transcription", body["value"]))
        if isinstance(body.get("language"), str):
            segment.language = body["language"]
        if (isinstance(creator, dict) and creator.get("type") in ("Person", "Software")
                and isinstance(creator.get("name"), str)):
            segment.reading_maker = {"type": creator["type"], "name": creator["name"]}
            creator = None
    elif body is not None:
        segment.foreign[BODY_KEY] = body
    if creator is not None:
        segment.foreign["w3c:creator"] = creator
    return segment


register(
    FormatSpec(
        name="w3c-annotation",
        extensions=(".json", ".jsonld"),
        read=read,
        write=None,
        schema=None,
        round_trips=False,
        sniff=_sniff,
    )
)
