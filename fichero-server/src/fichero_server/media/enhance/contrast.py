"""Contrast: local contrast on the lightness channel (CLAHE, `media.image_ops.apply_clahe_contrast`) or, where no CLAHE field is set,
the old `factor` as PIL's global contrast (`image.enhance.contrast-clahe`)."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from fichero_server.media.enhance.params import ContrastParams

if TYPE_CHECKING:
    from PIL import Image

STEP = "contrast"
#: Any of these makes the row the CLAHE step; `factor` alone keeps the old PIL contrast.
CLAHE_FIELDS = ("clip", "tile", "gain", "lift", "profile")


Params = ContrastParams


def run(image: Image.Image, params: Params) -> tuple[Image.Image, dict[str, Any]]:
    from PIL import ImageEnhance  # lazy: PIL stays off the engine boot path (#3950)

    # A row that names any CLAHE field (even as null) is the CLAHE step, null meaning the profile's default: how the chain has always read it.
    if params.model_fields_set & set(CLAHE_FIELDS):
        given = {k: getattr(params, k) for k in CLAHE_FIELDS if getattr(params, k) is not None}
        from fichero_server.media.image_ops import apply_clahe_contrast

        return apply_clahe_contrast(image, **given), {"step": "contrast", "method": "clahe", **given}
    return (ImageEnhance.Contrast(image).enhance(float(params.factor)),
            {"step": "contrast", "method": "pil-contrast", "factor": float(params.factor)})
