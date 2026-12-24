"""Provider-neutral OCR/transcription geometry contracts.

This module normalizes geometry returned by deterministic OCR engines
(Apple Vision, Google Vision, AWS Textract, Tesseract-style TSV) and by
prompted VLM JSON into one typed shape. It does not call providers.
"""

from __future__ import annotations

import csv
import json
from enum import StrEnum
from io import StringIO
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


OCRProviderKind = Literal[
    "apple_vision",
    "vlm_json",
    "google_vision",
    "google_document_ai",
    "aws_textract",
    "azure_document_intelligence",
    "tesseract_tsv",
    "paddleocr",
    "easyocr",
    "doctr",
    "pymupdf",
]


class OCRGeometryLevel(StrEnum):
    PAGE = "page"
    BLOCK = "block"
    LINE = "line"
    WORD = "word"
    REGION = "region"


class OCRCloudProviderBlocked(RuntimeError):
    """Raised when cloud OCR would violate local-only/no-cloud policy."""

    def __init__(self, provider: str, because: str | None = None) -> None:
        super().__init__(
            because
            or f"OCR provider '{provider}' would upload content to a cloud service; "
            "disable local-only mode or choose a local/on-device OCR provider."
        )
        self.provider = provider


class OCRGeometryBox(BaseModel):
    """One normalized OCR/transcription geometry record."""

    model_config = ConfigDict(extra="forbid")

    text: str
    bbox: list[float] = Field(
        ...,
        description=(
            "Normalized [x, y, width, height] values in the range 0..1, "
            "top-left origin (y grows downward, matching image/W3C space)."
        ),
    )
    level: OCRGeometryLevel = OCRGeometryLevel.WORD
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    # Character span of this box's text inside the OWNING artifact's content
    # string (#4309). Keeping the box↔text link explicit is what lets a later
    # content edit re-map its segment instead of orphaning the geometry.
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=0)
    page_index: int | None = Field(default=None, ge=0)
    provider: str | None = None
    model: str | None = None
    coordinate_space: str = "normalized"
    source: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("bbox")
    @classmethod
    def _validate_bbox(cls, value: list[float]) -> list[float]:
        if len(value) != 4:
            raise ValueError("bbox must have four values: [x, y, width, height]")
        coerced = [float(item) for item in value]
        x, y, width, height = coerced
        if width < 0 or height < 0:
            raise ValueError("bbox width and height must be non-negative")
        if any(item < 0.0 or item > 1.0 for item in coerced):
            raise ValueError("bbox values must be normalized to the range 0..1")
        if x + width > 1.000001 or y + height > 1.000001:
            raise ValueError("bbox extends outside the normalized page/image bounds")
        return coerced

    @field_validator("text", mode="before")
    @classmethod
    def _coerce_text(cls, value: object) -> str:
        return str(value or "")


class OCRGeometryResult(BaseModel):
    """Normalized OCR/transcription text plus geometry records."""

    model_config = ConfigDict(extra="forbid")

    text: str = ""
    provider: str
    model: str | None = None
    boxes: list[OCRGeometryBox] = Field(default_factory=list)
    source: str | None = None
    #: WHICH PICTURE these boxes were measured on (2026-08-23).
    #:
    #: The whole box set shares one frame, so the frame belongs here rather
    #: than on each box. ``None`` means the document's own image, which is
    #: what every result before entry-scoped runs means.
    #:
    #: When a tool runs on a region node it is handed that node's CROP, so its
    #: boxes are fractions of the crop and NOT of the page. A renderer that
    #: assumed otherwise would draw an entry's boxes across the whole page,
    #: which looks like a plausible result rather than an obvious bug. Naming
    #: the rendition is what lets the display side resolve them — through
    #: ``region_math.rect_to_parent`` — instead of guessing.
    rendition_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("text", mode="before")
    @classmethod
    def _coerce_text(cls, value: object) -> str:
        return str(value or "")


_CLOUD_OCR_PROVIDERS = {
    "google",
    "google_vision",
    "google_document_ai",
    "gcp",
    "aws",
    "amazon",
    "aws_textract",
    "textract",
    "azure",
    "azure_document_intelligence",
    "azure_form_recognizer",
}


def enforce_ocr_provider_policy(provider: str, *, local_only: bool | None = None) -> None:
    """Reject cloud OCR providers when local-only/no-cloud mode is active. With `local_only` left out, the SHARED egress
    check decides (`source.egress.every-call-site`): the Set Up places answer and the local-only setting, the same one
    every model call meets. Call it where a cloud OCR client is built."""

    normalized = _provider_key(provider)
    if normalized not in _CLOUD_OCR_PROVIDERS:
        return
    if local_only is None:
        from fichero_server.llm import is_local_only
        from fichero_server.recipes.places import refusal

        because = refusal("cloud")
        if because:
            raise OCRCloudProviderBlocked(provider, because)
        local_only = is_local_only()
    if local_only:
        raise OCRCloudProviderBlocked(provider)


def ocr_bbox_coverage(result: OCRGeometryResult) -> float:
    """Return the fraction of non-empty result lines/words that have geometry."""

    tokens = [token for token in result.text.split() if token]
    if not tokens:
        return 0.0
    boxed_tokens = sum(len(box.text.split()) for box in result.boxes if box.text)
    return min(1.0, boxed_tokens / len(tokens))


#: Key under which every producer records WHY a result has the boxes it has.
#: An empty box list is three different facts wearing one costume, and only
#: one of them means the page has no text on it (#4309/#4418).
GEOMETRY_STATUS_KEY = "geometry_status"

#: Key carrying the human-readable reason behind a non-``captured`` status.
GEOMETRY_REASON_KEY = "geometry_reason"

#: Key marking a result whose boxes are real but implausibly few for the page.
GEOMETRY_SPARSE_KEY = "geometry_sparse"

#: Key recording what the sparse judgement was measured against.
GEOMETRY_SPARSE_REFERENCE_KEY = "geometry_sparse_reference"

