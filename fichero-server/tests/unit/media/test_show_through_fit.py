"""`image.enhance.show-through-one-setting-then-regions` (#6196): one setting for the folder unless the sample is uneven."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from fichero_server.media.enhance.show_through_fit import fit_scope, tile_contrast

_REAL_PAGE = Path(__file__).resolve().parents[2] / "fixtures/paleography/dialogo_lengua_page_18.pdf"


def _page(left_faint: int, right_faint: int, seed: int) -> Image.Image:
    """Paper 235, dark ink strokes, and faint mirrored marks of the given darkness on the left and right halves."""
    rng = np.random.default_rng(seed)
    grey = np.full((400, 400), 235, dtype=np.uint8)
    for y in range(20, 380, 40):
        grey[y:y + 4, 30:370] = 40
    for faint, xs in ((left_faint, slice(0, 200)), (right_faint, slice(200, 400))):
        for y in range(40, 380, 40):
            if faint:
                grey[y:y + 10, xs][rng.random((10, grey[y:y + 10, xs].shape[1])) < 0.6] = 235 - faint
    return Image.fromarray(grey).convert("RGB")


def test_a_uniform_sample_is_fitted_once_for_the_whole_page():
    fit = fit_scope([_page(25, 25, seed) for seed in range(5)])
    assert fit["scope"] == "whole"
    assert fit["uneven_pages"] == 0


def test_a_sample_faint_on_one_half_and_strong_on_the_other_is_fitted_by_region():
    fit = fit_scope([_page(2, 55, seed) for seed in range(5)])
    assert fit["scope"] == "regions"
    assert fit["uneven_pages"] >= 3


def test_two_uneven_pages_of_five_are_not_enough():
    pages = [_page(2, 55, 0), _page(2, 55, 1)] + [_page(25, 25, seed) for seed in range(2, 5)]
    assert fit_scope(pages)["scope"] == "whole"


def test_the_real_checked_in_page_gives_sixteen_finite_tile_contrasts_and_a_scope():
    """Measured on the licensed real page in the repo's paleography fixtures (one page, no verso: it shows the fit runs on a real
    scan, not that the 0.5 limit is right for a real recto/verso pair, which the repo has none of)."""
    from fichero_server.workflows.tools.prepare_images import _load_pages

    pages, _ = _load_pages(_REAL_PAGE, pdf_dpi=100)
    tiles = tile_contrast(pages[0])
    assert len(tiles) == 16 and all(np.isfinite(tiles)) and max(tiles) > 0
    assert fit_scope(pages[:1])["scope"] in {"whole", "regions"}
