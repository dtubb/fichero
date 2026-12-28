"""Finding lines inside the regions a person drew (`regions.scope.lines-are-found-inside-each-region`, #8403).

A page with regions a person drew, changed or accepted is searched region by region: the finder is given each
region's cut picture, never the page as a whole, and what it finds is carried back to the whole picture's pixels,
each line naming its region. A region where the finder returns nothing is listed, not skipped silently.
"""
from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

#: Rows of a person's live regions on a page: id and the box as fractions of the picture the regions were drawn on.
_PERSON_REGIONS = (
    "SELECT s.id, s.bbox_x, s.bbox_y, s.bbox_w, s.bbox_h FROM segments s JOIN segment_passes p ON p.id = s.pass_id "
    "WHERE s.document_id = ? AND s.kind = 'region' AND s.deleted_at IS NULL AND p.deleted_at IS NULL "
    "AND (p.provenance_kind = 'human' OR p.ground_truth) ORDER BY s.bbox_y, s.bbox_x, s.id"
)


def person_regions(db: Any, document_id: str | None) -> list[dict[str, Any]]:
    """The regions a person made on the page, as `{"id", "rect": [x, y, w, h]}` fractions; [] when there are none."""
    if not document_id:
        return []
    return [{"id": str(i), "rect": [float(x), float(y), float(w), float(h)]}
            for i, x, y, w, h in db.execute_fetchall(_PERSON_REGIONS, [document_id])]


def choose_regions(regions: list[dict[str, Any]], ids: list[str] | str | None) -> list[dict[str, Any]]:
    """The regions named by `ids` (`segmentation.lines-in-region`, #8433), in the page's own order. `None` or
    "all" (the choice "all regions") is every region. An id that is not one of `regions` is refused, by name."""
    if ids is None or ids == "all":
        return list(regions)
    if isinstance(ids, str):  # a lone id is a list of one; a string is never read letter by letter
        raise ValueError(f"region ids are a list or \"all\", not {ids!r}")
    wanted = set(ids)
    missing = [i for i in ids if i not in {r["id"] for r in regions}]
    if missing:
        raise ValueError(f"no region {', '.join(missing)} on this page")
    return [r for r in regions if r["id"] in wanted]


def ordered_regions(regions: list[dict[str, Any]], direction: str | None = None) -> list[dict[str, Any]]:
    """The regions in reading order (`media/layout_order`): columns run right to left on an rtl page, as the
    segmenter's own regions do."""
    from fichero_server.media.layout_order import reading_order

    rects = [(x, y, x + w, y + h) for x, y, w, h in (r["rect"] for r in regions)]
    return [regions[i] for i in reading_order(rects, direction=direction)]


def replace_lines_in_regions(existing: list[dict[str, Any]], found: list[dict[str, Any]],
                             chosen: list[str], region_order: list[str]) -> list[dict[str, Any]]:
    """The page's lines after a run over the regions `chosen`: every line of another region (or of no region) is kept
    as it was, the same objects; the lines found now are added after them, in `region_order`, each region's in the
    order the finder gave them."""
    chosen_set = set(chosen)
    kept = [line for line in existing if line.get("region") not in chosen_set]
    rank = {rid: i for i, rid in enumerate(region_order)}
    fresh = sorted(enumerate(found), key=lambda pair: (rank.get(pair[1].get("region"), len(rank)), pair[0]))
    return kept + [line for _, line in fresh]


def segment_in_regions(
    image_path: str | Path, regions: list[dict[str, Any]], segment: Callable[[str], dict[str, Any]],
) -> dict[str, Any]:
    """One segmentation payload (the finder's own raw shape, in the whole picture's pixels) made by running
    `segment(path)` on each region's cut picture. Lines are offset to the whole picture and name their region;
    `empty_regions` lists the ids of regions the finder found no line in."""
    from PIL import Image

    lines: list[dict[str, Any]] = []
    out_regions: list[dict[str, Any]] = []
    empty: list[str] = []
    from fichero_server.media.upright import upright

    with Image.open(image_path) as image:
        picture = upright(image).copy()
    width, height = picture.size
    for region in regions:
        x, y, w, h = region["rect"]
        left, top = round(x * width), round(y * height)
        right, bottom = min(width, round((x + w) * width)), min(height, round((y + h) * height))
        if right <= left or bottom <= top:
            empty.append(region["id"])
            continue
        out_regions.append({"id": region["id"], "type": "person",
                            "polygon": [[left, top], [right, top], [right, bottom], [left, bottom]]})
        with tempfile.TemporaryDirectory() as folder:
            cut = Path(folder) / "region.png"
            picture.crop((left, top, right, bottom)).convert("RGB").save(cut)
            found = segment(str(cut))
        before = len(lines)
        for line in found.get("lines") or []:
            moved = dict(line)
            for key in ("polygon", "baseline"):
                if line.get(key):
                    moved[key] = [[float(px) + left, float(py) + top] for px, py in line[key]]
            moved["region"] = region["id"]
            lines.append(moved)
        if len(lines) == before:
            empty.append(region["id"])
    return {"width": width, "height": height, "regions": out_regions, "lines": lines, "empty_regions": empty}


def segment_to_geometry(image_path: str | Path, *, regions: list[dict[str, Any]] | None = None, **kwargs: Any) -> Any:
    """`kraken_runtime.segment_to_geometry`, working inside `regions` when there are any: the result's
    `regions_without_lines` lists those the finder found no line in. Without regions it is that function."""
    from fichero_server.llm import kraken_runtime

    if not regions:
        return kraken_runtime.segment_to_geometry(image_path, **kwargs)
    direction = kwargs.get("direction")
    args = {"direction": direction} if direction else {}
    payload = segment_in_regions(image_path, regions, lambda cut: kraken_runtime.segment_lines(cut, **args))
    result = kraken_runtime.geometry_from_segmentation(
        payload, source_name=str(image_path), rendition_id=kwargs.get("rendition_id"), direction=direction)
    empty = payload["empty_regions"]
    return result.model_copy(update={"metadata": {**result.metadata, "regions_without_lines": empty}}) if empty else result