#: Below this share of a reference engine's units, a result is called sparse.
#:
#: Measured, not guessed (2026-09-04, three engines over six pages). macOS 26's
#: RecognizeDocumentsRequest returned 7 words where Apple's older API found 45
#: on Caciques 533r (0.16) and 2 against 59 on a 1927 diary page (0.03), while
#: on pages it handles well it returned 0.73-1.0 of the reference. A quarter
#: separates those two collapses from every page that worked, with room on
#: both sides; a tighter threshold would start calling working pages sparse.
SPARSE_GEOMETRY_RATIO = 0.25


class OCRGeometryStatus(StrEnum):
    """Why a page's geometry looks the way it does.

    Distinguishing these is the same discipline as ``produced_nothing`` vs
    ``not_run`` elsewhere in the engine: a workflow that cannot produce
    geometry must SAY it could not, rather than omitting the field and letting
    a reader conclude the page is blank. For archival material the difference
    is material — "nothing was recognised here" is a claim about the page,
    "this engine cannot localise text" is a claim about the engine.
    """

    #: Boxes exist.
    CAPTURED = "captured"
    #: The engine ran, can localise, and localised nothing on this page.
    PRODUCED_NOTHING = "produced_nothing"
    #: The engine ran but cannot localise text at all (most LLM providers).
    NOT_SUPPORTED = "not_supported"
    #: Geometry capture was never attempted on this pass.
    NOT_RUN = "not_run"
    #: Geometry WAS requested and the engine answered with something that
    #: could not be read as geometry — unparseable JSON, no boxes, coordinates
    #: outside the page, or box text that does not appear in the transcription
    #: (#4553 follow-up). Distinct from NOT_SUPPORTED: the model was asked, it
    #: replied, and the reply was rejected. Mapping this onto any of the three
    #: above would claim something untrue about the engine or the page.
    MALFORMED = "malformed"


def geometry_unavailable(
    *,
    status: OCRGeometryStatus,
    provider: str,
    reason: str,
    model: str | None = None,
    text: str = "",
    source: str | None = None,
) -> OCRGeometryResult:
    """Record that a pass produced no geometry, and why.

    Returns a real, persistable record with zero boxes — NOT ``None``. The
    point is that "this provider does not localise text" survives to the
    reader, so the overlay can say so instead of rendering an empty page that
    implies nothing was recognised.
    """
    if status is OCRGeometryStatus.CAPTURED:
        raise ValueError(
            "geometry_unavailable is for the no-geometry cases; a captured "
            "result must carry its boxes"
        )
    return OCRGeometryResult(
        text=text,
        provider=provider,
        model=model,
        boxes=[],
        source=source,
        metadata={GEOMETRY_STATUS_KEY: str(status), GEOMETRY_REASON_KEY: reason},
    )


def flag_sparse_geometry(
    result: OCRGeometryResult,
    *,
    reference_count: int,
    reference_provider: str,
    ratio: float = SPARSE_GEOMETRY_RATIO,
) -> OCRGeometryResult:
    """Mark a result whose boxes are real but far too few to be the page.

    ``CAPTURED`` is true of a result with six boxes on a thirty-line page, and
    saying only that is how an engine's failure becomes a claim about the
    document. Measured on Caciques 533r: macOS 26's document request found six
    lines where the page has about thirty, and every one of them sat on the
    archival stamp or the signature. A reader shown "6 lines" with no further
    signal concludes the page holds six lines.

    So the boxes are kept — they are real — and the result additionally says it
    is implausibly sparse relative to a reference engine that saw the same
    pixels. Sparse is NOT a status: the status stays honest at ``CAPTURED``,
    because boxes genuinely were captured. Consumers that care can refuse to
    treat a sparse result as a page description; consumers that do not care
    are unaffected, which is why this rides in metadata rather than widening
    the enum every existing reader switches on.
    """
    if reference_count <= 0:
        return result
    found = len(result.boxes)
    if found >= reference_count * ratio:
        return result
    updated = result.model_copy(deep=True)
    updated.metadata[GEOMETRY_SPARSE_KEY] = True
    updated.metadata[GEOMETRY_SPARSE_REFERENCE_KEY] = (
        f"{found} boxes against {reference_count} from {reference_provider} "
        f"on the same image ({found / reference_count:.0%})"
    )
    return updated


def is_sparse_geometry(result: OCRGeometryResult | None) -> bool:
    """Whether this result admitted it is too thin to describe the page."""
    if result is None:
        return False
    return bool(result.metadata.get(GEOMETRY_SPARSE_KEY))


def geometry_status(result: OCRGeometryResult | None) -> OCRGeometryStatus:
    """Read a result's status, defaulting honestly.

    ``None`` means nothing was recorded, which is ``NOT_RUN`` — never
    ``PRODUCED_NOTHING``. Conflating the two is exactly the failure this enum
    exists to prevent.
    """
    if result is None:
        return OCRGeometryStatus.NOT_RUN
    if result.boxes:
        return OCRGeometryStatus.CAPTURED
    recorded = result.metadata.get(GEOMETRY_STATUS_KEY)
    if recorded:
        return OCRGeometryStatus(str(recorded))
    # A boxless result with no recorded status predates this contract. It is
    # not evidence the page is blank, so say the weaker true thing.
    return OCRGeometryStatus.NOT_RUN


def lines_only(result: OCRGeometryResult) -> OCRGeometryResult:
    """The result's line boxes with no text and no word boxes: a finder's geometry, never a reading (#5451)."""
    boxes = [b.model_copy(update={"text": "", "char_start": None, "char_end": None})
             for b in result.boxes if b.level == OCRGeometryLevel.LINE]
    return result.model_copy(update={"text": "", "boxes": boxes})


def from_apple_vision_result(
    result: Any,
    *,
    provider: str = "apple_vision",
    model: str = "VNRecognizeTextRequest",
    source: str | None = None,
) -> OCRGeometryResult:
    """Map #1644 Apple Vision geometry dataclasses into the shared contract."""

    boxes: list[OCRGeometryBox] = []
    for level, values in (
        (OCRGeometryLevel.LINE, getattr(result, "line_boxes", []) or []),
        (OCRGeometryLevel.WORD, getattr(result, "word_boxes", []) or []),
    ):
        for item in values:
            boxes.append(
                OCRGeometryBox(
                    text=getattr(item, "text", ""),
                    bbox=list(getattr(item, "bbox")),
                    level=level,
                    confidence=getattr(item, "confidence", None),
                    page_index=getattr(item, "page_index", None),
                    char_start=getattr(item, "char_start", None),
                    char_end=getattr(item, "char_end", None),
                    provider=provider,
                    model=model,
                    source=source,
                )
            )
    return OCRGeometryResult(
        text=getattr(result, "text", ""),
        provider=provider,
        model=model,
        boxes=boxes,
        source=source,
    )


