"""The request-side parameters of the enhancement steps, kept apart from the step code so the editor's request models can
subclass them without importing every step (app-import budget, #3950). Each step module re-exports its own as `Params`."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class BinariseParams(BaseModel):
    method: Literal["otsu", "adaptive"] = "adaptive"
    block: int = Field(31, ge=11, le=101, description="Adaptive neighbourhood in pixels; an even value is used as the next odd one.")
    c: int = Field(2, ge=-10, le=10, description="Subtracted from the adaptive local mean; larger keeps less ink.")


class BleedThroughParams(BaseModel):
    method: Literal["a", "b"] = Field("a", description="a: the page alone. b: the page and its verso (mirrored, registered, subtracted).")
    k: float = Field(0.25, ge=0.0, le=0.5, description="A mark lighter than this fraction of the page's ink darkness is show-through.")
    window_divisor: int = Field(60, ge=20, le=120, description="The paper estimate's closing kernel is the long side divided by this.")
    gain: float | None = Field(None, ge=0.0, le=1.0, description="Method b: the verso's share seen through; empty fits it.")
    verso_path: str | None = Field(None, description="Method b: the verso image file, when it is not handed to `run`.")


class DenoiseParams(BaseModel):
    radius: int = Field(3, ge=3, le=5, description="Median filter size (3 or 5; 4 and above 5 read as 5).")
    speck: int = Field(5, ge=0, le=9, description="Ink blobs no larger than this many pixels each way are removed; 0 is off.")


class RuledLinesParams(BaseModel):
    colour: Literal["auto", "green", "blue", "red", "none"] = Field("auto", description="Which ruling colour; auto takes the colour with most ruling.")
    max_width: int = Field(3, ge=1, le=10, description="Ruling is thinner than this, in pixels.")
    min_length: float = Field(0.3, ge=0.1, le=1.0, description="Ruling is longer than this fraction of the page's side.")
    inpaint_radius: int = Field(3, ge=1, le=10)


class StainFlattenParams(BaseModel):
    kernel_divisor: int = Field(40, ge=20, le=80, description="The closing kernel is the page's long side divided by this.")
    strength: float = Field(1.0, ge=0.0, le=1.0, description="Blend of the flattened lightness with the original (1 is all flattened).")


class RotateParams(BaseModel):
    angle: float = Field(ge=-360.0, le=360.0)
    expand: bool = True


class ContrastParams(BaseModel):
    """`factor` is the old PIL contrast; any of the rest makes it the CLAHE step (`image.enhance.contrast-clahe`)."""

    factor: float = Field(1.0, ge=0.0, le=10.0)
    clip: float | None = Field(None, ge=1.0, le=4.0)
    tile: int | None = Field(None, ge=4, le=16)
    gain: float | None = Field(None, ge=0.8, le=1.4)
    lift: float | None = Field(None, ge=-20.0, le=20.0)
    profile: Literal["handwritten", "typescript"] | None = None


class DeskewParams(BaseModel):
    """No tunables yet: the threshold is `image_ops.STRAIGHTEN_MIN_DEGREES`."""
