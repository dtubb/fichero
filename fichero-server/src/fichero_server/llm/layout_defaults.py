"""The layout model to start from for a kind of document (#6749, kraken-scripts-eval 5.4).

Names are the models' own: the shipped DocLayNet nano, LADaS YOLO11l and medieval-manuscript-yolov11n. A kind with
no model (registers, forms, ruled tables) has none: no public model found their columns and headers (0 of 51), so the
regions come from the project's corrected pages.
"""
from __future__ import annotations

DOCLAYNET_11N = "yolo-doclaynet-11n"
LADAS_11L = "yolo11l-ladas"
MEDIEVAL_11N = "medieval-manuscript-yolov11n"

#: kind of document -> (default, larger or alternative offers)
_BY_KIND: dict[str, tuple[str | None, tuple[str, ...]]] = {
    "modern-print": (DOCLAYNET_11N, ()),
    "historical-print": (DOCLAYNET_11N, (LADAS_11L,)),
    "manuscript": (MEDIEVAL_11N, ("medieval-manuscript-yolov11m", "yaltai-yolov8l-segmonto")),
    "non-latin-manuscript": (MEDIEVAL_11N, ()),
    "register": (None, ()),
}


def layout_defaults(kind: str) -> tuple[str | None, tuple[str, ...]]:
    """The default layout model of a document kind and the others to offer with it; an unknown kind raises KeyError."""
    return _BY_KIND[kind]