#: Marker recorded in ``OCRGeometryResult.metadata`` so "this page has no text
#: layer" is distinguishable from "this page was never processed" and from
#: "recognition ran and found nothing" (#4418). All three would otherwise look
#: identical — an empty box list — and only one of them means the overlay
#: should say geometry is unavailable rather than showing an empty page.
PDF_TEXT_LAYER_FLAG = "pdf_text_layer_present"


def pdf_rect_to_display(
    rotation: int,
    display_width: float,
    display_height: float,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> tuple[float, float, float, float]:
    """Map an UNROTATED PDF rect into the page's DISPLAY space.

    THE CONTRACT, not one library's quirk. A PDF page has two coordinate
    systems and the format does not make you choose between them: content —
    text rectangles, annotation rects, the MediaBox — is authored in
    UNROTATED page space, while ``/Rotate`` says how that page is to be
    PRESENTED. Every renderer honours ``/Rotate``, so the bitmap a reader
    looks at is the rotated one, and its dimensions are the unrotated page's
    swapped on a quarter turn. Geometry normalised against one and drawn on
    the other lands ninety degrees out of true — boxes sideways across the
    text they describe.

    Fichero normalises geometry in DISPLAY space, because that is the frame
    every rendition of a page shares: the thumbnail, the display image, the
    editor preview and the reader all show the page the way it is meant to be
    read. So a producer reading content coordinates must pass them through
    here first, and a consumer that draws in unrotated page space (PDFKit
    annotations are the one that matters) undoes it on the way out.

    This is why the signature takes numbers rather than a page object: it
    holds for any PDF library. pypdfium2 splits this way (``PdfPages.size``
    and ``render`` are the rotated view, ``PdfPages.words`` is unrotated), and
    so did PyMuPDF before it (#4609).

    ``display_width``/``display_height`` are the RENDERED page's dimensions.
    ``rotation`` is ``/Rotate``: 0/90/180/270. Anything else is a malformed
    page and raises, rather than silently landing every box at a guessed
    angle.
    """
    rotation %= 360
    if rotation == 0:
        return x0, y0, x1, y1
    if rotation == 90:
        # Point map: (x, y) -> (W - y, x). Swapping the y pair keeps x0<x1.
        return display_width - y1, x0, display_width - y0, x1
    if rotation == 180:
        return display_width - x1, display_height - y1, display_width - x0, display_height - y0
    if rotation == 270:
        return y0, display_height - x1, y1, display_height - x0
    raise ValueError(
        f"pdf_rect_to_display: unsupported page rotation {rotation}; "
        "PDF /Rotate must be a multiple of 90"
    )


def from_pdf_text_layer(
    pdf: Any,
    index: int,
    *,
    model: str | None = None,
    source: str | None = "pdf_text_layer",
) -> OCRGeometryResult:
    """Read a PDF page's existing text layer as geometry — no model involved.

    A PDF with a text layer already carries the answer: every word and its
    rectangle, in page space, produced when the file was made. A plain text
    read flattens that to a string and the rectangles are dropped at the
    moment of extraction (#4418). ``PdfPages.words`` (pypdfium2, #4609) gives
    the words WITH their geometry.

    So for born-digital PDFs — and every scan someone has already OCR'd
    elsewhere — regions need no model, no workflow and no new pipeline.

    Coordinates are normalised to the 0..1, top-left-origin space every other
    producer in this module targets. That is deliberate and load-bearing: the
    image-preparation workflows produce SEVERAL renditions of one page
    (original, enhanced, deskewed, split), so geometry tied to any one
    rendition's pixels is wrong against all the others. Page-relative
    fractions survive every rendition and every zoom level.

    ``text`` is the word stream joined in reading order, and each box's
    ``char_start``/``char_end`` index into exactly that string — the model
    documents spans as offsets into "the OWNING artifact's content", so
    building both here keeps them consistent by construction rather than by
    hoping a separately-extracted string happens to match.

    A page with no text layer returns a result with NO boxes and
    ``metadata[PDF_TEXT_LAYER_FLAG] = False``. That is the honest answer for a
    scan: geometry is unavailable, which is not the same as recognising
    nothing.
    """
    page_width, page_height = (float(side) for side in pdf.size(index))
    if page_width <= 0 or page_height <= 0:
        raise ValueError(
            "from_pdf_text_layer: page has no usable dimensions "
            f"({page_width}x{page_height}) — cannot normalise geometry"
        )

    rotation = pdf.rotation(index)

    words = pdf.words(index)

    boxes: list[OCRGeometryBox] = []
    parts: list[str] = []
    cursor = 0
    for word in words:
        # Word tuples: (x0, y0, x1, y1, text). Top-left origin, unrotated page space.
        x0, y0, x1, y1 = pdf_rect_to_display(
            rotation,
            page_width,
            page_height,
            float(word[0]),
            float(word[1]),
            float(word[2]),
            float(word[3]),
        )
        text = str(word[4] or "")
        if not text:
            continue

        if parts:
            parts.append(" ")
            cursor += 1
        char_start = cursor
        parts.append(text)
        cursor += len(text)

        # Clamp before normalising: a rect may sit a hair outside the page box
        # (rotation, negative-origin MediaBox), and the model rejects anything
        # outside 0..1 — correctly, but a fraction of a point should not lose
        # the whole word's geometry.
        left = min(max(x0, 0.0), page_width)
        top = min(max(y0, 0.0), page_height)
        right = min(max(x1, 0.0), page_width)
        bottom = min(max(y1, 0.0), page_height)
        boxes.append(
            OCRGeometryBox(
                text=text,
                bbox=[
                    left / page_width,
                    top / page_height,
                    max(right - left, 0.0) / page_width,
                    max(bottom - top, 0.0) / page_height,
                ],
                level=OCRGeometryLevel.WORD,
                # No confidence: the text layer is not a recognition result.
                # Inventing 1.0 would claim a certainty this is not measuring.
                confidence=None,
                char_start=char_start,
                char_end=cursor,
                page_index=index,
                provider="pymupdf",
                model=model,
                source=source,
            )
        )

    return OCRGeometryResult(
        text="".join(parts),
        provider="pymupdf",
        model=model,
        boxes=boxes,
        source=source,
        metadata={
            PDF_TEXT_LAYER_FLAG: bool(boxes),
            GEOMETRY_STATUS_KEY: str(
                OCRGeometryStatus.CAPTURED
                if boxes
                else OCRGeometryStatus.PRODUCED_NOTHING
            ),
            GEOMETRY_REASON_KEY: (
                "pdf text layer read"
                if boxes
                else "this PDF page has no text layer to read"
            ),
            "page_width": page_width,
            "page_height": page_height,
        },
    )


def _strip_code_fence(text: str) -> str:
    """Drop a ```…``` / ```json fence wrapping a JSON reply, if present.

    Gemini (and most chat VLMs) wrap JSON in a Markdown fence by default even
    when asked not to. A fenced reply is not malformed geometry — it is
    perfectly good JSON with three backticks and a language tag in front of it
    — so peel the wrapper before parsing rather than rejecting the page.
    """
    s = text.strip()
    if not s.startswith("```"):
        return s
    first_newline = s.find("\n")
    if first_newline == -1:
        return s
    s = s[first_newline + 1:]
    trimmed = s.rstrip()
    if trimmed.endswith("```"):
        s = trimmed[:-3]
    return s.strip()


def _first_json_value(text: str) -> Any | None:
    """The first balanced JSON object or array embedded in prose, or ``None``.

    A model that adds a sentence before or after the JSON ("Here are the
    boxes: {…}") still returned usable geometry; scan for the first ``{`` or
    ``[`` and walk to its balanced close, respecting quoted strings and
    escapes, so a brace inside a transcribed word does not end the scan early.
    """
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        if start == -1:
            continue
        depth = 0
        in_string = False
        escaped = False
        for index in range(start, len(text)):
            char = text[index]
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == opener:
                depth += 1
            elif char == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:index + 1])
                    except (ValueError, TypeError):
                        break
    return None


