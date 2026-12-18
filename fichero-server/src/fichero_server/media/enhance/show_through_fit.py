"""The show-through setting is fitted once for a folder, by region only when the sample is uneven
(`image.enhance.show-through-one-setting-then-regions`, #6196).

`tile_contrast` is how far the page's 4 x 4 tiles differ in show-through contrast (the darkness of the faint marks the ink
threshold leaves, as a share of the page's ink darkness); `fit_scope` says `regions` only when the coefficient of variation of
those tile contrasts is over `CV_LIMIT` on at least `PAGES_NEEDED` of the sample's pages, otherwise `whole`."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from fichero_server.media.enhance.bleed_through import darkness_under_paper, paper_estimate

if TYPE_CHECKING:
    from PIL import Image

CV_LIMIT = 0.5
PAGES_NEEDED = 3
TILES = 4
_K = 0.25  # the bleed-through default: a mark under this share of the ink darkness is show-through
_WINDOW_DIVISOR = 60


def tile_contrast(image: Image.Image) -> list[float]:
    """The mean show-through darkness of each of the 4 x 4 tiles, as a share of the page's ink darkness (16 numbers, 0 where the
    page has no ink to measure against)."""
    import numpy as np

    rgb = np.asarray(image.convert("RGB"))
    dark = darkness_under_paper(rgb, paper_estimate(rgb, _WINDOW_DIVISOR))
    ink_level = float(np.percentile(dark, 99.5))
    if ink_level <= 8.0:
        return [0.0] * (TILES * TILES)
    faint = np.where((dark > 0) & (dark <= _K * ink_level), dark, 0.0) / ink_level
    height, width = faint.shape
    return [
        float(faint[r * height // TILES:(r + 1) * height // TILES, c * width // TILES:(c + 1) * width // TILES].mean())
        for r in range(TILES) for c in range(TILES)
    ]


def _cv(values: list[float]) -> float:
    import numpy as np

    mean = float(np.mean(values))
    return float(np.std(values) / mean) if mean > 1e-9 else 0.0


def fit_scope(pages: list[Image.Image]) -> dict[str, Any]:
    """`{"scope": "whole" | "regions", "cv": [one per page], "uneven_pages": n}` for the sample (the account the rendition row and the
    Set Up card show)."""
    cvs = [round(_cv(tile_contrast(page)), 3) for page in pages]
    uneven = sum(1 for value in cvs if value > CV_LIMIT)
    return {"scope": "regions" if uneven >= PAGES_NEEDED else "whole", "cv": cvs, "uneven_pages": uneven}