def _decode_vlm_payload(payload: str | dict[str, Any] | list[Any]) -> dict[str, Any]:
    """Decode a VLM reply into the boxes dict, tolerating the shapes models return.

    Three deviations show up on real replies, and each one used to make the
    whole page's geometry unparseable — a silent MALFORMED result over a paid
    call (Daniel, 2026-09-07: a Gemini run billed ~1704 output tokens and
    produced ZERO boxes because its reply never reached the box parser):

    - the JSON wrapped in a ```json … ``` Markdown fence (Gemini's default),
    - a sentence of prose before or after the JSON,
    - a BARE top-level array of box items instead of the ``{"boxes": [...]}``
      object our prompt asks for — which is exactly Gemini's own native
      bounding-box output shape (``[{"box_2d": […], "label": "…"}, …]``).

    A dict passes through unchanged; a bare list is wrapped as
    ``{"boxes": [...]}``; a string is fence-stripped and parsed, and if that
    fails the first balanced JSON value embedded in it is parsed instead.
    Anything that still cannot be read as JSON raises, so a genuinely unusable
    reply is rejected loudly rather than mistaken for empty geometry.
    """
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, list):
        return {"boxes": payload}
    if not isinstance(payload, str):
        raise ValueError(
            "VLM OCR geometry payload must be JSON text, a JSON object, or a list"
        )
    stripped = _strip_code_fence(payload)
    try:
        decoded = json.loads(stripped)
    except (ValueError, TypeError):
        decoded = _first_json_value(stripped)
        if decoded is None:
            # Re-raise a clean JSON error so the caller records the real reason.
            json.loads(stripped)
    if isinstance(decoded, list):
        return {"boxes": decoded}
    if isinstance(decoded, dict):
        return decoded
    raise ValueError("VLM OCR geometry payload must be a JSON object or array")


def parse_vlm_geometry(
    payload: str | dict[str, Any],
    *,
    provider: str = "vlm_json",
    model: str | None = None,
    page_width: float | None = None,
    page_height: float | None = None,
) -> OCRGeometryResult:
    """Parse prompted VLM JSON boxes, including common Qwen-style shapes."""

    data = _decode_vlm_payload(payload)
    width = _first_number(data, "image_width", "width", "page_width") or page_width
    height = _first_number(data, "image_height", "height", "page_height") or page_height
    items = _box_items(data)
    # Decide the INPUT coordinate space once, for the whole reply, before any
    # box is normalized (#4372). A box on its own cannot tell Gemini's 0..1000
    # grid from honest pixels; the reply as a whole can, and the boxes all
    # share one frame anyway. See _detect_vlm_coordinate_space.
    space = _detect_vlm_coordinate_space(
        items, provider=provider, model=model, page_width=width, page_height=height
    )
    boxes = [
        _box_from_vlm_item(
            item,
            provider=provider,
            model=model,
            page_width=width,
            page_height=height,
            space=space,
        )
        for item in items
    ]
    return OCRGeometryResult(
        text=str(data.get("text") or _join_box_text(boxes)),
        provider=provider,
        model=model,
        boxes=boxes,
        metadata={
            "format": "vlm_json",
            # Name the frame these boxes were read in — the parsed space and
            # the frame the reply claimed — so a wrong reading is legible in
            # the artifact instead of only visible as misplaced rectangles.
            "source_coordinate_space": space,
            "declared_frame": (
                [width, height] if width and height else None
            ),
        },
    )


#: Coordinate spaces ``parse_vlm_geometry`` can read a reply in.
#:
#: - ``normalized``: fractions of the image, 0..1 — what our prompt asks for.
#: - ``normalized_1000``: Gemini's native grid, 0..1000 ints, top-left origin.
#: - ``pixel``: pixels of the frame the reply named in image_width/image_height.
VLMCoordinateSpace = Literal["normalized", "normalized_1000", "pixel"]

_GEMINI_NORMALIZED_SCALE = 1000.0


def _is_gemini_family(provider: str, model: str | None) -> bool:
    """Whether this reply comes from a model that normalizes boxes to 0..1000.

    Gemini's documented box format is ``box_2d`` = ``[ymin, xmin, ymax, xmax]``
    scaled to 0..1000 regardless of the image's pixel size. Models reach us
    through OpenRouter as ``google/gemini-…``, so the family shows up in the
    MODEL id as often as in the provider.
    """
    haystack = f"{_provider_key(provider)} {_provider_key(model or '')}"
    return "gemini" in haystack


def _raw_bbox_values(item: Any) -> list[float]:
    """Every numeric coordinate in one box item, whatever key shape it uses."""
    if not isinstance(item, dict):
        return []
    for key in ("bbox", "bbox_2d", "box_2d", "box"):
        value = item.get(key)
        if isinstance(value, (list, tuple)) and len(value) == 4:
            try:
                return [float(entry) for entry in value]
            except (TypeError, ValueError):
                return []
    if {"x", "y", "width", "height"}.issubset(item):
        try:
            return [float(item[key]) for key in ("x", "y", "width", "height")]
        except (TypeError, ValueError):
            return []
    return []


def _detect_vlm_coordinate_space(
    items: list[Any],
    *,
    provider: str,
    model: str | None,
    page_width: float | None,
    page_height: float | None,
) -> VLMCoordinateSpace:
    """Which space the reply's coordinates are in — decided ONCE, page-wide.

    The bug this exists for (Daniel, 2026-09-02): a Gemini flash-lite reply
    answered the fractions prompt in its native 0..1000 grid while honestly
    naming the image's real pixel frame. Read box-by-box, every value was
    "> 1, so it must be pixels", and dividing 0..1000 numbers by a ~2500px
    page squashed the whole page's lines into a thin band across the top
    ~15% — geometry that looks authoritative and is wrong everywhere.

    A single box cannot distinguish the two readings. The reply can: if the
    model is Gemini-family, no coordinate exceeds 1000, and the frame it
    claimed is meaningfully bigger than 1000, then the pixel reading would
    confine every box to the top-left corner of its own declared frame. That
    is not a page of text; it is the 0..1000 grid.
    """
    values = [value for item in items for value in _raw_bbox_values(item)]
    if not values:
        return "normalized"
    if all(0.0 <= value <= 1.0 for value in values):
        return "normalized"
    if max(values) > _GEMINI_NORMALIZED_SCALE:
        # Larger than the grid can express — these really are pixels.
        return "pixel"
    if not _is_gemini_family(provider, model):
        return "pixel" if (page_width and page_height) else "normalized"
    # Gemini-family, nothing above 1000. Trust the declared frame only when
    # it is small enough that pixels and the grid mean nearly the same thing.
    if page_width and page_height and max(page_width, page_height) <= 1024:
        return "pixel"
    return "normalized_1000"


def parse_google_vision_response(
    response: dict[str, Any],
    *,
    provider: str = "google_vision",
    model: str | None = "text_detection",
    page_width: float | None = None,
    page_height: float | None = None,
) -> OCRGeometryResult:
    """Parse a Google Vision textAnnotations-style fixture."""

    annotations = response.get("textAnnotations") or response.get("text_annotations") or []
    if not isinstance(annotations, list):
        raise ValueError("Google Vision response textAnnotations must be a list")
    full_text = ""
    boxes: list[OCRGeometryBox] = []
    for index, annotation in enumerate(annotations):
        if not isinstance(annotation, dict):
            continue
        text = str(annotation.get("description") or "")
        if index == 0:
            full_text = text
            continue
        bbox = _bbox_from_google_poly(
            annotation.get("boundingPoly") or annotation.get("bounding_poly"),
            page_width=page_width,
            page_height=page_height,
        )
        boxes.append(
            OCRGeometryBox(
                text=text,
                bbox=bbox,
                level=OCRGeometryLevel.WORD,
                provider=provider,
                model=model,
            )
        )
    return OCRGeometryResult(
        text=full_text or _join_box_text(boxes),
        provider=provider,
        model=model,
        boxes=boxes,
        metadata={"format": "google_text_annotations"},
    )


def parse_aws_textract_response(
    response: dict[str, Any],
    *,
    provider: str = "aws_textract",
    model: str | None = "detect_document_text",
) -> OCRGeometryResult:
    """Parse an AWS Textract Blocks fixture."""

    blocks = response.get("Blocks") or response.get("blocks") or []
    if not isinstance(blocks, list):
        raise ValueError("AWS Textract response Blocks must be a list")
    boxes: list[OCRGeometryBox] = []
    for block in blocks:
        if not isinstance(block, dict):
            continue
        kind = str(block.get("BlockType") or block.get("block_type") or "").upper()
        if kind not in {"LINE", "WORD"}:
            continue
        geometry = block.get("Geometry") or block.get("geometry") or {}
        bbox_raw = geometry.get("BoundingBox") or geometry.get("bounding_box")
        if not isinstance(bbox_raw, dict):
            raise ValueError("AWS Textract text block is missing Geometry.BoundingBox")
        boxes.append(
            OCRGeometryBox(
                text=str(block.get("Text") or block.get("text") or ""),
                bbox=[
                    float(bbox_raw.get("Left", bbox_raw.get("left", 0.0))),
                    float(bbox_raw.get("Top", bbox_raw.get("top", 0.0))),
                    float(bbox_raw.get("Width", bbox_raw.get("width", 0.0))),
                    float(bbox_raw.get("Height", bbox_raw.get("height", 0.0))),
                ],
                level=OCRGeometryLevel.LINE if kind == "LINE" else OCRGeometryLevel.WORD,
                confidence=_confidence_0_1(block.get("Confidence") or block.get("confidence")),
                page_index=_zero_based_page(block.get("Page") or block.get("page")),
                provider=provider,
                model=model,
            )
        )
    return OCRGeometryResult(
        text=_join_line_or_word_text(boxes),
        provider=provider,
        model=model,
        boxes=boxes,
        metadata={"format": "aws_textract_blocks"},
    )


def parse_tesseract_tsv(
    tsv_text: str,
    *,
    page_width: float,
    page_height: float,
    provider: str = "tesseract_tsv",
    model: str | None = None,
) -> OCRGeometryResult:
    """Parse Tesseract TSV output into normalized word boxes."""

    rows = csv.DictReader(StringIO(tsv_text), delimiter="\t")
    boxes: list[OCRGeometryBox] = []
    for row in rows:
        text = str(row.get("text") or "").strip()
        if not text:
            continue
        boxes.append(
            OCRGeometryBox(
                text=text,
                bbox=_normalize_xywh(
                    [
                        _float(row.get("left")),
                        _float(row.get("top")),
                        _float(row.get("width")),
                        _float(row.get("height")),
                    ],
                    page_width=page_width,
                    page_height=page_height,
                ),
                level=OCRGeometryLevel.WORD,
                confidence=_confidence_0_1(row.get("conf")),
                page_index=_zero_based_page(row.get("page_num")),
                provider=provider,
                model=model,
                coordinate_space="tesseract_tsv_pixels",
            )
        )
    return OCRGeometryResult(
        text=_join_box_text(boxes),
        provider=provider,
        model=model,
        boxes=boxes,
        metadata={"format": "tesseract_tsv"},
    )


# =============================================================================
# Addressing — resolving a piece of text to the region it came from
# =============================================================================
#
# This is the seam #4418 and #4405 both name, and it is deliberately ONE
# implementation. A region, a text span and a claim all address the same thing
# through ``char_start``/``char_end`` into the owning artifact's content; a
# second addressing scheme would mean two answers to "where did this line come
# from", which for archival material is worse than none.


class SpanRegion(BaseModel):
    """Where a span of transcribed text sits on the page."""

    model_config = ConfigDict(extra="forbid")

    char_start: int
    char_end: int
    #: Union of every contributing box, as normalized [x, y, width, height].
    bbox: list[float]
    #: The boxes that produced the union, so a caller can highlight per word
    #: instead of one blunt rectangle when the geometry supports it.
    boxes: list[OCRGeometryBox]
    level: OCRGeometryLevel


def attach_char_spans(result: OCRGeometryResult) -> OCRGeometryResult:
    """Anchor boxes that arrived without spans into the result's own text.

    Apple Vision and the PDF text layer build text and spans together, so they
    are consistent by construction. A prompted VLM returns boxes and a
    transcription as separate things, so the link has to be established — and
    without it those boxes are un-addressable: they can be drawn on the page
    but no line of the transcript can be resolved to them.

    Matching walks forward through the text, so a word repeated on the page
    anchors to its own occurrence rather than always to the first. A box whose
    text cannot be found is left unanchored rather than pointed somewhere
    plausible — a wrong region is a wrong claim about the page.
    """
    text = result.text or ""
    if not text:
        return result
    cursor = 0
    updated: list[OCRGeometryBox] = []
    for box in result.boxes:
        if box.char_start is not None and box.char_end is not None:
            updated.append(box)
            continue
        needle = box.text
        if not needle:
            updated.append(box)
            continue
        found = text.find(needle, cursor)
        if found < 0:
            # Fall back to a search from the start before giving up: box order
            # need not match reading order.
            found = text.find(needle)
        if found < 0:
            updated.append(box)
            continue
        end = found + len(needle)
        cursor = end
        updated.append(box.model_copy(update={"char_start": found, "char_end": end}))
    return result.model_copy(update={"boxes": updated})


def boxes_for_span(
    result: OCRGeometryResult,
    char_start: int,
    char_end: int,
    *,
    level: OCRGeometryLevel | None = None,
) -> list[OCRGeometryBox]:
    """Return the boxes whose text overlaps ``[char_start, char_end)``.

    Boxes with no recorded span cannot be placed against the text and are
    excluded rather than guessed at.
    """
    if char_end <= char_start:
        return []
    matches = [
        box
        for box in result.boxes
        if box.char_start is not None
        and box.char_end is not None
        and box.char_start < char_end
        and box.char_end > char_start
        and (level is None or box.level == level)
    ]
    return sorted(matches, key=lambda box: (box.char_start or 0, box.char_end or 0))


def reading_order(
    pairs: list[tuple[int, "OCRGeometryBox"]],
) -> list[tuple[int, "OCRGeometryBox"]]:
    """Reading order: char spans when every member has one (the transcript
    IS the reading order), else top-then-left by bbox.

    Lives here, beside `union_bbox`, because both the OLD store's combine
    (`artifacts.py::_edit_regions_impl`) and the NEW store's joined text
    for a combined segment need it, and a second copy of this rule is how
    two combines would start disagreeing about word order (#4924).
    """
    if all(b.char_start is not None for _, b in pairs):
        return sorted(pairs, key=lambda p: (p[1].char_start or 0, p[1].char_end or 0))
    return sorted(pairs, key=lambda p: (p[1].bbox[1], p[1].bbox[0]))


def union_bbox(boxes: list[OCRGeometryBox]) -> list[float] | None:
    """Smallest normalized rect containing every box, or ``None`` if empty."""
    if not boxes:
        return None
    left = min(box.bbox[0] for box in boxes)
    top = min(box.bbox[1] for box in boxes)
    right = max(box.bbox[0] + box.bbox[2] for box in boxes)
    bottom = max(box.bbox[1] + box.bbox[3] for box in boxes)
    return [left, top, max(right - left, 0.0), max(bottom - top, 0.0)]


def region_for_span(
    result: OCRGeometryResult,
    char_start: int,
    char_end: int,
    *,
    level: OCRGeometryLevel | None = None,
) -> SpanRegion | None:
    """Resolve a span of the artifact's text to its region on the page.

    Prefers the FINEST granularity available: word boxes give a tight region,
    line boxes a coarse one. Apple Vision and the PDF text layer disagree on
    which levels they produce, so a caller that demanded one level would work
    against one source and silently fail against the other.

    Returns ``None`` when the span cannot be placed — an unplaceable span is
    not a span at the origin.
    """
    if level is not None:
        boxes = boxes_for_span(result, char_start, char_end, level=level)
        resolved_level = level
    else:
        boxes = boxes_for_span(result, char_start, char_end, level=OCRGeometryLevel.WORD)
        resolved_level = OCRGeometryLevel.WORD
        if not boxes:
            for fallback in (
                OCRGeometryLevel.LINE,
                OCRGeometryLevel.BLOCK,
                OCRGeometryLevel.REGION,
                OCRGeometryLevel.PAGE,
            ):
                boxes = boxes_for_span(result, char_start, char_end, level=fallback)
                if boxes:
                    resolved_level = fallback
                    break
    bbox = union_bbox(boxes)
    if bbox is None:
        return None
    return SpanRegion(
        char_start=char_start,
        char_end=char_end,
        bbox=bbox,
        boxes=boxes,
        level=resolved_level,
    )


def line_spans(text: str) -> list[tuple[int, int]]:
    """Character spans of each line of ``text``, newline excluded."""
    spans: list[tuple[int, int]] = []
    cursor = 0
    for line in text.split("\n"):
        spans.append((cursor, cursor + len(line)))
        cursor += len(line) + 1
    return spans


def region_for_line(
    result: OCRGeometryResult,
    line_index: int,
    *,
    text: str | None = None,
) -> SpanRegion | None:
    """Resolve line ``line_index`` of the transcription to its page region.

    ``text`` defaults to the result's own text; pass the artifact's content
    when the artifact is the authority (post-edit, the two can differ, and the
    artifact is what the historian is reading).
    """
    spans = line_spans(text if text is not None else result.text)
    if line_index < 0 or line_index >= len(spans):
        return None
    start, end = spans[line_index]
    if end <= start:
        return None
    return region_for_span(result, start, end)


def span_at_point(
    result: OCRGeometryResult,
    x: float,
    y: float,
    *,
    level: OCRGeometryLevel | None = None,
) -> OCRGeometryBox | None:
    """The reverse direction: which box covers a normalized page point.

    Bidirectional by construction — select a region and get its text span back,
    select a span and get its region. Same records, read two ways, so the two
    directions cannot drift apart.
    """
    candidates = [
        box
        for box in result.boxes
        if (level is None or box.level == level)
        and box.bbox[0] <= x <= box.bbox[0] + box.bbox[2]
        and box.bbox[1] <= y <= box.bbox[1] + box.bbox[3]
    ]
    if not candidates:
        return None
    # Smallest containing box wins: a word inside a line is the more precise
    # answer, and both legitimately contain the point.
    return min(candidates, key=lambda box: box.bbox[2] * box.bbox[3])


def _provider_key(provider: str) -> str:
    return str(provider or "").strip().lower().replace("-", "_")


def _box_items(data: dict[str, Any]) -> list[Any]:
    for key in ("boxes", "bboxes", "regions", "words", "items"):
        value = data.get(key)
        if isinstance(value, list):
            return value
    raise ValueError("VLM OCR geometry payload must include a boxes list")


def _box_from_vlm_item(
    item: Any,
    *,
    provider: str,
    model: str | None,
    page_width: float | None,
    page_height: float | None,
    space: VLMCoordinateSpace = "normalized",
) -> OCRGeometryBox:
    if not isinstance(item, dict):
        raise ValueError("VLM OCR geometry boxes must be objects")
    raw_bbox: Any
    source_space = space
    if "bbox" in item:
        raw_bbox = item["bbox"]
    elif "bbox_2d" in item:
        raw_bbox = _xyxy_to_xywh(item["bbox_2d"])
        source_space = "pixel_xyxy" if space == "pixel" else space
    elif "box_2d" in item:
        # Gemini's own key, and its own order: [ymin, xmin, ymax, xmax].
        # Reading it as [x1, y1, x2, y2] transposes every box, which looks
        # like plausible geometry rotated onto the wrong axis.
        raw_bbox = _xyxy_to_xywh(_yxyx_to_xyxy(item["box_2d"]))
    elif {"x", "y", "width", "height"}.issubset(item):
        raw_bbox = [item["x"], item["y"], item["width"], item["height"]]
    else:
        raise ValueError("VLM OCR geometry box is missing bbox coordinates")

    width = _first_number(item, "image_width", "page_width") or page_width
    height = _first_number(item, "image_height", "page_height") or page_height
    bbox = _coerce_normalized_bbox(
        raw_bbox, page_width=width, page_height=height, space=space
    )
    return OCRGeometryBox(
        text=str(item.get("text") or item.get("label") or ""),
        bbox=bbox,
        level=OCRGeometryLevel(str(item.get("level") or "word").lower()),
        confidence=_confidence_0_1(item.get("confidence") or item.get("score")),
        page_index=_zero_based_page(item.get("page") or item.get("page_index"), already_zero_based="page_index" in item),
        provider=provider,
        model=model,
        coordinate_space=source_space if width and height else "normalized",
        # The bbox above is always normalized 0..1; this says what it was
        # normalized FROM, so a misread frame is inspectable per box.
        metadata={"parsed_from": space},
    )


def _yxyx_to_xyxy(bbox: Any) -> list[float]:
    """Gemini's [ymin, xmin, ymax, xmax] → the [x1, y1, x2, y2] we read."""
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        raise ValueError("box_2d must be [ymin, xmin, ymax, xmax]")
    ymin, xmin, ymax, xmax = [float(value) for value in bbox]
    return [xmin, ymin, xmax, ymax]


def _bbox_from_google_poly(
    poly: Any,
    *,
    page_width: float | None,
    page_height: float | None,
) -> list[float]:
    if not isinstance(poly, dict):
        raise ValueError("Google Vision annotation is missing boundingPoly")
    normalized = poly.get("normalizedVertices") or poly.get("normalized_vertices")
    if isinstance(normalized, list) and normalized:
        xs = [_float(vertex.get("x")) for vertex in normalized if isinstance(vertex, dict)]
        ys = [_float(vertex.get("y")) for vertex in normalized if isinstance(vertex, dict)]
        return _xyxy_to_xywh([min(xs), min(ys), max(xs), max(ys)])

    vertices = poly.get("vertices") or []
    if not (page_width and page_height):
        raise ValueError("Google pixel vertices require page_width and page_height")
    xs = [_float(vertex.get("x")) for vertex in vertices if isinstance(vertex, dict)]
    ys = [_float(vertex.get("y")) for vertex in vertices if isinstance(vertex, dict)]
    return _normalize_xywh(
        _xyxy_to_xywh([min(xs), min(ys), max(xs), max(ys)]),
        page_width=page_width,
        page_height=page_height,
    )


def _coerce_normalized_bbox(
    bbox: Any,
    *,
    page_width: float | None,
    page_height: float | None,
    space: VLMCoordinateSpace = "normalized",
) -> list[float]:
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        raise ValueError("bbox must be a four-item list")
    values = [float(value) for value in bbox]
    if space == "normalized_1000":
        # Gemini's grid: one frame, 1000 units wide and 1000 tall, whatever
        # the image's pixel size. Dividing by the pixel frame instead is the
        # #4372 squashed-band bug.
        return _salvage_normalized_xywh(
            _normalize_xywh(
                values,
                page_width=_GEMINI_NORMALIZED_SCALE,
                page_height=_GEMINI_NORMALIZED_SCALE,
            )
        )
    if all(0.0 <= value <= 1.0 for value in values):
        return _salvage_normalized_xywh(values)
    if page_width and page_height:
        return _salvage_normalized_xywh(
            _normalize_xywh(values, page_width=page_width, page_height=page_height)
        )
    raise ValueError("pixel bbox values require page_width and page_height")


def _salvage_normalized_xywh(values: list[float]) -> list[float]:
    """Repair the two mechanical VLM deviations without masking real noise.

    Models answer the xywh prompt in corner form often enough that rejecting
    it costs whole pages of geometry (gemini-3.1-flash-lite on Caciques Hoja
    531: every box was [x1, y1, x2, y2]). Reinterpret as corners ONLY when
    the xywh reading overflows the page and the corner reading is a valid
    box — genuinely bad geometry still fails the model validator loudly.
    Then clip sub-2% overflow (rounding, not fabrication)."""
    x, y, w, h = values
    if (x + w > 1.0 or y + h > 1.0) and w > x and h > y:
        x, y, w, h = x, y, w - x, h - y
    if x + w > 1.0 and x + w <= 1.02:
        w = 1.0 - x
    if y + h > 1.0 and y + h <= 1.02:
        h = 1.0 - y
    return [x, y, w, h]


def _normalize_xywh(
    bbox: list[float],
    *,
    page_width: float,
    page_height: float,
) -> list[float]:
    if page_width <= 0 or page_height <= 0:
        raise ValueError("page_width and page_height must be positive")
    return [
        bbox[0] / page_width,
        bbox[1] / page_height,
        bbox[2] / page_width,
        bbox[3] / page_height,
    ]


def _xyxy_to_xywh(bbox: Any) -> list[float]:
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        raise ValueError("bbox_2d must be [x1, y1, x2, y2]")
    x1, y1, x2, y2 = [float(value) for value in bbox]
    return [x1, y1, x2 - x1, y2 - y1]


def _confidence_0_1(value: Any) -> float | None:
    if value in (None, ""):
        return None
    confidence = float(value)
    if confidence > 1.0:
        confidence = confidence / 100.0
    return max(0.0, min(1.0, confidence))


def _zero_based_page(value: Any, *, already_zero_based: bool = False) -> int | None:
    if value in (None, ""):
        return None
    page = int(value)
    return page if already_zero_based else max(0, page - 1)


def _first_number(data: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        value = data.get(key)
        if value not in (None, ""):
            return float(value)
    return None


def _float(value: Any) -> float:
    return float(value or 0.0)


def _join_box_text(boxes: list[OCRGeometryBox]) -> str:
    return " ".join(box.text for box in boxes if box.text).strip()


def _join_line_or_word_text(boxes: list[OCRGeometryBox]) -> str:
    lines = [box.text for box in boxes if box.level == OCRGeometryLevel.LINE and box.text]
    return "\n".join(lines) if lines else _join_box_text(boxes)


#: How coarse a box's level is: a line nests in a region or block. A page box holds none. A word is left out: packing
#: (`source.words.packed-per-line`, `models/packed_words.py`) packs only a word with no parent, so a word in its line
#: waits on a ruling between the two designs.
_NESTING_RANK = {"region": 0, "block": 0, "line": 1}


def nested_by_containment(boxes: list[OCRGeometryBox]) -> list[OCRGeometryBox]:
    """The boxes, each naming the box it sits in (`parent_box_index`) where its producer named none (#5489: a vision
    model's lines and regions): the smallest box of a coarser level on the same page holding more than half of its
    area. A box with a parent named (Kraken's lines) keeps it, and one in no such box stays at the top;
    the boxes given are not changed. Conversion turns the index into the segment's parent (`models/segments.py`).
    ponytail: every pair is compared, fine for a page's hundreds of boxes; a page of tens of thousands needs a grid."""
    def area(b: list[float]) -> float:
        return max(b[2], 0.0) * max(b[3], 0.0)

    def shared(a: list[float], b: list[float]) -> float:
        return area([0, 0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]), min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])])

    ranked = [(i, b) for i, b in enumerate(boxes) if str(b.level) in _NESTING_RANK and len(b.bbox or []) == 4]
    parents: dict[int, int] = {}
    for index, box in ranked:
        if "parent_box_index" in box.metadata or area(box.bbox) <= 0:
            continue
        holders = [(area(other.bbox), i) for i, other in ranked
                   if _NESTING_RANK[str(other.level)] < _NESTING_RANK[str(box.level)] and other.page_index == box.page_index
                   and shared(box.bbox, other.bbox) > area(box.bbox) / 2]
        if holders:
            parents[index] = min(holders)[1]
    return [box.model_copy(update={"metadata": {**box.metadata, "parent_box_index": parents[i]}}) if i in parents else box
            for i, box in enumerate(boxes)]
