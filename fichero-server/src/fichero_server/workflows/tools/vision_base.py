"""
Vision Tools Base Module

Extends llm_base.py with vision-specific functionality.
All vision tools inherit from here.

Provides:
- VISION_INPUT_PORTS (inherits BASE + adds files)
- VISION_CONFIG_SCHEMA (inherits BASE + adds vision_mode, max_image_dimension)
- Apple Vision OCR (on-device)
- Image encoding for LLM vision
- process_vision() - shared processing for all vision tools
"""

from __future__ import annotations
from fichero_server.media import quartz_warm  # (#5745: warm() resolves Quartz names under a lock at first use)
from fichero_server.media.current_image import IMAGE_KIND, IMAGE_READ, ORIGINAL

import asyncio
import collections
import concurrent.futures
from contextvars import ContextVar
import os
import tempfile
import sys
import threading
import time
import base64
import dataclasses
from functools import lru_cache
import io
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from fichero_server.llm import LLMConfig

from fichero_server.core.failure_text import failure_text
from fichero_server.media.ocr_geometry import (
    GEOMETRY_REASON_KEY,
    OCRGeometryResult,
    OCRGeometryStatus,
    attach_char_spans,
    from_apple_vision_result,
    geometry_unavailable,
    lines_only,
    parse_vlm_geometry,
)
from fichero_server.llm.script_guard import WRONG_SCRIPT, check_script, expected_script, failure_of
from fichero_server.llm.read_guard import (
    READ_FLAG_KEY,
    check_read,
    diagnostics_of, diagnostics_words, failed_pages, finish_reason_of,
    page_line_count,
)
from fichero_server.workflows.tools.transcription_output import TranscriptionCommentaryError
from fichero_server.workflows.tools.vision_call_guards import (  # noqa: F401 -- the tests import the first two from here
    _is_call_signature_error, _is_non_retriable_provider_error, refuse_empty_image, EmptyImageRefused,
)
from fichero_server.workflows.types import PortDef, DataType

# Pre-import macOS Vision/Quartz framework symbols at module load on the
# main thread. PyObjC's bridge resolves Foundation/Quartz symbols lazily
# the first time they're accessed; doing that from a worker thread (which
# is exactly what `loop.run_in_executor(None, apple_vision_ocr, ...)`
# does for parallel transcribe runs) races and intermittently raises
# `KeyError(<symbol>)`. Module-load resolution happens once on the main
# thread before any executor task can fire.
# Every name the engine uses, under the lock, before the few below: this module's page-read threads use more
# than they (CGImageGetWidth, CGRectMake, the destination calls) and the first use must not race (#5745).
quartz_warm.warm()
try:
    from Quartz import (  # noqa: F401  (imported for side-effect)
        CGImageSourceCreateWithURL,
        CGImageSourceCreateImageAtIndex,
        CGImageSourceCopyPropertiesAtIndex,
        CGBitmapContextCreate,
        CGBitmapContextCreateImage,
        CGColorSpaceCreateDeviceRGB,
        CGContextDrawPDFPage,
        CGPDFDocumentCreateWithURL,
        CGPDFDocumentGetPage,
        CGPDFDocumentGetNumberOfPages,
        CGPDFPageGetBoxRect,
        kCGPDFCropBox,
        kCGImageAlphaPremultipliedLast,
    )
    from Foundation import NSURL  # noqa: F401
except ImportError:
    # Non-macOS host (CI, Linux dev box) — Quartz isn't available.
    # apple_vision_ocr() raises a clean error at call time.
    pass

# Import from llm_base - the parent layer
from fichero_server.llm import cloud_pages  # noqa: E402
from fichero_server.llm.failure import kind_of  # noqa: E402
from fichero_server.workflows.tools.llm_base import (  # noqa: E402
    # Port and config definitions
    BASE_INPUT_PORTS,
    BASE_CONFIG_SCHEMA,
    merge_config_schema,
    merge_ports,
    # Utilities
    LLMToolConfig,
    build_output_constraint,
    parse_output,
    build_context_section,
    build_reference_section,
    build_thinking_preamble,
    token_budget_for_thinking,
    apply_reference_matching,
    ArtifactLookupError,
    find_existing_artifact,
    save_file_artifact as save_artifact,
    save_to_file as llm_save_to_file,
)
from fichero_server.workflows.selection import segment_target_of  # noqa: E402
from fichero_server.workflows.tools._doc_lookup import (  # noqa: E402
    find_document_by_path,
    iter_document_lookup_paths,
    register_path_mapping,
    resolve_path_to_doc,
)
from fichero_server.workflows.node_context import get_current_node  # noqa: E402
from fichero_server.workflows.circuit_breaker import (  # noqa: E402
    ProviderCircuitBreaker, RUN_PAUSING_ERRORS, ProviderRateLimitedError, call_with_breaker,
)
from fichero_server.media.image_flatten import flatten_for_opaque_format  # noqa: E402
from fichero_server.execution.cancellation import WorkflowCancelled, WorkflowPaused  # noqa: E402
from fichero_server.execution.jobs import JobCancelled  # noqa: E402

logger = logging.getLogger(__name__)

#: Provenance label for regions recognised from ink by the on-device engine.
#: Distinct from ``"pdf_text_layer"``, which is READ rather than recognised —
#: for archival work the two are not equally trustworthy, so a region has to
#: record which kind of evidence produced it (#4309/#4418).
APPLE_VISION_GEOMETRY_SOURCE = "apple_vision_ocr"
#: The scope value that sends a warning to the log only: `get_activity_tracker(None)` opens the REAL app database.
NO_ACTIVITY_LOG = ""
_vision_activity_db_path: ContextVar[str | None] = ContextVar(
    "vision_activity_db_path", default=None
)


def _vision_backoff_settings() -> dict:
    """Exponential-backoff knobs for retryable provider quota errors (#2543).

    Overridable via env so an operator can tune behaviour for a huge run
    without code changes; defaults match circuit_breaker.py.
    """
    return {
        "max_retries": int(os.getenv("FICHERO_VISION_MAX_RETRIES", "4")),
        "base_delay": float(os.getenv("FICHERO_VISION_BACKOFF_BASE", "1.0")),
        "max_delay": float(os.getenv("FICHERO_VISION_BACKOFF_CAP", "30.0")),
        "jitter": float(os.getenv("FICHERO_VISION_BACKOFF_JITTER", "0.25")),
    }


def _vision_breaker_threshold() -> int:
    """Consecutive-quota-failure count that OPENS a provider's breaker (#2543)."""
    return int(os.getenv("FICHERO_VISION_BREAKER_THRESHOLD", "5"))


def _log_vision_warning(message: str, file_path: str = None):
    """Log vision processing warnings to the activity log."""
    scoped = _vision_activity_db_path.get()
    if scoped == NO_ACTIVITY_LOG:  # a caller with no library (image prep): said in the log, never in the app database
        logger.warning(f"Vision processing warning: {message}")
        return
    try:
        # Try to get activity tracker - this should work if we're in a workflow context
        from fichero_server.workflows.activity import get_activity_tracker
        from fichero_server.workflows.activity_types import ActivityType, ActivityLevel
        tracker = get_activity_tracker(scoped)
        if tracker:
            tracker.log(
                type=ActivityType.SYSTEM_WARNING,
                level=ActivityLevel.WARNING,
                message=message,
                metadata={"file_path": file_path} if file_path else {}
            )
    except Exception:
        # If activity tracker is not available, just log normally
        logger.warning(f"Vision processing warning: {message}")


# =============================================================================
# Vision-Specific Port and Config Schemas
# =============================================================================

# Vision input ports: files first, then all base ports
VISION_INPUT_PORTS = merge_ports(
    [
        PortDef(
            id="files",
            name="Files",
            port_type="input",
            data_type=DataType.FILES,
            required=True,
            description="Image files",
        ),
    ],
    BASE_INPUT_PORTS,
)

# Vision config: base config + vision-specific options
# NOTE: vision_mode is hidden by default because most vision tools only support LLM.
# Tools that support Apple Vision (like transcribe) should use custom UI to show it.
VISION_CONFIG_SCHEMA = merge_config_schema(
    BASE_CONFIG_SCHEMA,
    {
        "vision_mode": {
            "type": "string",
            "enum": ["auto", "apple", "llm", "kraken"],
            "default": "auto",
            "description": (
                "Vision engine. 'auto' picks based on the resolved "
                "provider: apple → Apple Vision OCR; anything else → "
                "LLM vision path. 'kraken' → on-device neural line "
                "segmentation (baselines/polygons, no text)."
            ),
            "x-hidden": True,  # Hidden: most tools only support LLM
        },
        "max_image_dimension": {
            "type": "integer",
            "default": 8192,
            "description": "Max image size",
            "x-group": "primary",
        },
        # #1033 — generic Transcribe reuses existing extracted text. Set
        # this for specialist image passes, or when a PDF text layer is
        # itself garbage and OCR is genuinely needed.
        "force_ocr": {
            "type": "boolean",
            "default": False,
            "description": "Force image processing instead of existing text",
            "x-group": "advanced",
        },
    },
)


# =============================================================================
# Vision Tool Configuration (extends LLMToolConfig)
# =============================================================================


@dataclass
class VisionToolConfig(LLMToolConfig):
    """Configuration for a vision tool.

    Extends LLMToolConfig with vision-specific options.
    """

    # Whether Apple Vision is supported for this tool
    supports_apple_vision: bool = False


@dataclass(slots=True)
class VisionOCRBox:
    """Normalized OCR geometry record (top-left-origin normalized bbox)."""

    text: str
    bbox: list[float]
    confidence: float | None = None
    page_index: int | None = None
    # Character span of this box's text inside the page's full OCR text —
    # the box↔text link that keeps geometry editable later (#4309).
    char_start: int | None = None
    char_end: int | None = None


@dataclass(slots=True)
class VisionOCRResult:
    """Apple Vision OCR text plus line/word geometry."""

    text: str
    line_boxes: list[VisionOCRBox]
    word_boxes: list[VisionOCRBox]


def _vision_value(obj: Any, name: str) -> Any:
    """Return an attribute value, calling it when Vision exposes a method."""
    if not hasattr(obj, name):
        return None
    value = getattr(obj, name)
    return value() if callable(value) else value


def _vision_bbox_from_rect(rect: Any) -> list[float] | None:
    """Coerce a Vision/Quartz rect into normalized [x, y, w, h].

    Vision does not always hand back a bare ``CGRect``. Per-word geometry
    arrives as a ``VNRectangleObservation`` — an object that CARRIES a rect on
    its ``boundingBox`` rather than being one — so unwrap that first (#4309).
    Without the unwrap every word box fell through to ``return None`` and was
    dropped on the floor, which is why real Apple Vision runs reported line
    boxes and ZERO word boxes while the code read as if both were captured.
    """
    if rect is None:
        return None

    # Unwrap an observation-shaped value BEFORE the structural checks: the
    # wrapper has no origin/size/x of its own, so every check below misses it.
    if not isinstance(rect, (dict, list, tuple)):
        inner = _vision_value(rect, "boundingBox")
        if inner is not None and inner is not rect:
            return _vision_bbox_from_rect(inner)

    if isinstance(rect, dict):
        if {"x", "y", "width", "height"}.issubset(rect):
            return [
                float(rect["x"]),
                float(rect["y"]),
                float(rect["width"]),
                float(rect["height"]),
            ]
        origin = rect.get("origin")
        size = rect.get("size")
        if isinstance(origin, dict) and isinstance(size, dict):
            return [
                float(origin.get("x", 0.0)),
                float(origin.get("y", 0.0)),
                float(size.get("width", 0.0)),
                float(size.get("height", 0.0)),
            ]

    if isinstance(rect, (list, tuple)) and len(rect) >= 4:
        return [float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3])]

    origin = getattr(rect, "origin", None)
    size = getattr(rect, "size", None)
    if origin is not None and size is not None:
        return [
            float(getattr(origin, "x", 0.0)),
            float(getattr(origin, "y", 0.0)),
            float(getattr(size, "width", 0.0)),
            float(getattr(size, "height", 0.0)),
        ]

    if all(hasattr(rect, attr) for attr in ("x", "y", "width", "height")):
        return [
            float(getattr(rect, "x")),
            float(getattr(rect, "y")),
            float(getattr(rect, "width")),
            float(getattr(rect, "height")),
        ]

    return None


def _vision_candidate_confidence(candidate: Any) -> float | None:
    confidence = _vision_value(candidate, "confidence")
    if confidence is None:
        return None
    try:
        return float(confidence)
    except (TypeError, ValueError):
        return None


def _vision_candidate_text(candidate: Any) -> str:
    text = _vision_value(candidate, "string")
    return text if isinstance(text, str) else ""


def _vision_candidate_bbox_for_range(candidate: Any, text_range: Any) -> Any:
    for method_name in (
        "boundingBoxForRange_error_",
        "boundingBoxForRange_",
        "boundingBoxForRange",
        "boundingBox_forRange_",
    ):
        method = getattr(candidate, method_name, None)
        if not callable(method):
            continue
        for args in ((text_range,), (text_range, None)):
            try:
                result = method(*args)
            except TypeError:
                continue
            if isinstance(result, tuple) and result:
                result = result[0]
            if result is not None:
                return result
    return None


def _utf16_range(text: str, start: int, end: int) -> tuple[int, int]:
    """Map Python code-point offsets to the UTF-16 (start, length) NSRange
    wants. Vision's candidates are NSStrings, and passing code-point offsets
    shifted every range after the first non-BMP or composed character —
    `boundingBoxForRange:` then returned nil and the word silently lost its
    box (the 2026-08-23 "~70% of words have boxes" report; the diaries are
    full of Spanish place names)."""
    u16_start = len(text[:start].encode("utf-16-le")) // 2
    u16_len = len(text[start:end].encode("utf-16-le")) // 2
    return u16_start, u16_len


def _interpolated_word_bbox(
    line_bbox: list[float], start: int, end: int, line_length: int
) -> list[float]:
    """A word box DERIVED from its line box by proportional char slicing.

    Vision returns nil from ``boundingBoxForRange:`` whenever the requested
    range crosses its internal glyph segmentation — routine on handwriting,
    where its "words" are not whitespace tokens. Dropping the word made
    coverage structurally incomplete; a proportional slice of the line's own
    measured box is coarse on a proportional face but HONEST about where the
    word sits, and it is marked by ``confidence=None`` (absent = not
    measured, #4394) so a consumer can always tell derived from measured.
    ``line_bbox`` is top-left-origin normalized, as stored."""
    x, y, w, h = line_bbox
    fraction_start = start / max(line_length, 1)
    fraction_end = end / max(line_length, 1)
    return [
        x + w * fraction_start,
        y,
        max(w * (fraction_end - fraction_start), 0.0),
        h,
    ]


def _line_coverage_gaps(
    line_boxes: list[Any],
    *,
    min_gap_factor: float = 1.6,
    max_bands: int = 6,
) -> list[tuple[float, float]]:
    """Vertical bands BETWEEN detected lines big enough to hold missed ones.

    Apple Vision routinely returns NO observation for a faint cursive line
    (2026-08-23, "Went to Condoto this morning" — transcript has it, geometry
    doesn't). A gap taller than ``min_gap_factor`` × the median detected line
    height is where such a line would live; the escalation pass re-OCRs just
    that crop, where the glyphs are proportionally larger. INTERNAL gaps
    only — page margins are usually honest emptiness. Top-origin normalized
    coordinates in and out.
    """
    heights = sorted(
        b.bbox[3] for b in line_boxes
        if getattr(b, "bbox", None) and len(b.bbox) == 4 and b.bbox[3] > 0
    )
    if len(heights) < 2:
        return []
    median_height = heights[len(heights) // 2]
    min_gap = median_height * min_gap_factor
    rows = sorted(
        (b.bbox[1], b.bbox[1] + b.bbox[3])
        for b in line_boxes
        if getattr(b, "bbox", None) and len(b.bbox) == 4
    )
    gaps: list[tuple[float, float]] = []
    cursor = rows[0][1]
    for top, bottom in rows[1:]:
        if top - cursor >= min_gap:
            # Half a line of context each side so ascenders/descenders that
            # straddle the band edge are not cut mid-glyph.
            pad = median_height / 2
            gaps.append((max(0.0, cursor - pad), min(1.0, top + pad)))
        cursor = max(cursor, bottom)
    return gaps[:max_bands]


def _normalized_probe(text: str) -> str:
    """Whitespace-collapsed, punctuation-stripped, case-folded — the same
    tolerances the diary heading matcher earned on this corpus."""
    kept = "".join(ch if ch not in ".,;:" else " " for ch in text)
    return " ".join(kept.split()).casefold()


def _unmatched_reference_bands(
    reference_text: str,
    line_boxes: list[Any],
    *,
    max_bands: int = 6,
) -> list[tuple[float, float]]:
    """Bands where the TRANSCRIPT proves a line the OCR missed.

    The gap pass only sees tall emptiness; a missed line at ordinary spacing
    ("way down." — 2026-08-23) leaves no gap. But the page already HAS a
    transcript, and a transcript line with no fuzzy match in the OCR text is
    provably missed. Its nearest transcript NEIGHBOURS that did match give
    the band: from the matched line above to the matched line below,
    regardless of how tight the spacing is. Top-origin normalized out.
    """
    boxes = [
        b for b in line_boxes
        if getattr(b, "bbox", None) and len(b.bbox) == 4 and (b.text or "").strip()
    ]
    if not boxes or not reference_text.strip():
        return []
    heights = sorted(b.bbox[3] for b in boxes if b.bbox[3] > 0)
    pad = (heights[len(heights) // 2] if heights else 0.02) / 2

    ocr_haystack = _normalized_probe("\n".join(b.text for b in boxes))

    def match_box(reference_line: str) -> Any | None:
        probe = _normalized_probe(reference_line)[:24]
        while len(probe) >= 8:
            if probe in ocr_haystack:
                for b in boxes:
                    if probe in _normalized_probe(b.text):
                        return b
                # Matched across a line join — treat as matched, unanchored.
                return None
            probe = probe[:-4]
        return "MISS"

    reference_lines = [ln for ln in reference_text.splitlines() if len(_normalized_probe(ln)) >= 8]
    anchors: list[Any] = [match_box(ln) for ln in reference_lines]

    bands: list[tuple[float, float]] = []
    for index, anchor_box in enumerate(anchors):
        if anchor_box != "MISS":
            continue
        above = next(
            (a for a in reversed(anchors[:index]) if a not in ("MISS", None)), None
        )
        below = next(
            (a for a in anchors[index + 1:] if a not in ("MISS", None)), None
        )
        if above is None or below is None:
            # No anchor on one side — the margin stays honest emptiness.
            continue
        top = above.bbox[1] + above.bbox[3]
        bottom = below.bbox[1]
        if bottom <= top:
            continue
        bands.append((max(0.0, top - pad), min(1.0, bottom + pad)))

    # Merge overlaps so adjacent misses share one crop.
    bands.sort()
    merged: list[tuple[float, float]] = []
    for band in bands:
        if merged and band[0] <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], band[1]))
        else:
            merged.append(band)
    return merged[:max_bands]


def _strip_bands(count: int = 3, overlap: float = 0.08) -> list[tuple[float, float]]:
    """Systematic overlapping horizontal strips (Daniel's smaller-chunks
    strategy, promoted from hunch to base pass 2026-08-23): every strip is
    OCR'd at ~``count``× effective glyph size, independent of any heuristic
    about where a miss might be. Overlap so a line on a boundary is whole in
    at least one strip."""
    if count < 2:
        return []
    stride = 1.0 / count
    return [
        (max(0.0, index * stride - overlap), min(1.0, (index + 1) * stride + overlap))
        for index in range(count)
    ]


def _is_duplicate_line(candidate: Any, kept: list[Any]) -> bool:
    """Same text (probe-normalized) landing at the same vertical position —
    the strip/band passes re-read lines the base pass already has, and
    without this the overlay would double-draw every one of them."""
    probe = _normalized_probe(candidate.text or "")
    if not probe:
        return True
    c_top = candidate.bbox[1]
    c_bottom = c_top + candidate.bbox[3]
    for line in kept:
        if _normalized_probe(line.text or "") != probe:
            continue
        top = line.bbox[1]
        bottom = top + line.bbox[3]
        inter = min(c_bottom, bottom) - max(c_top, top)
        if inter > 0.5 * min(candidate.bbox[3], line.bbox[3]):
            return True
    return False


def _overlaps_existing_area(candidate: Any, kept: list[Any], share: float) -> bool:
    """Whether `share` of the candidate's rect already lies under some kept line.

    `_is_duplicate_line` asks whether this is the SAME line read again, which
    it answers on text — right for a crop pass, which only ever reads places
    the page had nothing. A whole-page second opinion re-reads everything, and
    a re-reading that disagrees by one character is not the same text, so the
    text test calls it new and the page ends up with both readings of every
    line. On a dense manuscript that tripled the transcription and sent
    character error from 0.40 to 1.16 (measured 2026-09-03 against the
    paleography gold page). Area is the honest question for that pass: has
    this part of the page already been read at all?
    """
    cx, cy, cw, ch = candidate.bbox
    area = cw * ch
    if area <= 0:
        return True
    for line in kept:
        lx, ly, lw, lh = line.bbox
        wide = min(cx + cw, lx + lw) - max(cx, lx)
        tall = min(cy + ch, ly + lh) - max(cy, ly)
        if wide > 0 and tall > 0 and (wide * tall) >= share * area:
            return True
    return False


def _fold_unseen_lines(
    base: "VisionOCRResult",
    extra: "VisionOCRResult",
    *,
    only_uncovered_area: float | None = None,
) -> tuple["VisionOCRResult", int]:
    """Add the lines `extra` found that `base` does not already hold.

    ADDITIVE by construction, which is the whole safety argument for running a
    second pass over a page that already has an answer: a line `base` holds is
    dropped, never replaced, so a second opinion can only widen coverage and
    can never move a box the first pass measured. A folded-in line brings the
    word boxes inside its own char span, and the result is re-sorted into
    reading order so char-span consumers stay coherent.

    `only_uncovered_area` additionally rejects any candidate that already lies
    under an existing line by that share of its own rect. Pass it whenever the
    second pass covered the WHOLE page rather than a place the page had
    nothing: without it, a re-reading that disagrees by one character is not
    "the same text" and both readings end up in the transcription.

    Returns the merged result and how many lines were folded in; when nothing
    was, `base` comes back unchanged rather than rebuilt.
    """
    lines = list(base.line_boxes)
    words = list(base.word_boxes)
    recovered = 0
    for line in extra.line_boxes:
        if _is_duplicate_line(line, lines):
            continue
        if only_uncovered_area is not None and _overlaps_existing_area(
            line, lines, only_uncovered_area
        ):
            continue
        lines.append(line)
        start, end = line.char_start, line.char_end
        if start is not None and end is not None:
            words.extend(
                box for box in extra.word_boxes
                if box.char_start is not None and start <= box.char_start < end
            )
        recovered += 1
    if not recovered:
        return base, 0
    text, lines, words = _rebase_geometry_reading_order(lines, words)
    return VisionOCRResult(text=text, line_boxes=lines, word_boxes=words), recovered


def _rebase_geometry_reading_order(
    line_boxes: list["VisionOCRBox"],
    word_boxes: list["VisionOCRBox"],
) -> tuple[str, list["VisionOCRBox"], list["VisionOCRBox"]]:
    """Rebuild page text + char offsets from ALL lines, sorted by position.

    The escalation pass recovers lines from MID-page, so appending their text
    would scramble reading order — and every char-span consumer (entry
    matching, span→region resolution) indexes into the page text. Sort every
    line by (page, y, x), regenerate the text, and re-base each line's and
    each word's span; a word's offset within its line is preserved exactly.
    """
    def sort_key(box: "VisionOCRBox"):
        y = box.bbox[1] if box.bbox and len(box.bbox) == 4 else 0.0
        x = box.bbox[0] if box.bbox and len(box.bbox) == 4 else 0.0
        return (box.page_index or 0, round(y, 4), x)

    ordered = sorted(line_boxes, key=sort_key)
    words_by_line: dict[int, list[VisionOCRBox]] = {}
    for word in word_boxes:
        words_by_line.setdefault(id(_owning_line(word, line_boxes)), []).append(word)

    new_lines: list[VisionOCRBox] = []
    new_words: list[VisionOCRBox] = []
    pieces: list[str] = []
    cursor = 0
    for line in ordered:
        text = line.text or ""
        start = cursor
        pieces.append(text)
        old_start = line.char_start
        new_lines.append(dataclasses.replace(
            line, char_start=start, char_end=start + len(text)
        ))
        for word in words_by_line.get(id(line), []):
            if word.char_start is not None and old_start is not None:
                relative = word.char_start - old_start
                span = (word.char_end or word.char_start) - word.char_start
                new_words.append(dataclasses.replace(
                    word,
                    char_start=start + relative,
                    char_end=start + relative + span,
                ))
            else:
                new_words.append(word)
        cursor = start + len(text) + 1  # the joining newline
    return "\n".join(pieces), new_lines, new_words


def _owning_line(word: "VisionOCRBox", lines: list["VisionOCRBox"]) -> "VisionOCRBox | None":
    """The line this word belongs to: by char span, disambiguated by position.

    Span first, because the interpolated fallback derives word rects FROM line
    rects and a purely geometric test would be circular.

    But spans alone are not unique on an escalated page. A line recovered from
    a CROP carries the crop's own offsets — its first line starts at 0, exactly
    like the page's first line — so several lines can contain the same
    `char_start`, and taking the first match assigned escalated words to
    whatever line happened to be earlier in the list. Rebasing then moved those
    words' spans relative to the wrong line, and every char-span consumer (span
    → region resolution, entry matching, clicking a word in the transcript)
    inherited the error. Measured 2026-09-03 on a test page: three word
    boxes at opposite ends of the page all claiming `char_start` 0.

    When the span is ambiguous, vertical position settles it — and for a word
    derived from its own line's rect that is not circular, it is agreement.
    """
    if word.char_start is None:
        return None
    candidates = [
        line for line in lines
        if line.char_start is not None and line.char_end is not None
        and line.char_start <= word.char_start < line.char_end
    ]
    if len(candidates) <= 1:
        return candidates[0] if candidates else None
    if not word.bbox or len(word.bbox) != 4:
        return candidates[0]
    center = word.bbox[1] + word.bbox[3] / 2

    def _distance(line: "VisionOCRBox") -> float:
        if not line.bbox or len(line.bbox) != 4:
            return float("inf")
        top, height = line.bbox[1], line.bbox[3]
        if top <= center <= top + height:
            return 0.0
        return min(abs(center - top), abs(center - (top + height)))

    return min(candidates, key=_distance)


def _vision_text_range(start: int, length: int) -> Any:
    try:
        from Foundation import NSMakeRange

        return NSMakeRange(start, length)
    except Exception:
        return (start, length)


def _vision_flip_bbox_to_top_left(bbox: list[float]) -> list[float]:
    """Convert a Vision normalized bbox (bottom-left origin) to top-left origin.

    Vision's `boundingBox` uses Quartz image space (y grows upward). The shared
    OCR geometry contract — and every other provider parser in
    ``media/ocr_geometry.py`` — uses top-left-origin image/W3C space, so flip
    at this boundary: ``y_top = 1 - y_bottom - height``. Values are clamped to
    0..1 so a float-epsilon overhang never fails the contract validator.
    """
    x, y, w, h = bbox
    flipped_y = 1.0 - y - h
    clamp = lambda v: max(0.0, min(1.0, v))  # noqa: E731 — tiny local helper
    x, flipped_y = clamp(x), clamp(flipped_y)
    return [x, flipped_y, min(w, 1.0 - x), min(h, 1.0 - flipped_y)]


def _vision_word_boxes(
    candidate: Any,
    text: str,
    *,
    page_index: int | None = None,
    char_offset: int | None = None,
    line_bbox: list[float] | None = None,
) -> list[VisionOCRBox]:
    """Build per-word geometry from a recognized text candidate.

    ``char_offset`` is the line's starting offset inside the page's full OCR
    text; word spans are recorded relative to that full text (#4309).
    ``line_bbox`` (top-left-origin, as stored) feeds the interpolated
    fallback when Vision cannot map a range — see ``_interpolated_word_bbox``.
    """
    boxes: list[VisionOCRBox] = []
    confidence = _vision_candidate_confidence(candidate)
    for match in re.finditer(r"\S+", text):
        u16_start, u16_len = _utf16_range(text, match.start(), match.end())
        bbox = _vision_candidate_bbox_for_range(
            candidate,
            _vision_text_range(u16_start, u16_len),
        )
        bbox_list = _vision_bbox_from_rect(bbox)
        if bbox_list is not None:
            word_bbox = _vision_flip_bbox_to_top_left(bbox_list)
            word_confidence = confidence
        elif line_bbox is not None:
            word_bbox = _interpolated_word_bbox(
                line_bbox, match.start(), match.end(), len(text)
            )
            # Absent, not zero (#4394): this box was DERIVED, not measured.
            word_confidence = None
        else:
            continue
        boxes.append(
            VisionOCRBox(
                text=match.group(0),
                bbox=word_bbox,
                confidence=word_confidence,
                page_index=page_index,
                char_start=(
                    char_offset + match.start() if char_offset is not None else None
                ),
                char_end=(
                    char_offset + match.end() if char_offset is not None else None
                ),
            )
        )
    return boxes


def _snap_word_boxes_to_ink(
    image_path: str,
    word_boxes: list["VisionOCRBox"],
    *,
    max_trim: float = 0.35,
    pad_frac: float = 0.06,
    work_width: int = 2400,
) -> int:
    """Tighten word boxes to their INK, in place; returns how many moved.

    C2 (Daniel, 2026-08-24): Apple's per-character-range interpolation is
    approximate on connected cursive — at 1:1 the box edges cut into glyphs
    or slide over the neighbouring word, while printed text is pixel-tight.
    The ink itself is the ground truth: within each box, threshold the
    grayscale crop against its local stats and shrink every edge inward to
    the ink extents plus a small pad.

    TIGHTEN ONLY, bounded: an edge moves inward at most ``max_trim`` of the
    box's dimension, and a box whose crop shows no ink is left untouched —
    a snap must never move a box onto a lie. Ruled-line ghosts and paper
    stain read lighter than pencil/ink, so the local threshold ignores them.
    """
    if not word_boxes:
        return 0
    try:
        from PIL import Image
        import numpy as np

        with Image.open(image_path) as raw:
            img = raw.convert("L")
            if img.width > work_width:
                scale = work_width / img.width
                img = img.resize((work_width, max(1, int(img.height * scale))))
            page = np.asarray(img, dtype=np.float32)
    except Exception:
        return 0

    height, width = page.shape
    moved = 0
    for box in word_boxes:
        bbox = getattr(box, "bbox", None)
        if not bbox or len(bbox) != 4:
            continue
        x, y, w, h = bbox
        left, top = int(x * width), int(y * height)
        right, bottom = int((x + w) * width), int((y + h) * height)
        if right - left < 4 or bottom - top < 4:
            continue
        crop = page[max(0, top):min(height, bottom), max(0, left):min(width, right)]
        if crop.size == 0:
            continue
        # Local threshold: ink is well below the crop's own paper tone.
        threshold = float(crop.mean()) - 0.9 * float(crop.std())
        ink = crop < threshold
        if not ink.any():
            continue
        cols = ink.any(axis=0).nonzero()[0]
        rows = ink.any(axis=1).nonzero()[0]
        pad_x = max(1, int(crop.shape[1] * pad_frac))
        pad_y = max(1, int(crop.shape[0] * pad_frac))
        trim_cap_x = int(crop.shape[1] * max_trim)
        trim_cap_y = int(crop.shape[0] * max_trim)
        new_left = max(0, min(int(cols[0]) - pad_x, trim_cap_x))
        new_right = crop.shape[1] - max(0, min(crop.shape[1] - 1 - int(cols[-1]) - pad_x, trim_cap_x))
        new_top = max(0, min(int(rows[0]) - pad_y, trim_cap_y))
        new_bottom = crop.shape[0] - max(0, min(crop.shape[0] - 1 - int(rows[-1]) - pad_y, trim_cap_y))
        if new_left == 0 and new_top == 0 and new_right == crop.shape[1] and new_bottom == crop.shape[0]:
            continue
        box.bbox = [
            (left + new_left) / width,
            (top + new_top) / height,
            (new_right - new_left) / width,
            (new_bottom - new_top) / height,
        ]
        moved += 1
    return moved


def _long_run_mask(mask: "Any", length: int, axis: int) -> "Any":
    """Pixels belonging to a straight run of >= ``length`` set pixels.

    Ruled ledger lines, column dividers and scan borders are exactly such
    runs; handwriting and print are not. Doubling shift-AND finds run STARTS
    in O(log length) passes, then a reverse OR spreads membership back over
    the whole run — numpy only, no OpenCV/scipy dependency.
    """
    import numpy as np

    def _shift(arr, offset):
        out = np.zeros_like(arr)
        if offset == 0:
            return arr.copy()
        if axis == 1:
            out[:, :-offset] = arr[:, offset:]
        else:
            out[:-offset, :] = arr[offset:, :]
        return out

    starts = mask.copy()
    covered = 1
    while covered < length:
        step = min(covered, length - covered)
        starts &= _shift(starts, step)
        covered += step

    members = starts.copy()
    covered = 1
    while covered < length:
        step = min(covered, length - covered)
        back = np.zeros_like(members)
        if axis == 1:
            back[:, step:] = members[:, :-step]
        else:
            back[step:, :] = members[:-step, :]
        members |= back
        covered += step
    return members & mask


def _uncovered_ink_rects(
    image_path: str,
    word_boxes: list["VisionOCRBox"],
    *,
    work_width: int = 1200,
    grid: int = 8,
    max_rects: int = 8,
    pad_frac: float = 0.015,
) -> list[tuple[float, float, float, float]]:
    """Normalized page rects [x, y, w, h] holding TEXT ink no word box covers.

    The sparse-area review pass (Daniel, 2026-09-02): Apple Vision misses
    whole faint-pencil lines and dense small print that a page-scale pass
    cannot resolve, and the strip escalation only re-reads full-width bands.
    The ink itself says where the misses are. This measures ink the way the
    ink-snap does (darker than the LOCAL background, so paper grain and
    stains stay out), subtracts ruled lines/borders (long straight runs) and
    dark backdrop regions, masks everything already inside a word box, and
    groups what remains onto a coarse grid merged into at most ``max_rects``
    crop rectangles.

    Frame: rects are fractions of THIS image's own pixels — the same frame
    the word boxes are normalized against — so a caller can crop and re-OCR
    and map results straight back. PIL + numpy only; any failure returns []
    (the pass is an improvement, never a new way to fail the page).
    """
    if not os.path.exists(image_path or ""):
        return []
    try:
        from PIL import Image, ImageFilter
        import numpy as np

        with Image.open(image_path) as raw:
            img = raw.convert("L")
            if img.width > work_width:
                scale = work_width / img.width
                img = img.resize((work_width, max(1, int(img.height * scale))))
            background = img.filter(ImageFilter.MedianFilter(15))
            page = np.asarray(img, dtype=np.int16)
            bg = np.asarray(background, dtype=np.int16)
            blurred = np.asarray(img.filter(ImageFilter.BoxBlur(30)), dtype=np.int16)
    except Exception:
        return []

    height, width = page.shape
    ink = (bg - page) > 40
    # Ruled lines / borders: long straight runs are page furniture, not text.
    ink &= ~_long_run_mask(ink, max(40, width // 10), axis=1)
    ink &= ~_long_run_mask(ink, max(40, height // 10), axis=0)
    # Dark REGIONS (bindings, black scanner backdrop): dark even when blurred.
    ink &= blurred > 100
    # Scan-edge junk: ignore a thin border margin.
    margin_x, margin_y = int(width * 0.015), int(height * 0.015)
    if margin_x and margin_y:
        border = np.zeros_like(ink)
        border[margin_y:-margin_y, margin_x:-margin_x] = True
        ink &= border

    for box in word_boxes:
        bbox = getattr(box, "bbox", None)
        if not bbox or len(bbox) != 4:
            continue
        x, y, w, h = bbox
        ink[int(y * height):int((y + h) * height) + 1,
            int(x * width):int((x + w) * width) + 1] = False

    if not ink.any():
        return []

    # Grid pooling: which coarse cells still hold enough leftover ink to be
    # worth a re-read. Threshold ~ a short word at this resolution.
    cell_h, cell_w = height // grid, width // grid
    if cell_h < 8 or cell_w < 8:
        return []
    min_cell_ink = max(120, (width * height) // 12_000)
    cells = np.zeros((grid, grid), dtype=bool)
    for row in range(grid):
        for col in range(grid):
            cell = ink[row * cell_h:(row + 1) * cell_h, col * cell_w:(col + 1) * cell_w]
            cells[row, col] = int(cell.sum()) >= min_cell_ink
    if not cells.any():
        return []

    # Merge marked cells into rectangles: greedy row-major growth — extend
    # right across marked neighbours, then down while the whole row span is
    # marked. Bounded and deterministic; at worst one rect per marked cell.
    # Growth is CAPPED at 3x3 cells: the whole point of the re-read is that
    # a crop shows Vision the glyphs several times larger, and a rect that
    # swallows the page re-reads it at page scale — the pass that already
    # missed (measured: uncapped, the dense-print sample merged into one
    # near-page rect and recovered half of what capped crops recover).
    max_span = 3
    rects: list[tuple[float, float, float, float]] = []
    remaining = cells.copy()
    for row in range(grid):
        for col in range(grid):
            if not remaining[row, col]:
                continue
            col_end = col
            while (
                col_end + 1 < grid
                and col_end + 1 - col < max_span
                and remaining[row, col_end + 1]
            ):
                col_end += 1
            row_end = row
            while (
                row_end + 1 < grid
                and row_end + 1 - row < max_span
                and remaining[row_end + 1, col:col_end + 1].all()
            ):
                row_end += 1
            remaining[row:row_end + 1, col:col_end + 1] = False
            x0 = max(0.0, col / grid - pad_frac)
            y0 = max(0.0, row / grid - pad_frac)
            x1 = min(1.0, (col_end + 1) / grid + pad_frac)
            y1 = min(1.0, (row_end + 1) / grid + pad_frac)
            ink_px = int(ink[row * cell_h:(row_end + 1) * cell_h,
                             col * cell_w:(col_end + 1) * cell_w].sum())
            rects.append((x0, y0, x1 - x0, y1 - y0, ink_px))  # type: ignore[arg-type]

    rects.sort(key=lambda r: -r[4])  # type: ignore[misc]
    return [(x, y, w, h) for x, y, w, h, _ in rects[:max_rects]]  # type: ignore[misc]


def _vision_geometry_from_results(
    results: list[Any],
    *,
    page_index: int | None = None,
) -> VisionOCRResult:
    """Convert Vision observations into typed text + geometry records."""
    line_boxes: list[VisionOCRBox] = []
    word_boxes: list[VisionOCRBox] = []
    text_lines: list[str] = []
    # Running char offset into "\n".join(text_lines) — the page text that the
    # transcription artifact stores — so every box carries its text span.
    char_cursor = 0

    for observation in results:
        candidates = observation.topCandidates_(1) if hasattr(observation, "topCandidates_") else []
        candidate = candidates[0] if candidates else None
        line_text = _vision_candidate_text(candidate) if candidate else ""
        line_bbox = _vision_bbox_from_rect(_vision_value(observation, "boundingBox"))
        confidence = _vision_candidate_confidence(candidate)
        line_offset = char_cursor if line_text else None

        if line_bbox is not None:
            line_boxes.append(
                VisionOCRBox(
                    text=line_text,
                    bbox=_vision_flip_bbox_to_top_left(line_bbox),
                    confidence=confidence,
                    page_index=page_index,
                    char_start=line_offset,
                    char_end=(
                        line_offset + len(line_text)
                        if line_offset is not None
                        else None
                    ),
                )
            )

        if line_text:
            text_lines.append(line_text)
            if candidate is not None:
                word_boxes.extend(
                    _vision_word_boxes(
                        candidate,
                        line_text,
                        page_index=page_index,
                        char_offset=line_offset,
                        line_bbox=(
                            _vision_flip_bbox_to_top_left(line_bbox)
                            if line_bbox is not None
                            else None
                        ),
                    )
                )
            char_cursor += len(line_text) + 1  # +1 for the joining "\n"

    return VisionOCRResult(
        text="\n".join(text_lines),
        line_boxes=line_boxes,
        word_boxes=word_boxes,
    )


# =============================================================================
# Apple Vision OCR (macOS native)
# =============================================================================


def _draw_pdf_page(page, dpi: int):
    """Draw one CGPDFPage at ``dpi`` on white and return the CGImage.

    The page is drawn as a viewer shows it: its CropBox, turned by its own /Rotate. The bitmap is the displayed
    size (width and height swapped for a quarter turn), and the drawing transform Quartz returns for the CropBox
    carries the offset and the rotation; a bare scale clipped or shifted an offset CropBox and left a rotated page
    unrotated (#8268). Returns None when the bitmap cannot be made."""
    from Quartz import (  # noqa: PLC0415
        CGBitmapContextCreate,
        CGBitmapContextCreateImage,
        CGColorSpaceCreateWithName,
        CGContextConcatCTM,
        CGContextDrawPDFPage,
        CGContextFillRect,
        CGContextSetRGBFillColor,
        CGPDFPageGetBoxRect,
        CGPDFPageGetDrawingTransform,
        CGPDFPageGetRotationAngle,
        CGRectMake,
        kCGColorSpaceGenericRGB,
        kCGImageAlphaPremultipliedLast,
        kCGPDFCropBox,
    )

    box = CGPDFPageGetBoxRect(page, kCGPDFCropBox)
    scale = dpi / 72.0
    turned = CGPDFPageGetRotationAngle(page) % 180 == 90
    width = max(1, int((box.size.height if turned else box.size.width) * scale))
    height = max(1, int((box.size.width if turned else box.size.height) * scale))
    ctx = CGBitmapContextCreate(
        None, width, height, 8, width * 4, CGColorSpaceCreateWithName(kCGColorSpaceGenericRGB),
        kCGImageAlphaPremultipliedLast,
    )
    if not ctx:
        return None
    CGContextSetRGBFillColor(ctx, 1.0, 1.0, 1.0, 1.0)
    rect = CGRectMake(0, 0, width, height)
    CGContextFillRect(ctx, rect)
    CGContextConcatCTM(ctx, CGPDFPageGetDrawingTransform(page, kCGPDFCropBox, rect, 0, False))
    CGContextDrawPDFPage(ctx, page)
    return CGBitmapContextCreateImage(ctx)


def _render_pdf_page_to_cgimage(pdf_path: str, page_index: int = 0, dpi: int = 300):
    """Render a PDF page to a CGImage at the given DPI.

    CGImageSource cannot create CGImages from PDFs directly — PDFs are vector
    documents that must be rendered to a bitmap first.
    """
    from Quartz import (
        CGPDFDocumentCreateWithURL,
        CGPDFDocumentGetPage,
        CGPDFDocumentGetNumberOfPages,
    )
    from Foundation import NSURL

    url = NSURL.fileURLWithPath_(pdf_path)
    pdf_doc = CGPDFDocumentCreateWithURL(url)
    if not pdf_doc:
        raise ValueError(f"Could not open PDF: {pdf_path}")

    # PDF pages are 1-indexed; use C function (CGPDFDocumentRef is opaque)
    page = CGPDFDocumentGetPage(pdf_doc, page_index + 1)
    if not page:
        raise ValueError(f"PDF page {page_index + 1} not found in: {pdf_path}")

    cg_image = _draw_pdf_page(page, dpi)
    if not cg_image:
        raise ValueError(f"Failed to render PDF page to image: {pdf_path}")

    return cg_image, CGPDFDocumentGetNumberOfPages(pdf_doc)


# Maximum image dimension (longest side) handed to Apple Vision. Larger
# images consume disproportionate memory + time without improving OCR
# accuracy beyond this resolution. (#796)
_VISION_MAX_DIMENSION = 4096

# The recognition revision run as a SECOND DETECTOR after the newest one has
# read the page. Newest reads best; older localizes text the newest never
# reports (measured 2026-09-03 — see `_escalate_second_detector`). Skipped
# when this OS does not offer it.
_VISION_SECOND_DETECTOR_REVISION = 1

# How much of a second-detector line must be NEW page for it to be kept: a
# candidate already covered by this share of its own rect is a re-reading of
# text the page has, not a discovery. Whole-page second opinions need an area
# test, not just the text test the crop passes use.
_VISION_SECOND_DETECTOR_MIN_NEW_AREA = 0.30

# Floor for a return_boxes reply: the transcription, again as one box per
# line, plus JSON scaffolding — and any thinking the node asked for shares
# the same budget. Kept as an explicit floor rather than relying on the
# LLMConfig default so a hand-set node max_tokens cannot re-truncate boxes.
_BOXES_MIN_MAX_TOKENS = 8192


def _normalize_for_vision(
    image_path: str, force: bool = False,
) -> tuple[str, str | None]:
    """Pre-process an image for Apple Vision: convert to PNG via Pillow if
    it's a TIF (CoreGraphics' TIF support varies by codec — some multi-page
    or exotic-compression TIFs return nil from CGImageSourceCreateWithURL,
    which can fail on EAP1740_*.tif). Also downscale if
    longer side exceeds _VISION_MAX_DIMENSION. Pass ``force=True`` to
    always round-trip through PNG — used as a retry path when CoreGraphics
    fails on a JPEG that Pillow opens fine (CMYK, progressive, exotic
    EXIF/ICC).

    Returns (path_to_use, temp_path_to_delete). temp_path_to_delete is None
    when no conversion happened — caller should always pass it through to a
    cleanup step. (#796)
    """
    lower = image_path.lower()
    needs_format_convert = lower.endswith((".tif", ".tiff"))
    needs_resize = False

    try:
        from PIL import Image, ImageOps
        with Image.open(image_path) as img:
            # EXIF-orient BEFORE OCR (2026-08-12 bbox repro): the display
            # path (db/storage.py) exif-transposes, so geometry computed on
            # the RAW pixels of a camera scan lands rotated 90° over the
            # displayed page — text at the top, boxes down the right edge.
            needs_orient = (img.getexif().get(0x0112, 1) or 1) != 1
            longest = max(img.width, img.height)
            needs_resize = longest > _VISION_MAX_DIMENSION
            if (
                not needs_format_convert
                and not needs_resize
                and not needs_orient
                and not force
            ):
                return (image_path, None)

            converted = ImageOps.exif_transpose(img) or img
            if needs_resize:
                ratio = _VISION_MAX_DIMENSION / longest
                new_size = (
                    int(converted.width * ratio),
                    int(converted.height * ratio),
                )
                converted = converted.resize(new_size, Image.LANCZOS)
                logger.info(
                    f"Apple Vision: downscaled {img.width}x{img.height} "
                    f"-> {new_size[0]}x{new_size[1]}"
                )
            # PNG round-trip via Pillow normalises any source format Pillow
            # can read into something CoreGraphics reliably opens.
            if converted.mode not in ("RGB", "RGBA", "L"):
                converted = converted.convert("RGB")
            tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            tmp.close()
            converted.save(tmp.name, format="PNG")
            return (tmp.name, tmp.name)
    except Exception as exc:
        logger.warning(
            f"Apple Vision: Pillow normalize failed for {image_path} ({exc}); "
            "falling back to original"
        )
        return (image_path, None)


def _try_pdf_text_layer(
    pdf_path: str,
    min_chars_per_page: int = 20,
) -> list[str] | None:
    """Extract per-page text from a PDF's embedded text layer.

    Returns a list of page texts when the PDF has a usable text layer,
    or None when extraction fails / produces empty / degenerate output
    (sign that the PDF is scanned + needs OCR).

    Per-page threshold: a page is considered to have a usable layer
    when its extracted text has at least `min_chars_per_page` non-space
    characters. We require every page to clear the bar — a single
    empty page in a born-digital PDF (chapter break, blank verso) is
    fine but a single page of text in an otherwise-scanned PDF means
    we should still run OCR over the whole thing for consistency.

    (#957 — born-digital PDFs were being run through Apple Vision OCR
    unnecessarily, costing ~1.5s/page and producing noisier output
    than the embedded text would.)
    """
    from fichero_server.media.pdf_render import PdfPages, PdfRenderError  # noqa: PLC0415

    try:
        doc = PdfPages(pdf_path)
    except PdfRenderError as exc:
        logger.warning("PDF text layer: %s", exc)
        return None

    try:
        per_page: list[str] = []
        for page_index in range(doc.count):
            try:
                text = doc.text(page_index)
            except Exception:
                text = ""
            per_page.append(text)
    finally:
        doc.close()

    # Every non-empty page should clear the threshold. A page with NO
    # text (blank verso) is fine — we just skip the threshold check
    # for it. But if EVERY page returns empty, the PDF is scanned.
    non_empty = [t for t in per_page if t.strip()]
    if not non_empty:
        return None
    if any(
        t.strip() and len(t.replace(" ", "").replace("\n", "")) < min_chars_per_page
        for t in per_page
    ):
        # At least one page has too-short text → mixed PDF (some pages
        # text, some scanned). Bail to OCR for uniformity.
        return None
    return per_page


@lru_cache(maxsize=8)
def _try_pdf_text_layer_cached(pdf_path: str) -> tuple[str, ...] | None:
    """Per-PDF cache over :func:`_try_pdf_text_layer` for page fan-out.

    The exact twin of :func:`_pdf_text_layer_geometry_cached`, and it exists
    for the exact reason that one gives: "a per-page fan-out calls into the
    same parent PDF once per page; without this the word extraction would be
    re-run O(N) times per document."

    That reasoning was written, and then applied to the geometry variant only.
    The TEXT variant kept being called straight from `_process_file` — once per
    page child — and each call opens the document and extracts
    text from EVERY page. Seven pages meant seven opens and forty-nine page
    extractions, on the one path a loose image never touches, before a single
    character reached the caller.

    Returns a tuple so the cache cannot hand two callers the same mutable list.
    """
    result = _try_pdf_text_layer(pdf_path)
    return tuple(result) if result is not None else None


@lru_cache(maxsize=8)
def _pdf_text_layer_geometry_cached(
    pdf_path: str,
) -> tuple[OCRGeometryResult | None, ...] | None:
    """Per-PDF cache over :func:`_pdf_text_layer_geometry` for page fan-out.

    A per-page fan-out calls into the same parent PDF once per page; without
    this the word extraction would be re-run O(N) times per document.
    """
    result = _pdf_text_layer_geometry(pdf_path)
    return tuple(result) if result is not None else None


def _pdf_text_layer_geometry(pdf_path: str) -> list[OCRGeometryResult | None] | None:
    """Per-page word geometry from a born-digital PDF's text layer (#4309).

    The text layer localizes every word (``PdfPages.words``, pypdfium2), so the
    boxes are captured on the SAME pass that supplies the text — never
    re-derived later. Returns one entry per page (``None`` for pages without
    extractable words), or ``None`` when the PDF cannot be opened; callers
    degrade to text-only.
    """
    from fichero_server.media.pdf_render import PdfPages, PdfRenderError  # noqa: PLC0415

    try:
        doc = PdfPages(pdf_path)
    except PdfRenderError as exc:
        logger.warning("PDF text-layer geometry: %s", exc)
        return None

    from fichero_server.media.ocr_geometry import (  # noqa: PLC0415
        OCRGeometryBox,
        OCRGeometryLevel,
        pdf_rect_to_display,
    )

    def _clamp(value: float) -> float:
        return max(0.0, min(1.0, value))

    results: list[OCRGeometryResult | None] = []
    try:
        for page_index in range(doc.count):
            try:
                # The page's size and every render are the ROTATED view; the
                # word rects below are UNROTATED page space. Mixing them puts
                # every box ninety degrees out on a /Rotate page.
                width, height = doc.size(page_index)
                rotation = doc.rotation(page_index)
                page_text = doc.text(page_index)
                words = doc.words(page_index)
            except Exception as page_exc:
                logger.warning(
                    "PDF text-layer geometry: page %d of %s failed: %s",
                    page_index,
                    Path(pdf_path).name,
                    page_exc,
                )
                results.append(None)
                continue
            if width <= 0 or height <= 0 or not words:
                results.append(None)
                continue
            boxes: list[OCRGeometryBox] = []
            span_cursor = 0
            for word in words:
                try:
                    x0, y0, x1, y1 = pdf_rect_to_display(
                        rotation, width, height, *(float(v) for v in word[:4])
                    )
                    token = str(word[4])
                except (IndexError, TypeError, ValueError):
                    continue
                if not token:
                    continue
                x = _clamp(x0 / width)
                y = _clamp(y0 / height)
                w = _clamp(x1 / width) - x
                h = _clamp(y1 / height) - y
                if w < 0 or h < 0:
                    continue
                # Best-effort span link into the page's own text (#4309):
                # words come back in reading order, so a forward find keeps
                # box↔text segments paired without re-tokenizing the layer.
                char_start = page_text.find(token, span_cursor)
                char_end = char_start + len(token) if char_start >= 0 else None
                if char_start >= 0:
                    span_cursor = char_end
                boxes.append(
                    OCRGeometryBox(
                        text=token,
                        bbox=[x, y, w, h],
                        level=OCRGeometryLevel.WORD,
                        page_index=page_index,
                        char_start=char_start if char_start >= 0 else None,
                        char_end=char_end,
                        provider="pymupdf",
                        model="pdf-text-layer",
                    )
                )
            if not boxes:
                results.append(None)
                continue
            results.append(
                OCRGeometryResult(
                    text=page_text,
                    provider="pymupdf",
                    model="pdf-text-layer",
                    boxes=boxes,
                    metadata={"format": "pymupdf_words"},
                )
            )
    finally:
        doc.close()
    return results


def apple_vision_ocr(image_path: str, language: str = "en") -> str:
    """Extract text from image or PDF using macOS Vision framework.

    Uses VNRecognizeTextRequest for on-device OCR. For PDFs, renders each
    page to a bitmap first since CGImageSource can't create CGImages from PDFs.
    For TIFs and oversized images, normalizes via Pillow first (#796).
    """
    return apple_vision_ocr_with_geometry(image_path, language).text


#: The dataless-file flag macOS sets on an iCloud placeholder.
_SF_DATALESS = 0x40000000


def assert_source_readable(path: str) -> None:
    """Refuse a source file we cannot actually read, and say why.

    Four checks, in the order that a file fails them. They were written for the
    Apple Vision path and lived only there — which put them on the FREE, local
    route while the paid cloud route had none of them. That asymmetry was
    exactly backwards, and it produced a beta report of two symptoms with one
    cause: "Showing thumbnail — original unavailable", and a transcription that
    took forty-five minutes.

    A dataless iCloud file does not fail when opened. It BLOCKS while macOS
    materializes it from the network — no timeout, no progress, no message, and
    (until 29538e0c7) on the event loop. An unbounded silent download is not a
    read; it is a hang wearing a read's clothes. Better to refuse it by name.

    The same lesson as last night's import stall (4ce243dbc), on a path that
    had not learned it: `exists()` is not readability.

    Raises:
        ValueError: naming the file and the reason, for the caller to surface.
    """
    if not str(path).strip():
        # #5019: an unresolved page image, not a missing file; never classify a path nobody supplied.
        raise ValueError("No image path was supplied for this page; the engine could not resolve its source file.")
    if not os.path.exists(path):
        raise ValueError(f"File not found: {path}")
    if not os.access(path, os.R_OK):
        raise ValueError(f"File not readable: {path}")

    try:
        stat_info = os.stat(path)
    except OSError:
        # An unstattable path is the filesystem's problem, not ours to
        # diagnose; the open below will fail with something specific.
        return

    evicted = (hasattr(stat_info, "st_flags") and stat_info.st_flags & _SF_DATALESS) or (
        stat_info.st_blocks == 0 and stat_info.st_size > 0)
    if evicted:
        # The run's source already tried to bring it down, bounded (#5669): say what happened to it, in words.
        from fichero_server.importers.dataless import NOT_FETCHED

        said = NOT_FETCHED.get(str(path))
        raise ValueError(said or f"{os.path.basename(path)} is in iCloud and not downloaded to this Mac: {path}")


def apple_vision_ocr_with_geometry(
    image_path: str,
    language: str = "en",
    reference_text: str | None = None,
) -> VisionOCRResult:
    """Extract text and normalized Apple Vision geometry from image or PDF.

    This is the geometry-preserving helper API. The existing `apple_vision_ocr()`
    wrapper keeps returning plain text for compatibility. The next safe
    integration seam is `process_vision()`, which still consumes text-only
    results and can later attach `line_boxes` / `word_boxes` to the transcription
    artifact or records payload once that schema is ready.
    """
    cleanup_path: str | None = None
    try:
        from Quartz import (
            CGImageSourceCreateWithURL,
            CGImageSourceCreateImageAtIndex,
            CGImageSourceCopyPropertiesAtIndex,
        )
        from Foundation import NSURL

        assert_source_readable(image_path)

        is_pdf = image_path.lower().endswith(".pdf")

        if is_pdf:
            # Render all PDF pages and OCR each one
            all_lines = []
            all_line_boxes: list[VisionOCRBox] = []
            all_word_boxes: list[VisionOCRBox] = []
            first_image, num_pages = _render_pdf_page_to_cgimage(image_path, 0)
            logger.info(f"PDF has {num_pages} pages, OCR-ing all pages")

            for page_idx in range(num_pages):
                if page_idx == 0:
                    cg_image = first_image
                else:
                    cg_image, _ = _render_pdf_page_to_cgimage(image_path, page_idx)

                page_geometry = _vision_ocr_cgimage_with_geometry(
                    cg_image,
                    language,
                    page_index=page_idx,
                )
                if page_geometry.text:
                    if num_pages > 1:
                        all_lines.append(f"--- Page {page_idx + 1} ---")
                    all_lines.append(page_geometry.text)
                all_line_boxes.extend(page_geometry.line_boxes)
                all_word_boxes.extend(page_geometry.word_boxes)

            return VisionOCRResult(
                text="\n\n".join(all_lines),
                line_boxes=all_line_boxes,
                word_boxes=all_word_boxes,
            )
        else:
            # Standard image path — ALWAYS Pillow-normalize first so
            # CoreGraphics gets a clean bounded PNG. JPEGs with CMYK,
            # progressive encoding, weird ICC/EXIF, or unusual chroma
            # subsampling intermittently fail CGImageSourceCreateWithURL
            # even though Pillow opens them fine. The Pillow round-trip
            # is ~50ms vs ~5-10s for OCR, so the cost is negligible. (#796)
            effective_path, cleanup_path = _normalize_for_vision(
                image_path, force=True,
            )

            url = NSURL.fileURLWithPath_(effective_path)
            image_source = CGImageSourceCreateWithURL(url, None)
            if not image_source:
                file_size = os.path.getsize(effective_path)
                raise ValueError(
                    f"CG could not open Pillow-normalized image "
                    f"(size: {file_size} bytes): {effective_path} "
                    f"(original: {image_path})"
                )

            props = CGImageSourceCopyPropertiesAtIndex(image_source, 0, None)
            if props:
                logger.debug(
                    f"Image: {props.get('PixelWidth', '?')}x"
                    f"{props.get('PixelHeight', '?')}"
                )

            cg_image = CGImageSourceCreateImageAtIndex(image_source, 0, None)
            if not cg_image:
                raise ValueError(
                    f"CGImage creation failed on Pillow-normalized image: "
                    f"{effective_path}"
                )

            return _vision_ocr_cgimage_with_geometry(
                cg_image, language, reference_text=reference_text,
                # The normalized flat-image path: the ink-snap re-reads these
                # exact pixels to tighten cursive word boxes (C2).
                source_path=effective_path,
            )

    except ImportError as e:
        msg = f"Apple Vision not available: {e}"
        logger.error(msg)
        _log_vision_warning(msg)
        raise ValueError("Apple Vision OCR requires macOS with Vision framework")
    except Exception as e:
        msg = f"Apple Vision OCR failed: {e}"
        logger.error(msg)
        _log_vision_warning(msg, image_path)
        raise
    finally:
        if cleanup_path:
            try:
                os.remove(cleanup_path)
            except OSError:
                pass


def _vision_ocr_cgimage(cg_image, language: str = "en") -> str:
    return _vision_ocr_cgimage_with_geometry(cg_image, language).text


def _vision_ocr_cgimage_with_geometry(
    cg_image,
    language: str = "en",
    *,
    page_index: int | None = None,
    reference_text: str | None = None,
    source_path: str | None = None,
) -> VisionOCRResult:
    """Run Vision OCR on a CGImage and return the recognized text.

    Retries with .Fast recognition level if Accurate returns empty, to handle
    degraded scans (low contrast, unusual layout, title pages) (#834).

    The recognition locale is validated here rather than mapped here (#4497):
    this used to carry its own five-entry `lang_map` — a second, smaller copy
    of `normalize_vision_language` — whose `.get(language, language)` fallback
    handed anything it did not know straight to Vision. Vision stores an
    unknown locale on the request without complaint and then ignores it while
    recognizing, so `"Spanish"` produced exactly the bytes `"en"` produced.
    """
    import Vision

    lang = validate_vision_language(language)

    def _extract_text(request, recognition_level_name: str) -> VisionOCRResult | None:
        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(
            cg_image, None
        )  # pylint: disable=no-member
        success = handler.performRequests_error_([request], None)

        if not success:
            raise ValueError("Vision request failed")

        results = request.results()
        if not results:
            from Quartz import CGImageGetHeight, CGImageGetWidth  # noqa: PLC0415

            img_width = CGImageGetWidth(cg_image)
            img_height = CGImageGetHeight(cg_image)
            msg = (f"Vision OCR returned empty at {recognition_level_name} "
                   f"({img_width}x{img_height} pixels, lang={language})")
            logger.warning(msg)
            _log_vision_warning(msg)
            return None

        geometry = _vision_geometry_from_results(results, page_index=page_index)
        return geometry if geometry.text else None

    def _escalate_gaps(base: VisionOCRResult) -> VisionOCRResult:
        """Re-OCR the vertical bands Vision returned nothing for.

        The band crop makes the glyphs proportionally larger — the same
        pass that missed a faint cursive line at page scale routinely reads
        it at band scale (Daniel's smaller-chunks hunch, applied only where
        a line is provably missing). Recovered boxes are MEASURED (Vision
        measured them, just on a crop); everything is re-sorted into reading
        order so char-span consumers stay coherent.
        """
        from Quartz import (  # noqa: PLC0415
            CGImageCreateWithImageInRect,
            CGImageGetHeight,
            CGImageGetWidth,
            CGRectMake,
        )
        gaps = _line_coverage_gaps(base.line_boxes)
        # Transcript-anchored bands catch what the gap heuristic cannot: a
        # missed line at ORDINARY spacing, provable because the page's
        # existing transcript names it (2026-08-23, "way down.").
        if reference_text:
            gaps = gaps + _unmatched_reference_bands(reference_text, base.line_boxes)
            deduped: list[tuple[float, float]] = []
            for band in sorted(gaps):
                if deduped and band[0] <= deduped[-1][1]:
                    deduped[-1] = (deduped[-1][0], max(deduped[-1][1], band[1]))
                else:
                    deduped.append(band)
            gaps = deduped
        # The systematic strips run regardless — coverage first, heuristics
        # (tall gaps, transcript anchors) on top for the targeted retries.
        gaps = gaps + _strip_bands()
        merged_bands: list[tuple[float, float]] = []
        for band in sorted(gaps):
            if merged_bands and band[0] <= merged_bands[-1][1]:
                merged_bands[-1] = (merged_bands[-1][0], max(merged_bands[-1][1], band[1]))
            else:
                merged_bands.append(band)
        gaps = merged_bands
        if not gaps:
            return base
        width = CGImageGetWidth(cg_image)
        height = CGImageGetHeight(cg_image)
        lines = list(base.line_boxes)
        words = list(base.word_boxes)
        recovered = 0
        for band_top, band_bottom in gaps:
            band_height = band_bottom - band_top
            if band_height <= 0:
                continue
            crop = CGImageCreateWithImageInRect(
                cg_image,
                CGRectMake(0, band_top * height, width, band_height * height),
            )
            if crop is None:
                continue
            request = Vision.VNRecognizeTextRequest.alloc().init()  # pylint: disable=no-member
            request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)  # pylint: disable=no-member
            set_vision_languages(request, lang)
            handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(crop, None)
            success, _error = handler.performRequests_error_([request], None)
            results = request.results() if success else None
            if not results:
                continue
            band = _vision_geometry_from_results(results, page_index=page_index)
            for box in band.line_boxes + band.word_boxes:
                x, y, w, h = box.bbox
                box.bbox = [x, band_top + y * band_height, w, h * band_height]
            # Char offsets from the band run are provisional — the rebase
            # below regenerates every span from the merged reading order.
            # DEDUPE against what the page pass (and earlier bands) already
            # hold: strips re-read everything, and a duplicate line would
            # double-draw and double-count in every span consumer.
            for line in band.line_boxes:
                if _is_duplicate_line(line, lines):
                    continue
                # The text test above only catches a band re-reading a line
                # IDENTICALLY. The systematic strips cover the whole page, so
                # on a dense hand they re-read lines the page already has and
                # disagree by a character or two — not "the same text", so
                # both readings landed in the transcription. Measured
                # 2026-09-03: the paleography gold page intermittently scored
                # 0.88 character error against a 0.40 baseline, and the
                # doubled text was the cause. A band may only contribute where
                # the page has not been read.
                if _overlaps_existing_area(
                    line, lines, _VISION_SECOND_DETECTOR_MIN_NEW_AREA
                ):
                    continue
                lines.append(line)
                start, end = line.char_start, line.char_end
                if start is not None and end is not None:
                    words.extend(
                        w2 for w2 in band.word_boxes
                        if w2.char_start is not None and start <= w2.char_start < end
                    )
                recovered += 1
        if recovered == 0:
            return base
        logger.info(
            "Gap escalation recovered %d line(s) across %d band(s)",
            recovered, len(gaps),
        )
        text, lines, words = _rebase_geometry_reading_order(lines, words)
        return VisionOCRResult(text=text, line_boxes=lines, word_boxes=words)

    def _escalate_second_detector(base: VisionOCRResult) -> VisionOCRResult:
        """Read the whole page again with an OLDER recognition revision and
        keep only the lines this run had not already found.

        Revision 3 is the newest text recognizer the OS exposes, and the lab
        had assumed newest meant best. Measured on six test pages
        (2026-09-03) that is
        true of the reading and false of the DETECTING: revision 1 localizes
        text revision 3 never reports, most dramatically on dense small print
        — a 1923 printed calendar went 0.54 → 0.79 text-ink coverage through
        the full ladder — and never localized less on any sample. Every
        recovered box is one Vision measured; none landed off the ink.

        So the newer revision stays the reader and the older one is only a
        second detector: `_is_duplicate_line` drops everything the page
        already holds, which makes the pass additive by construction. Costs
        0.1–0.4s per page.
        """
        if _VISION_SECOND_DETECTOR_REVISION not in _supported_text_revisions():
            return base
        request = Vision.VNRecognizeTextRequest.alloc().init()  # pylint: disable=no-member
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)  # pylint: disable=no-member
        request.setRevision_(_VISION_SECOND_DETECTOR_REVISION)
        set_vision_languages(request, lang)
        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(
            cg_image, None
        )
        try:
            success, _error = handler.performRequests_error_([request], None)
        except Exception as exc:  # a second opinion must never fail the page
            logger.warning("Second-detector pass failed: %s", exc)
            return base
        results = request.results() if success else None
        if not results:
            return base
        second = _vision_geometry_from_results(results, page_index=page_index)
        merged, recovered = _fold_unseen_lines(
            base, second, only_uncovered_area=_VISION_SECOND_DETECTOR_MIN_NEW_AREA
        )
        if recovered:
            logger.info(
                "Second-detector (revision %d) recovered %d line(s)",
                _VISION_SECOND_DETECTOR_REVISION, recovered,
            )
        return merged

    def _escalate_ink_residue(base: VisionOCRResult) -> VisionOCRResult:
        """Re-OCR the RECTS still holding ink no word box covers.

        The band escalation reads full-width strips; this pass is 2-D and
        ink-driven (Daniel, 2026-09-02): a faint pencil line mid-page, a
        margin figure, or a table of small print leaves ink the page pass
        never boxed, and a crop at region scale makes those glyphs several
        times larger to Vision. Measured on diary pages: text-ink
        coverage 0.26→0.69 on dense small print, 0.75→0.85 on a page with
        missed pencil lines, no page worse. Needs source_path — the flat image the
        boxes are fractions of — so PDF-page runs skip it, like the snap.
        """
        if not source_path:
            return base
        from Quartz import (  # noqa: PLC0415
            CGImageCreateWithImageInRect,
            CGImageGetHeight,
            CGImageGetWidth,
            CGRectMake,
        )
        rects = _uncovered_ink_rects(source_path, base.word_boxes)
        if not rects:
            return base
        width = CGImageGetWidth(cg_image)
        height = CGImageGetHeight(cg_image)
        lines = list(base.line_boxes)
        words = list(base.word_boxes)
        recovered = 0
        for rect_x, rect_y, rect_w, rect_h in rects:
            if rect_w <= 0 or rect_h <= 0:
                continue
            crop = CGImageCreateWithImageInRect(
                cg_image,
                CGRectMake(
                    rect_x * width, rect_y * height,
                    rect_w * width, rect_h * height,
                ),
            )
            if crop is None:
                continue
            request = Vision.VNRecognizeTextRequest.alloc().init()  # pylint: disable=no-member
            request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)  # pylint: disable=no-member
            set_vision_languages(request, lang)
            handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(crop, None)
            success, _error = handler.performRequests_error_([request], None)
            results = request.results() if success else None
            if not results:
                continue
            region = _vision_geometry_from_results(results, page_index=page_index)
            # Crop frame → page frame: the crop's fractions scale by the
            # rect's own size and shift by its origin (BBox rule: the frame
            # math names its frames).
            for box in region.line_boxes + region.word_boxes:
                x, y, w, h = box.bbox
                box.bbox = [
                    rect_x + x * rect_w,
                    rect_y + y * rect_h,
                    w * rect_w,
                    h * rect_h,
                ]
            for line in region.line_boxes:
                if _is_duplicate_line(line, lines):
                    continue
                lines.append(line)
                start, end = line.char_start, line.char_end
                if start is not None and end is not None:
                    words.extend(
                        w2 for w2 in region.word_boxes
                        if w2.char_start is not None and start <= w2.char_start < end
                    )
                recovered += 1
        if recovered == 0:
            return base
        logger.info(
            "Ink-residue escalation recovered %d line(s) across %d region(s)",
            recovered, len(rects),
        )
        text, lines, words = _rebase_geometry_reading_order(lines, words)
        return VisionOCRResult(text=text, line_boxes=lines, word_boxes=words)

    # Try Accurate first
    request = Vision.VNRecognizeTextRequest.alloc().init()  # pylint: disable=no-member
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)  # pylint: disable=no-member
    set_vision_languages(request, lang)

    geometry = _extract_text(request, "Accurate")
    if geometry is not None:
        escalated = _escalate_second_detector(
            _escalate_ink_residue(_escalate_gaps(geometry))
        )
        snapped = _snap_word_boxes_to_ink(source_path, escalated.word_boxes) if source_path else 0
        if snapped:
            logger.info("Ink-snap tightened %d word boxes", snapped)
        return escalated

    # Retry with Fast if Accurate returned empty
    logger.info("Retrying with Fast recognition level")
    request = Vision.VNRecognizeTextRequest.alloc().init()  # pylint: disable=no-member
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelFast)  # pylint: disable=no-member
    set_vision_languages(request, lang)

    geometry = _extract_text(request, "Fast")
    if geometry is not None:
        escalated = _escalate_second_detector(
            _escalate_ink_residue(_escalate_gaps(geometry))
        )
        snapped = _snap_word_boxes_to_ink(source_path, escalated.word_boxes) if source_path else 0
        if snapped:
            logger.info("Ink-snap tightened %d word boxes", snapped)
        return escalated

    # Both attempts returned empty
    msg = f"Vision OCR returned empty even at Fast level (lang={language})"
    logger.error(msg)
    _log_vision_warning(msg)
    return VisionOCRResult(text="", line_boxes=[], word_boxes=[])


#: Apple Vision calls in flight at once, across the whole engine, at most. One per fanned-out file (104
#: at once on a notebook folder) deadlocked Apple's text recogniser: four threads stuck in
#: VNRecognizeTextRequest, 0% CPU, and the run "running" forever (#5392). This is the bound for
#: correctness; memory can lower it (`apple_vision_reads_at_once`).
APPLE_VISION_CONCURRENCY = 2
#: What a second Apple Vision page read beside the first must find free: the per-read margin the local
#: models use (`local_inference._MLX_LOAD_MARGIN_BYTES`, 1 GB). A choice, not a measurement; the run's
#: peak memory is how it is re-measured.
APPLE_VISION_EXTRA_READ_BYTES = 1 * 1024**3
#: How often a page waiting for the gate looks at memory again.
_APPLE_VISION_LOOK_AGAIN_SECONDS = 0.25


class AppleVisionTimeout(RuntimeError):
    """A page's Apple Vision call did not return in time; that page fails, the run goes on."""


#: Calls that timed out and still sit inside Apple's recogniser (it cannot be interrupted) before a new call is refused at once.
#: Each such call is a thread and its memory for as long as Apple holds it; a few are a bad moment, many are a wedged recogniser.
APPLE_VISION_STUCK_CEILING = 4


class AppleVisionStuck(AppleVisionTimeout):
    """Too many earlier calls are still inside Apple's recogniser, which cannot be interrupted: this call was refused at once, not
    after its own deadline (`compute.apple-vision.bounded-and-deadlined`, #5392). A timeout, so its handlers catch it."""


def _apple_vision_deadline() -> float:
    try:
        return max(30.0, float(os.environ.get("FICHERO_APPLE_VISION_TIMEOUT", "300")))
    except ValueError:
        return 300.0


def _apple_vision_memory_short() -> str | None:
    """THE memory check (`throttle.memory_short`, #5537), asked for one more Apple Vision page."""
    from fichero_server.execution.throttle import memory_short

    return memory_short(need_bytes=APPLE_VISION_EXTRA_READ_BYTES, what="a second Apple Vision page")


def apple_vision_reads_at_once() -> int:
    """How many Apple Vision pages may read at once now: the smaller of the bound for correctness
    (`APPLE_VISION_CONCURRENCY`, #5392) and what memory allows (#5537) -- one at a time when memory is
    short or pressure is critical. Never below one: a single page always reads. An unreadable reading
    is no reason to hold back (the rule `memory_short` keeps)."""
    try:
        short = _apple_vision_memory_short()
    except Exception:  # noqa: BLE001 -- a reading must never stop a page
        short = None
    if short:
        return 1
    from fichero_server.workflows.tools.apple_vision_worker import in_process

    return APPLE_VISION_CONCURRENCY if in_process() else 1  # the worker child takes one call at a time


class _AppleVisionCall:
    """One Apple Vision page call, as the gate follows it."""

    def __init__(self) -> None:
        self.abandoned = threading.Event()  # the caller no longer wants it: a call not yet started never starts
        self.running = False  # holds a slot, inside the recogniser
        self.returned = False
        self.counted = False  # timed out while inside: its slot was freed and it is counted in `stuck`


class _AppleVisionGate:
    """The engine-wide gate every Apple Vision call passes (#5392): no more than
    `apple_vision_reads_at_once()` in flight, asked again while a page waits, so a page that would be
    the second waits while memory is short. A page abandoned before its turn never starts.

    A call that times out while inside the recogniser cannot be stopped, but it no longer holds a slot: `give_up` frees it at
    once and counts the call in `stuck` until it returns (if it ever does). While `stuck` is at the ceiling a new call is refused
    at once with `AppleVisionStuck`."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self.in_flight = 0
        self.stuck = 0

    def refuse_if_wedged(self) -> None:
        if self.stuck >= APPLE_VISION_STUCK_CEILING:
            raise AppleVisionStuck(
                f"Apple Vision is stuck: {self.stuck} earlier calls did not return in time and still sit inside Apple's text "
                "recogniser, which cannot be interrupted. This call was not sent. Restart the engine to clear it."
            )

    def acquire(self, timeout: float, call: _AppleVisionCall) -> bool:
        end = time.monotonic() + timeout
        with self._cond:
            while self.in_flight >= 1 and self.in_flight >= apple_vision_reads_at_once():
                left = end - time.monotonic()
                if left <= 0 or call.abandoned.is_set():
                    return False
                self._cond.wait(min(left, _APPLE_VISION_LOOK_AGAIN_SECONDS))
            if call.abandoned.is_set():
                return False
            self.in_flight += 1
            call.running = True
            return True

    def release(self, call: _AppleVisionCall) -> None:
        with self._cond:
            call.returned = True
            if call.counted:
                self.stuck -= 1  # it came back after all; its slot was freed when it timed out
            else:
                self.in_flight -= 1
            self._cond.notify_all()

    def give_up(self, call: _AppleVisionCall) -> None:
        """The caller no longer waits for this call: it timed out, was cancelled (a run's Stop) or came back. The call is marked
        abandoned UNDER THE LOCK, so a slot cannot be handed to it in between. One inside the recogniser frees its slot and is
        counted as stuck; one that never started, or already came back, holds nothing (a no-op)."""
        with self._cond:
            call.abandoned.set()
            if call.running and not call.returned and not call.counted:
                call.counted = True
                self.in_flight -= 1
                self.stuck += 1
            self._cond.notify_all()  # a page waiting for a slot may take it now


_APPLE_VISION_GATE = _AppleVisionGate()


def _apple_vision_timeout(deadline: float, recycled: bool = False) -> AppleVisionTimeout:
    if recycled:  # the child that held the call was killed: nothing is left stuck, and nobody has to restart anything (#5392)
        return AppleVisionTimeout(
            f"Apple Vision did not finish this page within {deadline:.0f} s, so its worker was stopped; "
            "a new one starts for the next page and this page can be read again"
        )
    return AppleVisionTimeout(
        f"Apple Vision did not finish this page within {deadline:.0f} s "
        f"(at most {APPLE_VISION_CONCURRENCY} pages read at once, one when memory is tight); "
        "the page was skipped"
    )


def _run_apple_vision_call(fn, args, deadline: float):
    """One call, in the Vision worker process (`apple_vision_worker`, #5392): a call that does not return kills the worker
    and fails its page in words. On a thread in the engine when FICHERO_APPLE_VISION_IN_PROCESS=1 (tests, bare tools) or for a
    function a child cannot look up by name."""
    from fichero_server.workflows.tools import apple_vision_worker as worker

    ref = None if worker.in_process() else worker.reference(fn)
    if ref is None:
        return fn(*args)
    try:
        return worker.WORKER.call(ref, args, deadline * 0.9)  # a little under the caller's deadline, so this one fires first
    except worker.WorkerTimeout as exc:
        raise _apple_vision_timeout(deadline, recycled=True) from exc
    except worker.WorkerBusy as exc:  # nothing was killed: this page only waited too long behind another
        raise AppleVisionTimeout(
            f"Apple Vision was still busy with an earlier page after {deadline:.0f} s, so this page was skipped; it can be read again"
        ) from exc
    except worker.WorkerFailure as exc:
        raise AppleVisionTimeout(str(exc)) from exc


def _start_apple_vision_page(fn, args, deadline: float):
    """Start one Apple Vision call on its own daemon thread, behind the gate; returns its future and
    the call the gate follows. A daemon thread, not the event loop's executor: a call stuck in
    Apple's recogniser cannot be interrupted, and an executor thread would hold the engine's exit.
    Raises `AppleVisionStuck` at once while too many abandoned calls are still inside the recogniser."""
    _APPLE_VISION_GATE.refuse_if_wedged()
    future: concurrent.futures.Future = concurrent.futures.Future()
    call = _AppleVisionCall()

    def run() -> None:
        if not future.set_running_or_notify_cancel():
            return
        try:
            if not _APPLE_VISION_GATE.acquire(deadline, call):
                future.set_exception(_apple_vision_timeout(deadline))
                return
            try:
                result = None if call.abandoned.is_set() else _run_apple_vision_call(fn, args, deadline)
            finally:
                _APPLE_VISION_GATE.release(call)
            future.set_result(result)
        except BaseException as exc:  # noqa: BLE001 -- handed to the caller's thread
            future.set_exception(exc)

    threading.Thread(target=run, name="apple-vision-page", daemon=True).start()
    return future, call


async def _apple_vision_call(fn, *args):
    """Run one Apple Vision page call through the engine-wide gate, with a deadline that covers
    waiting for the gate too. A call stuck in Apple's recogniser cannot be interrupted, so it is
    abandoned: its slot is freed, this page raises AppleVisionTimeout by name and the run continues (#5392)."""
    deadline = _apple_vision_deadline()
    future, call = _start_apple_vision_page(fn, args, deadline)
    try:
        return await asyncio.wait_for(asyncio.wrap_future(future), timeout=deadline)
    except asyncio.TimeoutError as exc:
        raise _apple_vision_timeout(deadline) from exc
    finally:
        _APPLE_VISION_GATE.give_up(call)  # timed out, cancelled (the run's Stop) or done: a call not started never starts


def _apple_vision_call_sync(fn, *args):
    """`_apple_vision_call` for a caller off the event loop (economy HTR, the page splitter's own
    detection): the same gate and the same deadline."""
    deadline = _apple_vision_deadline()
    future, call = _start_apple_vision_page(fn, args, deadline)
    try:
        return future.result(timeout=deadline)
    except concurrent.futures.TimeoutError as exc:
        raise _apple_vision_timeout(deadline) from exc
    finally:
        _APPLE_VISION_GATE.give_up(call)


async def apple_vision_ocr_async(image_path: str, language: str = "en") -> str:
    """Async wrapper for Apple Vision OCR."""
    return await _apple_vision_call(apple_vision_ocr, image_path, language)


#: Serializes whole-document rasterization. See the note at its use site in
#: `_pdf_page_to_data_uri`: `lru_cache` deduplicates RESULTS, never concurrent
#: COMPUTATION, and this render is now reached from several worker threads at
#: once.
_PDF_RENDER_LOCK = threading.Lock()


@lru_cache(maxsize=4)
def _batch_render_pdf_pages_to_cgimages(pdf_path: str, dpi: int = 300):
    """Open a PDF document ONCE and render all pages to CGImages. (#2247)

    Returns (cgimages, num_pages). Individual page entries may be None if a
    page failed to render; callers should handle those gracefully.

    Compared to calling _render_pdf_page_to_cgimage per page, this avoids
    O(N) CGPDFDocumentCreateWithURL calls for an N-page document.
    """
    from Quartz import CGPDFDocumentCreateWithURL, CGPDFDocumentGetNumberOfPages, CGPDFDocumentGetPage  # noqa: PLC0415
    from Foundation import NSURL  # noqa: PLC0415

    url = NSURL.fileURLWithPath_(pdf_path)
    pdf_doc = CGPDFDocumentCreateWithURL(url)
    if not pdf_doc:
        raise ValueError(f"Could not open PDF: {pdf_path}")

    num_pages = CGPDFDocumentGetNumberOfPages(pdf_doc)
    cg_images = []

    for page_index in range(num_pages):
        page = CGPDFDocumentGetPage(pdf_doc, page_index + 1)
        if not page:
            cg_images.append(None)
            continue
        cg_images.append(_draw_pdf_page(page, dpi) or None)

    # ponytail: small LRU for same-PDF fan-out; explicit render cache if
    # cross-run PDF reuse ever matters.
    return tuple(cg_images), num_pages


def _apple_ocr_pdf_pages_geometry(
    pdf_path: str, language: str = "en"
) -> list[VisionOCRResult]:
    """OCR a PDF page by page, returning text + geometry per page (0-indexed).

    Used to propagate per-page content to page child documents after
    transcribing a PDF at the file level. Geometry is captured on this first
    pass so it is never re-derived later (#4309).

    Opens the PDF document exactly once via _batch_render_pdf_pages_to_cgimages
    to avoid O(N) parses for an N-page document. (#2247)
    """
    empty = lambda: VisionOCRResult(text="", line_boxes=[], word_boxes=[])  # noqa: E731
    try:
        cg_images, num_pages = _batch_render_pdf_pages_to_cgimages(pdf_path)
    except Exception as e:
        logger.error(f"PDF page OCR failed: {e}")
        return []

    pages: list[VisionOCRResult] = []
    for page_idx, cg_image in enumerate(cg_images):
        try:
            if cg_image is None:
                pages.append(empty())
                continue
            pages.append(
                _vision_ocr_cgimage_with_geometry(
                    cg_image, language, page_index=page_idx
                )
            )
        except Exception as e:
            msg = f"Page {page_idx} OCR failed: {e}"
            logger.warning(msg)
            _log_vision_warning(msg)
            pages.append(empty())
    return pages


def _apple_ocr_pdf_pages(pdf_path: str, language: str = "en") -> list[str]:
    """Text-only wrapper over :func:`_apple_ocr_pdf_pages_geometry`."""
    return [page.text for page in _apple_ocr_pdf_pages_geometry(pdf_path, language)]


def _apple_ocr_pdf_page_geometry(
    pdf_path: str, page_index: int, language: str = "en"
) -> VisionOCRResult:
    """OCR one PDF page by zero-based page index, keeping geometry (#4309)."""
    try:
        cg_images, _ = _batch_render_pdf_pages_to_cgimages(pdf_path)
        cg_image = cg_images[page_index]
        if cg_image is None:
            raise ValueError(f"PDF page {page_index + 1} not found in: {pdf_path}")
        return _vision_ocr_cgimage_with_geometry(
            cg_image, language, page_index=page_index
        )
    except Exception as e:
        msg = f"Page {page_index + 1} OCR failed: {e}"
        logger.warning(msg)
        _log_vision_warning(msg)
        return VisionOCRResult(text="", line_boxes=[], word_boxes=[])


def _apple_ocr_pdf_page(pdf_path: str, page_index: int, language: str = "en") -> str:
    """Text-only wrapper over :func:`_apple_ocr_pdf_page_geometry`."""
    return _apple_ocr_pdf_page_geometry(pdf_path, page_index, language).text


async def apple_vision_ocr_pages_async(pdf_path: str, language: str = "en") -> list[str]:
    """Async per-page OCR for PDFs. Returns list[str] (one entry per page)."""
    return await _apple_vision_call(_apple_ocr_pdf_pages, pdf_path, language)


async def apple_vision_ocr_pages_geometry_async(
    pdf_path: str, language: str = "en"
) -> list[VisionOCRResult]:
    """Async per-page OCR for PDFs, keeping geometry (#4309)."""
    return await _apple_vision_call(_apple_ocr_pdf_pages_geometry, pdf_path, language)


async def apple_vision_ocr_pdf_page_async(
    pdf_path: str,
    page_index: int,
    language: str = "en",
) -> str:
    """Async OCR for one PDF page by zero-based page index."""
    return await _apple_vision_call(
        _apple_ocr_pdf_page,
        pdf_path,
        page_index,
        language,
    )


async def apple_vision_ocr_pdf_page_geometry_async(
    pdf_path: str,
    page_index: int,
    language: str = "en",
) -> VisionOCRResult:
    """Async OCR for one PDF page, keeping geometry (#4309)."""
    return await _apple_vision_call(
        _apple_ocr_pdf_page_geometry,
        pdf_path,
        page_index,
        language,
    )


async def apple_vision_ocr_with_geometry_async(
    image_path: str, language: str = "en", reference_text: str | None = None
) -> VisionOCRResult:
    """Async wrapper for Apple Vision OCR that keeps geometry (#4309)."""
    return await _apple_vision_call(
        apple_vision_ocr_with_geometry, image_path, language, reference_text
    )


def _apple_geometry_result(result: VisionOCRResult) -> OCRGeometryResult | None:
    """Map a Vision OCR result into the shared geometry contract.

    When Vision localized nothing, record ``produced_nothing`` rather than
    ``None``. Vision CAN localize, so a boxless page is a fact about the page,
    not about the engine — and ``None`` would have said "geometry was never
    attempted", which is a different and weaker claim (#4309).

    ``source`` names the KIND of evidence, not just the engine: a region read
    off a PDF text layer and a region recognised from ink carry different
    trustworthiness, and for archival work the provenance of a region is as
    material as the region.
    """
    if not (result.line_boxes or result.word_boxes):
        return geometry_unavailable(
            status=OCRGeometryStatus.PRODUCED_NOTHING,
            provider="apple_vision",
            model="VNRecognizeTextRequest",
            reason="Apple Vision recognised no text on this page",
            text=result.text or "",
            source=APPLE_VISION_GEOMETRY_SOURCE,
        )
    return from_apple_vision_result(result, source=APPLE_VISION_GEOMETRY_SOURCE)


def _llm_geometry_unavailable(
    llm_config: LLMConfig,
    *,
    return_boxes: bool,
    reason: str | None = None,
) -> OCRGeometryResult:
    """Record why an LLM vision pass produced no geometry (#4309).

    Most vision LLMs do not localize the text they read, so asking them for
    boxes is not an option that was skipped — it is a capability they lack.
    Writing ``None`` made "this model cannot point at the page" and "nobody
    looked" indistinguishable, and left the preview with an empty overlay that
    reads as "nothing was recognised here". Say which it is.
    """
    provider = getattr(llm_config, "provider", None) or "unknown"
    model = getattr(llm_config, "model", None) or "unknown"
    if reason is not None:
        # An explicit reason still has to carry the right STATUS. A provider
        # that cannot localise text is NOT_SUPPORTED however the reason was
        # phrased; only a capable provider that simply did not run geometry
        # this pass is NOT_RUN. Flattening both to NOT_RUN told the reader
        # "nobody looked" about a model that could never have looked.
        status = (
            OCRGeometryStatus.NOT_RUN
            if _supports_return_boxes(llm_config)
            else OCRGeometryStatus.NOT_SUPPORTED
        )
        detail = reason
    elif _supports_return_boxes(llm_config):
        status = OCRGeometryStatus.NOT_RUN
        detail = (
            f"{provider}/{model} can return text geometry, but return_boxes "
            "was not enabled for this run"
        )
    else:
        status = OCRGeometryStatus.NOT_SUPPORTED
        detail = f"{provider}/{model} does not localize the text it reads"
    return geometry_unavailable(
        status=status,
        provider=provider,
        model=model,
        reason=detail,
    )


#: Words that mean "no language stated" (the language policy's `unknown`, a node's `auto`, ISO's `und`).
VISION_DETECTS_LANGUAGE = frozenset({"auto", "unknown", "und"})


def set_vision_languages(request, locale: str) -> None:
    """Point a Vision text request at `locale`; for 'auto' (none stated) let Vision detect the language itself."""
    if locale == "auto":
        request.setAutomaticallyDetectsLanguage_(True)
    else:
        request.setRecognitionLanguages_([locale])


def normalize_vision_language(language: str | None) -> str:
    """Normalize legacy language hints to the locale strings Apple expects."""
    raw = (language or "").strip()
    if not raw:
        return "en-US"
    if raw.lower() in VISION_DETECTS_LANGUAGE:  # not a language: Vision works it out (never the literal 'auto')
        return "auto"

    normalized = raw.replace("_", "-")
    lowered = normalized.lower()
    # The language policy (#2092) speaks canonical language NAMES — that is what
    # lang_detect returns and what prompts read naturally. Apple Vision needs a
    # locale. Without this the resolver's "Spanish" reached the recognition
    # request as the literal string "spanish", which Vision does not know, so a
    # correctly-resolved Spanish page would OCR worse than before the policy
    # existed. Names and locales meet here, once.
    language_names = {
        "english": "en-US",
        "spanish": "es-ES",
        "castilian": "es-ES",
        "español": "es-ES",
        "french": "fr-FR",
        "german": "de-DE",
        "italian": "it-IT",
        "portuguese": "pt-BR",
    }
    if lowered in language_names:
        return language_names[lowered]

    legacy_aliases = {
        "en": "en-US",
        "es": "es-ES",
        "fr": "fr-FR",
        "de": "de-DE",
        "it": "it-IT",
        "pt": "pt-BR",
        "ja": "ja-JP",
        "ko": "ko-KR",
    }
    if lowered in legacy_aliases:
        return legacy_aliases[lowered]

    if "-" in normalized:
        base, suffix = normalized.split("-", 1)
        if len(suffix) == 2:
            return f"{base.lower()}-{suffix.upper()}"
        return f"{base.lower()}-{suffix}"

    return lowered


def warm_supported_locales() -> None:
    """Load the Vision bundle and ask it, in the caller's thread (the engine does this at startup, off the loop)."""
    if sys.platform != "darwin":
        return  # Vision is macOS-only: nothing to warm and nothing to say
    from fichero_server import startup_warnings

    try:
        _supported_vision_locales()
    except Exception as exc:  # noqa: BLE001 -- the locales are asked again on first use
        logger.warning("vision locale warm-up skipped: %s", exc)
        startup_warnings.note("vision-locales-warm-up", type(exc).__name__)  # health says which kind; the text is logged above (#4420)


def supported_locales_are_known() -> bool:
    """Whether `_supported_vision_locales` has been answered, so reading it again costs nothing."""
    return _locales_asked is not None


#: The locales Vision answered with, once it answered with some (an empty or failed answer is never kept: it would make
#: `validate_vision_language` pass any string through for the whole session).
_locales_asked: frozenset[str] | None = None


def _supported_vision_locales() -> frozenset[str]:
    """The recognition locales THIS machine's Vision text recognizer accepts.

    Asked until it answers, then kept for the process: the answer is a property of the installed macOS, not of the
    page being read. A failed or empty answer is asked again next time, never cached (Fable review #17).
    """
    global _locales_asked
    if _locales_asked is None:
        asked = _ask_vision_locales()
        if asked:
            _locales_asked = asked
        return asked
    return _locales_asked


def _ask_vision_locales() -> frozenset[str]:
    try:
        import Vision  # noqa: PLC0415

        request = Vision.VNRecognizeTextRequest.alloc().init()  # pylint: disable=no-member
        request.setRecognitionLevel_(  # pylint: disable=no-member
            Vision.VNRequestTextRecognitionLevelAccurate
        )
        supported, error = request.supportedRecognitionLanguagesAndReturnError_(None)
    except Exception as exc:  # pragma: no cover - depends on the OS build
        logger.error("Could not enumerate Vision recognition locales: %s", exc)
        return frozenset()
    if error is not None or not supported:
        logger.error("Vision reported no supported recognition locales: %r", error)
        return frozenset()
    return frozenset(str(locale) for locale in supported)


@lru_cache(maxsize=1)
def _supported_text_revisions() -> frozenset[int]:
    """The text-recognition revisions THIS machine offers.

    A property of the installed macOS, so asked once per process. An empty
    set is the safe answer: every caller treats it as "do not use a revision
    I cannot confirm exists".
    """
    try:
        import Vision  # noqa: PLC0415

        supported = Vision.VNRecognizeTextRequest.supportedRevisions()
    except Exception as exc:  # pragma: no cover - depends on the OS build
        logger.warning("Could not enumerate Vision text revisions: %s", exc)
        return frozenset()
    try:
        return frozenset(int(revision) for revision in supported)
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Unreadable Vision revision list %r: %s", supported, exc)
        return frozenset()


_LANGUAGE_WORDS = {"en": "English", "es": "Spanish", "fr": "French", "de": "German", "it": "Italian", "pt": "Portuguese",
                   "ja": "Japanese", "ko": "Korean", "ar": "Arabic", "la": "Latin", "tr": "Turkish", "cy": "Welsh"}


class VisionLocaleRefused(ValueError):
    """This Mac's Vision cannot read a locale. `source` says where the locale came from: "page" (that page's own
    language, so another page may read fine) or "run" (the project's or the node's, the same for every page)."""

    def __init__(self, message: str, *, locale: str, source: str) -> None:
        super().__init__(message)
        self.locale = locale
        self.source = source


#: Where the language handed to this run's pages came from (`VisionLocaleRefused.source`); set by `process_vision`.
_language_source: ContextVar[str] = ContextVar("_language_source", default="run")


def _language_word(language: str | None) -> str:
    """A language as a person says it ('Spanish' for es-ES); the code as given when it is not one of the common few."""
    raw = str(language or "")
    return _LANGUAGE_WORDS.get(raw.replace("_", "-").split("-")[0].lower(), raw)


def validate_vision_language(language: str | None) -> str:
    """Normalize a language request to a locale Vision will actually honour.

    `normalize_vision_language` answers "what locale does this name mean";
    this answers "will Vision recognize with it". They are different questions
    and the second one was never asked (#4497): `VNRecognizeTextRequest`
    accepts `setRecognitionLanguages_(["Spanish"])` without error, stores it,
    and then silently recognizes in its default locale — so a caller passing a
    language NAME, or a typo, or a locale this macOS does not ship, got clean
    English-model output and no signal that its argument had been discarded.
    Raising here is what makes a wrong language visible.

    Falls back to pass-through only when the supported set cannot be read at
    all; being unable to ask is not evidence that the value is wrong, and
    bricking every OCR call over it would be worse than the bug.
    """
    locale = normalize_vision_language(language)
    if locale == "auto":
        return locale
    supported = _supported_vision_locales()
    if not supported:
        return locale
    if locale not in supported:
        # In words, once; the supported list is in the log, not on the card.
        logger.warning("Apple Vision cannot recognize with %r (resolved to %r); this macOS supports: %s",
                       language, locale, ", ".join(sorted(supported)))
        raise VisionLocaleRefused(f"Apple Vision can't read {_language_word(language)} on this Mac. "
                                  "Choose another reader for this step.", locale=locale, source=_language_source.get())
    return locale


def _build_page_records_for_file(
    library_path: str,
    parent_doc_id: str | None,
    file_text: str,
    per_page_texts: list[str] | None,
) -> list[dict]:
    """Return [{doc_id, text}, ...] keyed on page-child docs when present.

    Used by process_vision so downstream tools (extract_all) receive a
    typed records port carrying per-page provenance — extract_all stores
    KG claims and per-page artifacts on each page child's doc_id (#701,
    #837 follow-up). Falls back to a single record on the parent doc id
    when no page children exist (single-page files, non-PDFs).
    """
    if not parent_doc_id:
        return []

    if library_path:
        try:
            from fichero_server.db import db_manager
            from fichero_server.models import Document

            db = db_manager.get_database(library_path)
            page_docs = sorted(
                db.query(Document, parent_id=parent_doc_id),
                key=lambda d: d.sequence or 0,
            )
            if page_docs:
                records: list[dict] = []
                for page_doc in page_docs:
                    idx = (page_doc.sequence or 1) - 1
                    if per_page_texts and 0 <= idx < len(per_page_texts):
                        text = per_page_texts[idx]
                    else:
                        text = page_doc.page_content or ""
                    if text:
                        records.append({"doc_id": page_doc.id, "text": text})
                if records:
                    return records
        except Exception as e:
            logger.warning(
                f"Failed to build page records for {parent_doc_id}: {e}"
            )

    return [{"doc_id": parent_doc_id, "text": file_text or ""}] if file_text else []


def _page_index_from_document(doc: dict, metadata: dict) -> int | None:
    raw_page = doc.get("sequence")
    if raw_page is None:
        raw_page = metadata.get("page_number")
    try:
        page_number = int(raw_page)
    except (TypeError, ValueError):
        return None
    if page_number < 0:
        return None
    return page_number - 1 if page_number > 0 else 0


def _supports_return_boxes(llm_config: LLMConfig) -> bool:
    provider = (getattr(llm_config, "provider", "") or "").lower()
    model = (getattr(llm_config, "model", "") or "").lower()
    return provider == "google" and "gemini" in model


# =============================================================================
# Naming HOW a vision call failed (Daniel, 2026-09-02)
# =============================================================================
#
# The old message was one sentence for four different failures: "Likely a
# provider safety refusal or sustained timeout; no transcription artifact
# saved." "Likely … or …" is a guess printed as a finding. An operator cannot
# act on it (raise the timeout? change the model? re-run later?) and the UI
# cannot group by it, so a page that failed because the network hiccuped looked
# exactly like a page the provider refused to read.
#
# These kinds are machine-readable and travel on the step's error payload as
# `error_kind`, so the UI can show a per-model failure chip. The honest-failure
# principle is unchanged: naming the failure never invents an artifact.

#: A provider declined to answer — safety filter, content policy, blocked.
VISION_ERROR_REFUSAL = "refusal"


def _refusal_of(exc: BaseException) -> dict[str, Any]:
    """The `refusal` a failed page carries when the same refusal holds for every page of the run: the run's language
    (`VisionLocaleRefused`), or the project's cloud cap / an unpriced cloud model (`RefusedForTheRun`): the page loop stops at the
    first and says it once (`builder.refused_for_all`)."""
    from fichero_server.llm.spend import RefusedForTheRun

    if isinstance(exc, VisionLocaleRefused):
        return {"refusal": {"locale": exc.locale, "source": exc.source}}
    if isinstance(exc, RefusedForTheRun):
        return {"refusal": {"locale": None, "source": "run"}}
    return {}
#: The call did not come back in time. Worth one more attempt.
VISION_ERROR_TIMEOUT = "timeout"
#: 429 / quota / breaker-open. Retrying now makes it worse.
VISION_ERROR_RATE_LIMITED = "rate_limited"
#: The provider has no credit for this key (402, insufficient quota): adding credit helps, waiting does not.
VISION_ERROR_NO_CREDIT = "no_credit"
#: The provider refused the API key (401): checking the key helps, waiting does not.
VISION_ERROR_KEY_REFUSED = "key_refused"
#: The model answered, and the answer was empty. Not an error we can retry away.
VISION_ERROR_EMPTY = "empty"
#: Boxes were the POINT of the run (Detect Regions VLM), the model answered and
#: was billed, and not one parseable box came out of the reply. A paid call
#: that produced no geometry is a failure, never a silent success.
VISION_ERROR_NO_BOXES = "no_boxes"
#: Something else went wrong; the detail carries it.
VISION_ERROR_UNKNOWN = "unknown"

_REFUSAL_MARKERS = (
    "safety",
    "refus",
    "content policy",
    "content_policy",
    "content_filter",
    "prohibited_content",
    "blocked",
    "responsible ai",
    "policy violation",
)
_TIMEOUT_MARKERS = (
    "timeout",
    "timed out",
    "deadline exceeded",
    "read timed out",
    "connection reset",
    "connection aborted",
    "server disconnected",
    "stopped answering",
)
_RATE_LIMIT_MARKERS = ("rate limit", "rate_limit", "429", "quota", "too many requests")


#: Backoff before the one extra attempt a timed-out call earns. Long enough to
#: outlast a provider hiccup, short enough that a stuck page does not hold a
#: concurrency slot for a meaningful part of the run.
_EMPTY_RETRY_BACKOFF_SECONDS = 5.0


def classify_vision_failure(exc: BaseException | None) -> str:
    """Name the shape of a vision failure so the caller need not guess.

    Order matters: a refused key and a refusal that mentions a timeout in passing win
    over a rate limit, which is checked before the generic timeout markers because
    providers phrase 429s as "request timed out, slow down" often enough to matter.
    """
    if exc is None:
        return VISION_ERROR_EMPTY
    if isinstance(exc, ProviderRateLimitedError):  # by TYPE, and by the cause the dead provider kept (## 950)
        return {"quota": VISION_ERROR_NO_CREDIT, "key": VISION_ERROR_KEY_REFUSED}.get(exc.cause, VISION_ERROR_RATE_LIMITED)
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return VISION_ERROR_TIMEOUT
    haystack = f"{type(exc).__name__} {exc}".lower()
    if kind_of(exc)[0] == "key-refused":
        return VISION_ERROR_KEY_REFUSED
    if any(marker in haystack for marker in _REFUSAL_MARKERS):
        return VISION_ERROR_REFUSAL
    if any(marker in haystack for marker in _RATE_LIMIT_MARKERS):
        return VISION_ERROR_RATE_LIMITED
    if any(marker in haystack for marker in _TIMEOUT_MARKERS):
        return VISION_ERROR_TIMEOUT
    return VISION_ERROR_UNKNOWN


def is_retryable_vision_failure(kind: str) -> bool:
    """Only timeout-shaped failures earn another attempt.

    A refusal repeats deterministically — re-asking burns tokens and the
    operator's patience for the same answer. A rate limit is already handled by
    the circuit breaker's own backoff, and hammering it holds the breaker open
    for every other file. A timeout is the one failure that is plausibly about
    the network rather than the request.
    """
    return kind == VISION_ERROR_TIMEOUT


def describe_vision_failure(kind: str, *, detail: str | None = None) -> str:
    """One human sentence per kind — what happened and what to do about it."""
    sentences = {
        VISION_ERROR_REFUSAL: (
            "the provider refused to answer (safety or content policy) — "
            "another model may read this page"
        ),
        VISION_ERROR_TIMEOUT: (
            "the provider did not answer in time, twice — raise the node's "
            "timeout or try again when the provider is less loaded"
        ),
        VISION_ERROR_RATE_LIMITED: (
            "the provider asked us to slow down — run it again in a few minutes; "
            "retrying now only keeps it refusing every other page"
        ),
        VISION_ERROR_NO_CREDIT: "the provider has no credit left for this key — add credit there, or choose another model",
        VISION_ERROR_KEY_REFUSED: "the provider refused the API key — check the key in Settings, or choose another model",
        VISION_ERROR_EMPTY: (
            "the model answered with nothing at all, twice — it may be unable "
            "to read this hand; try a stronger vision model"
        ),
        VISION_ERROR_UNKNOWN: "the call failed for a reason we could not classify",
    }
    text = sentences.get(kind, sentences[VISION_ERROR_UNKNOWN])
    return f"{text} ({detail})" if detail else text


def _parse_return_boxes_payload(
    payload: str,
    *,
    llm_config: LLMConfig,
    page_index: int | None,
) -> OCRGeometryResult:
    geometry = parse_vlm_geometry(
        payload,
        provider=getattr(llm_config, "provider", "vlm_json") or "vlm_json",
        model=getattr(llm_config, "model", None),
    )
    if not geometry.boxes:
        raise ValueError("Gemini return_boxes response must include at least one box")
    # The prompt demands 'Every box's "text" must appear in the transcription
    # above it'. Nothing enforced it, so a model that invented coordinates for
    # words it did not read produced boxes that render authoritatively over the
    # wrong part of the page — the failure mode that is worse than no boxes at
    # all, because a reader cannot tell it from real geometry. A box whose text
    # is absent from the transcript is not geometry; it is noise with
    # coordinates. Reject the whole result rather than silently dropping the
    # offending boxes: if the model fabricated one span it cannot be trusted on
    # the placement of the others either.
    #
    # Compare on whitespace-NORMALISED forms. A raw substring test rejects a
    # box reading "presente\n" against a transcript spelling it "presente",
    # which is a line-wrap artefact, not a fabrication. Over-rejection is the
    # safe direction for archival material but it must not be so strict that
    # every compliant reply fails; the invariant being enforced is "this word
    # was actually read", not "the model matched our whitespace".
    _haystack = " ".join(geometry.text.split())
    orphans = [
        box.text
        for box in geometry.boxes
        if box.text.strip() and " ".join(box.text.split()) not in _haystack
    ]
    if orphans:
        raise ValueError(
            f"{len(orphans)} of {len(geometry.boxes)} return_boxes entries carry "
            f"text absent from the transcription (first: {orphans[0]!r}) — "
            "rejecting the geometry rather than drawing boxes for words that "
            "were never transcribed"
        )
    boxes = [
        box.model_copy(
            update={
                "page_index": page_index if box.page_index is None else box.page_index,
            }
        )
        for box in geometry.boxes
    ]
    # #4309: a VLM returns text and boxes as two separate things, so the
    # box↔text link has to be established here. Without it the boxes can be
    # drawn but no line of the transcript resolves to one.
    return attach_char_spans(geometry.model_copy(update={"boxes": boxes}))


def _looks_truncated(payload: str) -> bool:
    """Whether a boxes reply stopped mid-JSON rather than being malformed.

    A reply that hit the output-token ceiling ends wherever the budget ran
    out — unbalanced braces, no closing bracket. A model that simply ignored
    the JSON request answers in prose and balances nothing either, so require
    that it STARTED as JSON before blaming the ceiling.
    """
    text = (payload or "").strip()
    if not text.startswith("{"):
        return False
    return text.count("{") > text.count("}") or not text.endswith("}")


def _return_boxes_text_and_geometry(
    payload: str,
    *,
    llm_config: LLMConfig,
    page_index: int | None,
) -> tuple[str, OCRGeometryResult]:
    """Parse a ``return_boxes`` reply into (text, geometry), NEVER losing text.

    Geometry is a decoration on a transcription; the transcription is the
    archival record. Both call sites used to do::

        page_geometry = _parse_return_boxes_payload(text, ...)
        text = page_geometry.text

    so any geometry failure — the model answering in prose instead of JSON, a
    single out-of-range coordinate, one box quoting a word that is not in the
    transcript — raised, and the per-file handler recorded the file as failed
    with ``text=""``. Measured against a Gemini config with a prose reply:
    ``text=[''] error='Expecting value: line 1 column 1 (char 0)'``. A perfectly
    good transcription, produced by the model, thrown away because its
    decoration did not parse.

    A failure in one concern must not destroy the result of another, and the
    reason must be stated rather than swallowed. So on rejection this returns
    the best transcription still available — the reply's ``text`` field when
    the JSON parsed and only its boxes were refused, the raw payload when the
    model ignored the JSON request entirely — together with a geometry record
    whose status says the boxes were requested, answered, and REJECTED, with
    the reason attached. The rejection stays as loud as it was; it just no
    longer takes the text with it.
    """
    try:
        geometry = _parse_return_boxes_payload(
            payload, llm_config=llm_config, page_index=page_index
        )
    except Exception as exc:
        provider = getattr(llm_config, "provider", None) or "unknown"
        model = getattr(llm_config, "model", None) or "unknown"
        # Name TRUNCATION when that is what happened. A reply cut off at the
        # token ceiling is unparseable for a reason the operator can act on
        # (raise max_tokens), and "could not be used" sent one investigation
        # chasing the model's box format instead (2026-08-28).
        if _looks_truncated(payload):
            exc = ValueError(
                f"reply was cut off at the model's output-token ceiling "
                f"({len(payload)} chars, JSON never closed) — raise max_tokens "
                f"for this node; underlying parse error: {exc}"
            )
        logger.warning(
            "return_boxes: %s/%s returned geometry that could not be used (%s) "
            "— keeping the transcription, recording geometry as malformed",
            provider,
            model,
            exc,
        )
        # Salvage the best available transcription. When the reply WAS valid
        # JSON and only its boxes were rejected, the transcript is sitting in
        # the `text` field — storing the raw JSON blob instead would be a
        # different kind of data loss. Falling back to the raw payload only
        # covers the case where the model ignored the JSON request entirely.
        salvaged = payload
        try:
            decoded = json.loads(payload)
            if isinstance(decoded, dict) and isinstance(decoded.get("text"), str):
                salvaged = decoded["text"]
        except (ValueError, TypeError):
            pass
        return salvaged, geometry_unavailable(
            status=OCRGeometryStatus.MALFORMED,
            provider=provider,
            model=model,
            reason=f"return_boxes reply rejected: {exc}",
        )
    return geometry.text, geometry


async def _propagate_to_page_children(
    parent_id: str,
    page_texts: list[str],
    library_path: str,
    artifact_type: str | None = None,
    llm_config: LLMConfig | None = None,
    page_geometries: list[OCRGeometryResult | None] | None = None,
    artifact_data: dict | None = None,
    page_thinking: list[str | None] | None = None,
    page_episode_ids: list[str | None] | None = None,
    page_flags: list[dict | None] | None = None,
    *,
    update_page_content: bool,
) -> list[str] | None:
    """Write per-page OCR text to page child documents and re-embed each one.

    ``update_page_content``: the tool's own setting (`LLMToolConfig.update_page_content`). Only a tool whose answer IS the
    page's text writes it onto the page; a classifier, a describer or any metadata tool saves its per-page artifact and leaves
    the page's text alone (`source.read.metadata-tools-never-write-page-text`). A page a person edited is never overwritten.

    ``page_flags``: the read checker's flag per page (#5522). A flagged page's
    artifact is saved carrying its flag, and nothing is written onto the page.

    Call this after saving the combined transcript to the parent PDF document
    so that semantic search can surface individual pages instead of only the file.

    When `artifact_type` and `llm_config` are provided, ALSO save a per-page
    artifact row keyed on each page child's document_id (#701). That gives
    the V2 inspector something to render when you click a single page —
    previously page-children had `page_content` but no artifact rows, so
    the per-page panel was blank in V2. Returns the created per-page
    artifact IDs, or ``None`` when there are no page children.
    """
    created_artifact_ids: list[str] = []

    from fichero_server.api.routes.document.segment_conversion import (
        ConversionRefusal,
        is_converted,
    )
    from fichero_server.maintenance.page_text_repair import clear_needs_rereading
    from fichero_server.workflows.curation_guard import page_content_is_user_edited, page_text_is_derived

    try:
        from fichero_server.db import db_manager
        from fichero_server.models import Artifact, Document, Status

        db = db_manager.get_database(library_path)
        page_docs = sorted(
            db.query(Document, parent_id=parent_id),
            key=lambda d: d.sequence or 0,
        )
        if not page_docs:
            return None

        for page_doc in page_docs:
            # sequence is 1-based; page_texts is 0-indexed
            page_idx = (page_doc.sequence or 1) - 1
            if page_idx >= len(page_texts):
                continue
            page_text = page_texts[page_idx]
            is_blank = not page_text or not page_text.strip()
            page_flag = page_flags[page_idx] if page_flags and page_idx < len(page_flags) else None

            # #4993/#5081: once a page's boxes have become segment rows its text is DERIVED from them
            # (a person's edits and corrections live there), so a rerun writes nothing onto the page
            # itself: no page_content, no re-embed. It saves a new artifact below, as every other
            # producer does, and the guard runs before anything is written.
            page_is_converted = page_text_is_derived(db, page_doc.id)
            if (update_page_content and not is_blank and not page_is_converted and page_flag is None
                    and not page_content_is_user_edited(page_doc)):
                if not isinstance(page_doc.metadata, dict):
                    page_doc.metadata = {}
                page_doc.page_content = page_text
                clear_needs_rereading(page_doc)  # a read wrote the text: the repair's re-read mark is answered
                # In-progress, NOT completed: transcription is only the first
                # pipeline step. The workflow boundary flips this to completed
                # once ALL steps (NER / extract / KG) finish, so the page's
                # green check no longer appears mid-run (#1282). See
                # fichero_server.workflows.completion.complete_run_documents.
                page_doc.status = Status.processing
                db.save(page_doc)
                db.embed(page_doc)

            if artifact_type and llm_config is not None:
                try:
                    provider = getattr(llm_config, "provider", None) or "unknown"
                    model = getattr(llm_config, "model", None) or "unknown"
                    # Re-use an existing artifact if one already exists for
                    # this (page_doc, type, provider, model) — db.save()
                    # uses ON CONFLICT (id) which never fires for a freshly
                    # constructed Artifact() since it gets a new UUID each
                    # time, causing duplicates on re-run (#1067).
                    existing_arts = db.query(
                        Artifact,
                        document_id=page_doc.id,
                        artifact_type=artifact_type,
                    )
                    matched = [
                        a for a in existing_arts
                        if getattr(a, "provider", None) == provider
                        and getattr(a, "model", None) == model
                        # A converted artifact is never rewritten in place; the rerun's
                        # result becomes a NEW artifact beside it (#4993).
                        and not is_converted(a)
                    ]
                    if page_flag is not None:
                        # A flagged read never replaces a reading in place (#5522): it lands beside.
                        matched = []
                    # Save even for blank pages so the inspector can
                    # distinguish "blank page" from "tool didn't run" (#1082).
                    artifact_content = page_text if not is_blank else ""
                    # Per-node thinking capture (2026-08-11): each page's
                    # reasoning rides its own artifact's data.
                    page_data = artifact_data
                    if (
                        page_thinking
                        and page_idx < len(page_thinking)
                        and page_thinking[page_idx]
                    ):
                        page_data = {
                            **(artifact_data or {}),
                            "thinking": page_thinking[page_idx],
                        }
                    # Provenance join (2026-08-12): each page's artifact
                    # carries ITS OWN episode id — never a sibling's.
                    if (
                        page_episode_ids
                        and page_idx < len(page_episode_ids)
                        and page_episode_ids[page_idx]
                    ):
                        page_data = {
                            **(page_data or {}),
                            "episode_id": page_episode_ids[page_idx],
                        }
                    if page_flag is not None:
                        page_data = {**(page_data or {}), READ_FLAG_KEY: page_flag}
                    # Stamp WHICH picture these boxes were measured on. If this
                    # node was processed on its own region crop, the boxes are
                    # fractions of the crop, not of the page — a renderer that
                    # assumed otherwise would spread an entry's boxes across the
                    # whole page. One lookup here, rather than threading a
                    # rendition id through every provider-specific parser, none
                    # of which know renditions exist.
                    _page_geometry = (
                        page_geometries[page_idx]
                        if page_geometries and page_idx < len(page_geometries)
                        else None
                    )
                    if _page_geometry is not None:
                        # NOT wrapped in a broad except on purpose. If the
                        # frame cannot be determined, the artifact would save
                        # with no rendition_id — which by OMISSION claims the
                        # boxes are in the document's own frame, and the client
                        # would draw an entry's boxes across the whole page.
                        # A silent failure here produces exactly the wrong-frame
                        # bug this field exists to prevent, so it must surface.
                        from fichero_server.media.region_crops import (
                            existing_region_crop,
                        )

                        _crop = existing_region_crop(db, page_doc)
                        if _crop is not None:
                            if hasattr(_page_geometry, "rendition_id"):
                                _page_geometry.rendition_id = _crop.id
                            elif isinstance(_page_geometry, dict):
                                _page_geometry["rendition_id"] = _crop.id
                    if matched:
                        art = matched[0]
                        # #4924: the ONE in-place geometry write in the engine.
                        # Once this artifact's boxes have become segment rows
                        # its block is frozen -- replacing it would leave the
                        # rows holding one page's shapes and the block another
                        # page's words, and the projection would serve them
                        # together. Refused with a typed reason; a tool with
                        # NEW boxes saves a NEW artifact, as every other
                        # producer already does.
                        from fichero_server.api.routes.document.segment_conversion import (
                            assert_geometry_writable,
                        )

                        # Unreachable today BY DESIGN: `matched` above already drops converted
                        # artifacts, so a rerun saves a new one. Kept as the tripwire if that filter
                        # is ever loosened -- do not delete it as dead code (#4993).
                        assert_geometry_writable(art)
                        art.content = artifact_content
                        art.ocr_geometry = (
                            page_geometries[page_idx]
                            if page_geometries and page_idx < len(page_geometries)
                            else None
                        )
                        if page_data is not None:
                            art.data = page_data
                        elif isinstance(art.data, dict) and READ_FLAG_KEY in art.data:
                            # A clean read replacing a flagged one drops the old flag with it.
                            art.data = {k: v for k, v in art.data.items() if k != READ_FLAG_KEY}
                    else:
                        art = Artifact(
                            document_id=page_doc.id,
                            artifact_type=artifact_type,
                            content=artifact_content,
                            data=page_data,
                            ocr_geometry=(
                                page_geometries[page_idx]
                                if page_geometries and page_idx < len(page_geometries)
                                else None
                            ),
                            provider=provider,
                            model=model,
                            version=1,
                            reviewed=False,
                        )
                    db.save(art)
                    created_artifact_ids.append(art.id)
                    # Each page's result becomes its own pass now (#5222 part 2); never raises.
                    if art.ocr_geometry is not None and art.ocr_geometry.boxes:  # raw-geometry-ok: the result just made, before any conversion
                        from fichero_server.maintenance.project_conversion import (
                            convert_new_results,
                        )

                        convert_new_results(db, page_doc.id)
                except ConversionRefusal:
                    # A typed refusal has a meaning; it must reach the caller, not hide among
                    # per-page failures (#4993).
                    raise
                except Exception as artifact_err:
                    logger.warning(
                        "Failed to save per-page artifact for %s page %d: %s",
                        parent_id, page_idx + 1, artifact_err,
                    )

        logger.info(
            f"Propagated OCR to {len(page_docs)} page children of {parent_id}"
        )
        return created_artifact_ids
    except ConversionRefusal:
        raise
    except Exception as e:
        logger.warning(f"Failed to propagate OCR to page children of {parent_id}: {e}")
        return None


# =============================================================================
# Image Processing
# =============================================================================


# Formats every vision provider accepts as-is. Anything else (TIFF, BMP,
# GIF, HEIC, ...) is re-encoded to PNG before it leaves this module —
# Gemini rejects "image/tiff" outright ("Unsupported MIME type"), and the
# old code compounded it by re-encoding to PNG bytes while still LABELLING
# the data URI with the source MIME (a tiff/bmp/gif label on PNG data).
_PROVIDER_SAFE_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def file_to_data_uri(file_path: str, max_dimension: int = 2048) -> str:
    """Convert an image file to a provider-safe base64 data URI.

    The single seam between on-disk images and vision providers: every
    vision node (process_vision, compare, extract, similarity, video
    frames) routes here. Guarantees the emitted MIME label ALWAYS matches
    the encoded bytes and is one providers accept: JPEG/PNG/WebP sources
    keep their format (JPEG re-encoded on resize, others PNG on resize);
    everything else — TIFF, BMP, GIF, etc. — is re-encoded to PNG at full
    resolution (downscaled only when it exceeds ``max_dimension``).

    Args:
        file_path: Path to image file
        max_dimension: Max width/height (0 = no resize)

    Returns:
        Base64 data URI whose MIME type matches its payload.

    Raises:
        ValueError: The file needs conversion (provider-unsupported
            format) but cannot be decoded — sending the raw bytes would
            only defer the failure to the provider, so fail loudly here.
    """
    from PIL import Image, ImageOps

    assert_source_readable(file_path)

    path = Path(file_path)
    suffix = path.suffix.lower()
    source_mime = _PROVIDER_SAFE_MIME.get(suffix)
    needs_conversion = source_mime is None

    def _has_exif_rotation() -> bool:
        # Providers do not apply EXIF orientation, but the app's display
        # path does — raw camera-scan bytes would get boxes computed 90°
        # off the displayed page (2026-08-12). Header read only.
        try:
            with Image.open(path) as probe:
                return (probe.getexif().get(0x0112, 1) or 1) != 1
        except Exception:
            return False

    if max_dimension > 0 or needs_conversion or _has_exif_rotation():
        try:
            with Image.open(path) as opened:
                opened.load()  # force decode of frame 0 (multi-frame TIFF safe)
                img = ImageOps.exif_transpose(opened) or opened
                original_size = img.size
                if max_dimension > 0 and (
                    img.width > max_dimension or img.height > max_dimension
                ):
                    img.thumbnail(
                        (max_dimension, max_dimension), Image.Resampling.LANCZOS
                    )
                    logger.debug(f"Resized {path.name}: {original_size} -> {img.size}")

                if source_mime == "image/jpeg":
                    img_format, mime_type = "JPEG", "image/jpeg"
                    # JPEG carries no alpha. Dropping the channel would send
                    # the model a page on a BLACK ground (media/image_flatten).
                    img = flatten_for_opaque_format(img)
                else:
                    # PNG is the universal fallback (WebP sources included:
                    # re-encoding them as PNG keeps label == bytes).
                    img_format, mime_type = "PNG", "image/png"
                    if img.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
                        img = img.convert("RGB")

                buffer = io.BytesIO()
                img.save(buffer, format=img_format, quality=95)
                data = base64.b64encode(buffer.getvalue()).decode("utf-8")
                return f"data:{mime_type};base64,{data}"
        except Exception as e:
            if needs_conversion:
                # Raw TIFF/BMP/... bytes would be rejected by the provider
                # anyway ("Unsupported MIME type") — raise the real cause
                # here instead of deferring to a confusing provider error.
                raise ValueError(
                    f"Cannot convert {path.name} to a provider-supported "
                    f"image format: {e}"
                ) from e
            logger.warning(f"Resize failed for {path.name}, using original: {e}")

    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{source_mime};base64,{data}"


def _pdf_page_to_data_uri(file_path: str, page_index: int = 0, max_dimension: int = 2048) -> str:
    """Render a single PDF page and return a base64 data URI.

    Rasterises only that page through Quartz, so the LLM vision path receives a
    proper raster image instead of raw PDF bytes.
    Falls back to pdfium drawing the same page at the same dpi and size cap when Quartz is missing or fails.

    Args:
        file_path: Path to the PDF file.
        page_index: Zero-based page index to render.
        max_dimension: Max width/height for the output image (0 = no resize).

    Returns:
        A ``data:image/jpeg;base64,...`` URI for the rendered page.

    Raises:
        ValueError: If the page cannot be rendered.
    """
    assert_source_readable(file_path)

    try:
        # Primary path: Quartz draws only the requested page (300 dpi, ~25 MB for an A4 page), never the whole document: a
        # 153-page PDF held every page at once in the old batch render (~5 GB, #8268).
        cg_image, _ = _render_pdf_page_to_cgimage(file_path, page_index)
        return _cgimage_to_data_uri(cg_image, max_dimension=max_dimension)

    except Exception as quartz_err:
        # Quartz is missing (CI / Linux) or failed on this page.
        logger.warning(
            "Quartz PDF renderer unavailable (%s); falling back to pdfium for page %d of %s",
            quartz_err,
            page_index,
            Path(file_path).name,
        )
        try:
            from fichero_server.media.pdf_render import PdfPages  # noqa: PLC0415

            with PdfPages(file_path) as pdf:
                img = pdf.render(page_index, scale=300 / 72.0)
            return _pil_image_to_data_uri(img, max_dimension)
        except Exception as pdfium_err:
            raise ValueError(
                f"Cannot render PDF page {page_index} to image: "
                f"Quartz error: {quartz_err}; pdfium error: {pdfium_err}"
            ) from pdfium_err


async def _pdf_page_to_data_uri_async(
    file_path: str, page_index: int = 0, max_dimension: int = 2048
) -> str:
    """Render a PDF page to a data URI WITHOUT blocking the event loop.

    The sync version is CPU-bound twice over: it rasterizes the requested page
    at 300 dpi through Quartz, and it then encodes it through PIL. Called inline from the per-file
    fan-out (`asyncio.gather`, concurrency `VISION_FAN_OUT_CONCURRENCY`), that
    work runs ON the event loop — so the first page of a PDF to arrive stops
    every other task in the process until the whole document has been
    rasterized, and nothing anywhere reports the stall.

    The render itself is not made cheaper here: this only stops it happening on
    the thread that is supposed to be handing out work.
    """
    # Keyword args preserved deliberately: the shipped tests pin this call's
    # SHAPE, and a thread hop is not a licence to change a contract.
    return await asyncio.to_thread(
        _pdf_page_to_data_uri,
        file_path,
        page_index=page_index,
        max_dimension=max_dimension,
    )


async def file_to_data_uri_async(file_path: str, max_dimension: int = 2048) -> str:
    """Encode an image file to a data URI WITHOUT blocking the event loop.

    Same reason as :func:`_pdf_page_to_data_uri_async`: PIL decode, resize and
    re-encode are CPU-bound, and the vision fan-out awaits them inline.
    """
    return await asyncio.to_thread(
        file_to_data_uri, file_path, max_dimension=max_dimension
    )


def _cgimage_to_pil_image(cg_image):
    """Decode a Quartz CGImage into a PIL Image (RGBA, un-flattened).

    Extracted from `_cgimage_to_data_uri` (#4892) so Kraken's PDF-page
    segmentation can reuse the SAME decode that already backs the LLM
    vision data-URI path, instead of a second CGImage→pixels routine.
    """
    from Quartz import CGImageGetWidth, CGImageGetHeight
    from PIL import Image

    width = CGImageGetWidth(cg_image)
    height = CGImageGetHeight(cg_image)

    try:
        # PyObjC ≥ 9: CGImage exposes a bytes buffer directly.
        from Quartz import CGDataProviderCopyData, CGImageGetDataProvider
        provider = CGImageGetDataProvider(cg_image)
        raw_bytes = bytes(CGDataProviderCopyData(provider))
        return Image.frombytes("RGBA", (width, height), raw_bytes)
    except Exception:
        # Fallback: write to a temp PNG via ImageIO and re-open.
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name
        from Quartz import (
            CGImageDestinationCreateWithURL,
            CGImageDestinationAddImage,
            CGImageDestinationFinalize,
            kUTTypePNG,
        )
        from Foundation import NSURL
        url = NSURL.fileURLWithPath_(tmp_path)
        dest = CGImageDestinationCreateWithURL(url, kUTTypePNG, 1, None)
        CGImageDestinationAddImage(dest, cg_image, None)
        CGImageDestinationFinalize(dest)
        img = Image.open(tmp_path).copy()
        Path(tmp_path).unlink(missing_ok=True)
        return img


def _cgimage_to_data_uri(cg_image, max_dimension: int = 2048) -> str:
    """Convert a Quartz CGImage into a JPEG data URI.

    JPEG, matching what the loose-image path already does for a JPEG source
    (`file_to_data_uri`, quality 95). This used to emit PNG unconditionally,
    which meant the SAME scanned page went to the provider as lossless PNG when
    it came from a PDF and as JPEG when it came from a file — at identical
    pixel dimensions, since both paths bound to `max_dimension`.

    PNG is built for flat graphics. A scan of a handwritten page is
    photographic — grain, paper texture, ink gradients — which is the case PNG
    handles worst: roughly 5-12MB where JPEG is 0.5-1.5MB, and base64 then adds
    a third on top. That was a 5-10x upload per page, on every page of every
    PDF, and nothing in the logs said so (Daniel, 2026-09-04: "it could be the
    pdf embedded or something other than the actual sending of the page").

    The alpha channel is dropped through `flatten_for_opaque_format` rather than
    a bare `convert("RGB")`: the Quartz buffer is RGBA, and dropping the channel
    without compositing puts the page on a BLACK ground. The renderer fills
    white before drawing the page, so flattening is faithful to what was drawn.
    """
    return _pil_image_to_data_uri(_cgimage_to_pil_image(cg_image), max_dimension)


def _pil_image_to_data_uri(img, max_dimension: int = 2048) -> str:
    """Bound ``img`` to ``max_dimension`` on its long side, flatten it and return it as a JPEG data URI.
    Both PDF renderers (Quartz and the pdfium fallback) size and encode through this one function."""
    from PIL import Image

    if max_dimension > 0 and (img.width > max_dimension or img.height > max_dimension):
        img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    img = flatten_for_opaque_format(img)
    img.save(buf, format="JPEG", quality=95)
    data = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{data}"


# Kraken's default render resolution for a PDF page (#4892): matches Apple
# Vision's own PDF-page render DPI (`_render_pdf_page_to_cgimage`,
# `_batch_render_pdf_pages_to_cgimages`, both default 300) so segmenting a
# PDF page through Kraken is not a lower-fidelity render than segmenting the
# same page through Apple/an LLM.
_KRAKEN_PDF_RENDER_DPI = 300


def _flag_for_read(
    text: str | None,
    *,
    finish_reason: str | None,
    geometry: OCRGeometryResult | None,
    line_count: int | None,
    model: str | None,
    expected_script: str | None = None,
) -> dict | None:
    """The read checker's verdict on one page's read, as the flag a saved reading carries (#5522). The line
    reader's own flag on the geometry is the answer when present; else the whole text is checked, then its script."""
    carried = geometry.metadata.get(READ_FLAG_KEY) if geometry is not None else None
    if isinstance(carried, dict):
        return carried
    flag = check_read(text or "", finish_reason=finish_reason, line_count=line_count, model=model) or check_script(text or "", expected_script, model=model)
    return flag.as_data() if flag is not None else None


def _page_lines(library_path: str, document_id: str) -> int | None:
    """How many lines the page's working pass has (None when not known), for the length check."""
    from fichero_server.db import db_manager

    return page_line_count(db_manager.get_database(library_path), document_id)


def _page_label(doc: dict | None, file_path: str) -> str:
    """'page 7' when the page knows its place in its source, else the file's name."""
    sequence = doc.get("sequence") if isinstance(doc, dict) else None
    if isinstance(sequence, int) and not isinstance(sequence, bool) and sequence > 0:
        return f"page {sequence}"
    return Path(file_path).name


def _reader_label(vision_mode: str, config: Any, kraken_model: str | None,
                  lines_read_by: str = "kraken") -> tuple[str, str]:
    """What actually read the page, as (provider, model). Kraken names its recognition model (a
    catalog id, or a .mlmodel file's name), or its line finder `blla` when it only found lines;
    stamping the library's default vision model instead made a Kraken pass look like Gemini's (#5387)."""
    if vision_mode == "apple" or (vision_mode == "kraken" and lines_read_by == "apple"):
        return "apple", "apple-vision"
    if vision_mode == "kraken" and lines_read_by == "model" and not kraken_model:
        return config.provider, config.model
    if vision_mode == "kraken":
        return "kraken", (Path(kraken_model).stem if kraken_model and kraken_model.endswith(".mlmodel")
                          else kraken_model) or "blla"
    return config.provider, config.model


def _render_pdf_page_to_temp_png(pdf_path: str, page_index: int, dpi: int = _KRAKEN_PDF_RENDER_DPI) -> str:
    """Render one PDF page to a temp PNG file for Kraken (#4892).

    Kraken's segmenter is a subprocess (`kraken_runtime.segment_lines`) that
    reads an image FILE, unlike Apple Vision / an LLM which can take the
    in-memory render directly — so this is the one new step, not a second
    renderer: it calls the SAME shared, cached, lock-guarded batch render
    every other vision mode already uses for a PDF page
    (`_batch_render_pdf_pages_to_cgimages`, also used by
    `_apple_ocr_pdf_page_geometry` and `_pdf_page_to_data_uri`), then writes
    that decoded image to disk. Kraken's own `segment_to_geometry` already
    normalizes its boxes to the fraction of WHATEVER image file it is
    handed (`bbox=[x0/width, y0/height, ...]`) — the same normalized,
    top-left-origin frame `OCRGeometryBox.bbox` documents for every other
    engine — so rendering through this same seam is what makes the two
    frames match; no separate coordinate transform is needed.

    Caller owns cleanup of the returned path.
    """
    with _PDF_RENDER_LOCK:
        cg_images, _ = _batch_render_pdf_pages_to_cgimages(pdf_path, dpi=dpi)
    if page_index >= len(cg_images) or cg_images[page_index] is None:
        raise ValueError(f"PDF page {page_index + 1} not found in: {pdf_path}")
    img = _cgimage_to_pil_image(cg_images[page_index])
    img = flatten_for_opaque_format(img)
    fd, tmp_path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    img.save(tmp_path, format="PNG")
    return tmp_path


# =============================================================================
# Database Operations
# =============================================================================
#
# `save_artifact` here is `llm_base.save_file_artifact` (imported as that name
# above) — the single shared file-oriented wrapper around the canonical
# `llm_base.save_artifact`. Vision (and audio/video/extract) no longer each
# re-declare a wrapper; the per-page document-resolution contract lives in
# exactly one place. The import alias is kept so every call site below and the
# test patch target `vision_base.save_artifact` continue to resolve unchanged.


# =============================================================================
# Main Processing Function
# =============================================================================


def _write_joined_page_content(
    *,
    indices_by_doc: dict[str, list[int]],
    texts: list,
    library_path: str,
) -> list[str]:
    """Write ONE page_content per fan-in document: its texts, joined in order.

    Called after the per-file fan-out has completed, which is the only place the
    true file order is known — the fan-out itself is concurrent. See the note in
    ``process_vision`` where ``_fan_in_indices_by_doc`` is built.

    Best-effort by contract: a failure here must not fail a run whose artifacts
    all saved correctly. It logs loudly rather than silently, because a page
    that keeps its old text after a successful run is exactly the kind of
    quiet wrongness this whole change exists to remove.

    RETURNS the failures so the caller can surface them. Logging alone was not
    enough: the caller folds these into its ``error`` field, so a run whose
    transcription never reached the page reports that instead of appearing to
    have succeeded. A log line nobody reads is the same silence in a longer
    form — and the swallowed-exception seam is right to call it one.
    """
    from fichero_server.core.timeutil import utc_now
    from fichero_server.db import db_manager
    from fichero_server.models import Document, Status
    from fichero_server.workflows.curation_guard import page_content_is_user_edited

    failures: list[str] = []

    try:
        db = db_manager.get_database(library_path)
    except Exception as exc:  # noqa: BLE001 - reported to the caller, never swallowed
        logger.error("Could not open library to write joined page content: %s", exc)
        return [
            f"transcription not written to {len(indices_by_doc)} page(s): "
            f"could not open the library ({exc})"
        ]

    for doc_id, indices in indices_by_doc.items():
        # Index order IS tile order. Empty pieces are dropped so a strip that
        # produced nothing does not leave a blank gap, but the ORDER of what
        # remains is never rearranged.
        pieces = [
            str(texts[i]).strip()
            for i in sorted(indices)
            if i < len(texts) and str(texts[i]).strip()
        ]
        if not pieces:
            continue
        joined = "\n".join(pieces)
        try:
            doc = db.get(Document, doc_id)
            if doc is None:
                logger.warning(
                    "Joined page content: document %s vanished — %d piece(s) not written",
                    doc_id,
                    len(pieces),
                )
                failures.append(
                    f"transcription not written to {doc_id}: the document no longer exists"
                )
                continue
            if not isinstance(doc.metadata, dict):
                doc.metadata = {}
            if page_content_is_user_edited(doc):
                logger.info(
                    "Joined page content: %s is user-edited — leaving it alone", doc_id
                )
                continue
            doc.page_content = joined
            from fichero_server.maintenance.page_text_repair import clear_needs_rereading

            clear_needs_rereading(doc)  # the joined reading is the page's text again (#6002)
            doc.status = Status.processing
            doc.updated_at = utc_now()
            db.save(doc)
            logger.info(
                "Joined page content for %s from %d piece(s), %d chars",
                doc_id,
                len(pieces),
                len(joined),
            )
        except Exception as exc:  # noqa: BLE001 - reported to the caller, never swallowed
            logger.error("Could not write joined page content for %s: %s", doc_id, exc)
            failures.append(f"transcription not written to {doc_id}: {exc}")

    return failures



def _substitute_region_crops(
    files: list[str], documents: list[dict], library_path: str
) -> list[str]:
    """Swap in each region node's own crop, keeping index alignment exact.

    Returns a NEW list of the same length. A document that is not a band, or
    that already owns its pixels, keeps its original file untouched.

    A crop that cannot be made honestly leaves the original file in place and
    logs why. That is deliberate: refusing to run at all would turn "we cannot
    narrow this to the entry" into a failed run, when the tool can still do
    useful work on the page — but it must be VISIBLE, never silent, because
    the result then covers more than the caller asked for.
    """
    if not documents or not library_path:
        return list(files)

    substituted = list(files)
    try:
        from fichero_server.db import db_manager
        from fichero_server.db.document_paths import package_file
        from fichero_server.media.region_crops import (
            RegionCropUnavailable,
            materialize_region_crop,
        )
        from fichero_server.models import Document as _Document

        db = db_manager.get_database(library_path)
    except Exception as exc:  # pragma: no cover - environment
        logger.warning("region-crop substitution unavailable: %s", exc)
        return substituted

    for index, doc in enumerate(documents):
        if index >= len(substituted):
            break
        doc_id = doc.get("id") if isinstance(doc, dict) else getattr(doc, "id", None)
        if not doc_id:
            continue
        try:
            document = db.get(_Document, doc_id)
            if document is None or document.region_in_parent is None:
                continue
            rendition = materialize_region_crop(db, document, library_path)
            if rendition is not None and rendition.path:
                substituted[index] = str(package_file(library_path, rendition.path))
                logger.info(
                    "entry-scoped run: %s will be processed on its own crop",
                    doc_id,
                )
        except RegionCropUnavailable as exc:
            # The EXPECTED failure, and the only one that is safe to absorb:
            # `materialize_region_crop` funnels every internal problem into
            # this type, so anything else reaching here is a genuine bug.
            # Catching those too would hide a real defect behind a log line —
            # the #4395 shape — so they are deliberately left to propagate.
            logger.warning(
                "entry-scoped run declined for %s — the tool will run on the "
                "FULL parent image instead: %s",
                doc_id, exc,
            )
    return substituted


def _working_rendition_of(library_path: str, doc_id: str | None) -> str | None:
    """The page's stored working rendition, when it is made for this content (`db/storage.made_display`): the line reader cuts the page
    picture that rides beside a batch from it, so the full page is not decoded again (`image.enhance.working-rendition-once`). None
    when there is none or on any failure: the page is read as before."""
    if not library_path or not doc_id:
        return None
    try:
        from fichero_server.db import db_manager, storage
        from fichero_server.models import Document

        db = db_manager.get_database(library_path)
        doc = db.get(Document, doc_id)
        made = storage.made_display(doc, package_path=Path(library_path), db=db) if doc is not None else None
        return str(made) if made else None
    except Exception:  # noqa: BLE001 -- a reader without the rendition reads the page itself
        return None


def _current_page_image_of(library_path: str, doc_id: str) -> Any:
    """The page's current image (`media/current_image.current_page_image`), or None for a node with no image file of its own
    (a PDF page, a page by reference) and for a region node, which is read on its own crop. A failure to find it is the
    original, never a failed page: the log says why."""
    try:
        from fichero_server.db import db_manager
        from fichero_server.media.current_image import current_page_image
        from fichero_server.models import Document

        db = db_manager.get_database(library_path)
        doc = db.get(Document, doc_id)
        if doc is None or doc.region_in_parent is not None:
            return None
        return current_page_image(db, doc)
    except Exception as exc:  # noqa: BLE001 -- the page is read on its photograph, and the log says why
        logger.warning("page image: the current image of %s could not be worked out (%s): the original is read", doc_id, exc)
        return None


def page_direction(library_path: str | None, doc_id: str | None) -> dict[str, str]:
    """The page's direction as the keyword Kraken's line finding takes (`source.onboard.direction-chosen`, #5728):
    stated on the page, its source or the project (setup's `directions`), else worked out from its script, by the
    one cascade every caller reads (`direction_rungs`). Nothing for left to right, an unknown page or none known,
    so a stand-in segmenter that takes no direction still stands in."""
    if not library_path or not doc_id:
        return {}
    try:
        from fichero_server.api.routes.document.segment_readings import direction_rungs
        from fichero_server.db import db_manager
        from fichero_server.llm.language_policy import STATUS_UNKNOWN, resolve_direction
        from fichero_server.models import Document

        db = db_manager.get_database(library_path)
        document = db.get(Document, doc_id)
        if document is None:
            return {}
        resolved = resolve_direction(document=document, **direction_rungs(db, document))
    except Exception as exc:  # noqa: BLE001 -- the lines are still found, left to right, and the log says why
        logger.warning("page_direction: no direction for %s: %s", doc_id, exc)
        return {}
    said = resolved.language if resolved.status != STATUS_UNKNOWN else None
    return {"direction": said} if said and said != "ltr" else {}


def page_source_note(library_path: str | None, doc_id: str | None) -> str:
    """The source note a whole-page prompt ends with (#8408): the page's own recorded language, its resolved script and
    direction, and the script's reading guide, from the one builder every reading path uses (`llm/reading_prompt`).
    "" when the page records no language: the step's default is not a fact about the page."""
    if not library_path or not doc_id:
        return ""
    try:
        from fichero_server.db import db_manager
        from fichero_server.llm.language_policy import read_document_language
        from fichero_server.llm.reading_prompt import guide_note, source_hint
        from fichero_server.models import Document

        document = db_manager.get_database(library_path).get(Document, doc_id)
        said = read_document_language(document) if document is not None else None
        if said is None or not said.is_known:
            return ""
        source = page_reading_source(library_path, doc_id)
        hint = source_hint(said.language, source.get("script"), source.get("direction"))
        if not hint:
            return ""
        return "The page is written in " + hint[len(" (in "):-1] + "." + guide_note(said.language, source.get("script"))
    except Exception as exc:  # noqa: BLE001 -- the page is read without the note, and the log says why
        logger.warning("page_source_note: no note for %s: %s", doc_id, exc)
        return ""


def page_reading_source(library_path: str | None, doc_id: str | None) -> dict[str, str]:
    """The resolved script and direction of a page, as the keywords `read_lines` and `re_ask` take for the reading prompt
    (`llm/reading_prompt.source_hint`, #8408). The same cascade as `page_direction`; a script nothing states is left out."""
    out = dict(page_direction(library_path, doc_id))
    if not library_path or not doc_id:
        return out
    try:
        from fichero_server.db import db_manager
        from fichero_server.llm.language_policy import STATUS_UNKNOWN, resolve_script, stated_source
        from fichero_server.models import Document
        from fichero_server.models.source_declarations import project_facts

        db = db_manager.get_database(library_path)
        document = db.get(Document, doc_id)
        if document is not None:
            resolved = resolve_script(document=document, project=project_facts(db),
                                      source=stated_source(lambda i: db.get(Document, i), document, "script"))
            if resolved.status != STATUS_UNKNOWN and resolved.language:
                out["script"] = resolved.language
    except Exception as exc:  # noqa: BLE001 -- the lines are still read, with the language alone, and the log says why
        logger.warning("page_reading_source: no script for %s: %s", doc_id, exc)
    return out


class _KrakenPageGate:
    """ONE gate for the whole engine process (#5846, review 246): transcribe fans out one file per `process_vision`
    call, so a gate made per call let four pages in. It lets in as many pages as the seam does
    (`kraken_runtime.pages_at_once`: two for a person's run when memory holds two, else one; review 341), counted under
    a `threading.Lock`, taken by polling, so it holds across event loops and threads and never uses a thread-pool worker
    while a page waits."""

    #: Kraken pages inside the gate now.
    _inside = 0
    #: Kraken pages inside or waiting for the gate: the model lane holds other heavy models off while any (#5846).
    in_flight = 0
    #: Who waits, in the order they came: pages take the gate first come, first served, so a run reads its pages in
    #: the order it queued them (Finder order, #5849) and not in whichever order a poll happens to win.
    _queue: "collections.deque[object]" = collections.deque()
    _queue_guard = threading.Lock()

    async def __aenter__(self) -> None:
        from fichero_server.execution import jobs
        from fichero_server.llm import kraken_runtime

        cls = type(self)
        ticket = object()
        allowed = max(1, kraken_runtime.pages_at_once(jobs.current_job_is_a_persons()))  # asked once per page
        with cls._queue_guard:
            cls._queue.append(ticket)
            cls.in_flight += 1
        try:
            while True:
                with cls._queue_guard:
                    if cls._queue[0] is ticket and cls._inside < allowed:
                        cls._queue.popleft()
                        cls._inside += 1
                        return
                await asyncio.sleep(0.05)
        except BaseException:
            with cls._queue_guard:  # cancelled while waiting: leave the line
                if ticket in cls._queue:
                    cls._queue.remove(ticket)
                cls.in_flight -= 1
            raise

    async def __aexit__(self, *exc: object) -> None:
        with type(self)._queue_guard:
            type(self)._inside -= 1
            type(self).in_flight -= 1


_KRAKEN_PAGE_GATE = _KrakenPageGate()


def one_page_at_a_time(vision_mode: str | None):
    """A factory of async context managers: with Kraken, at most `pages_at_once` pages inside at a time across the whole process;
    with any other reader, no extra limit (`vision_slot` still bounds it)."""
    import contextlib

    return (lambda: _KRAKEN_PAGE_GATE) if vision_mode == "kraken" else contextlib.nullcontext


def note_who_started_the_run(task_id: str | None, library_path: str | None) -> None:
    """The gate and the seam ask who started the RUN (`person_waits_on`): a workflow thread has no job of its own, so
    its thread-local says nobody (review 344). Set for this context; its tasks and `to_thread` calls inherit it."""
    if not (task_id and library_path):
        return
    try:
        from fichero_server.db import db_manager
        from fichero_server.execution import jobs

        jobs._run_is_a_persons.set(jobs.person_waits_on(db_manager.get_database(library_path), task_id))
    except Exception:  # an unknown run reads as automatic: one page at a time, said so in the context
        logger.debug("run starter unknown for %s", task_id, exc_info=True)
        from fichero_server.execution import jobs

        jobs._run_is_a_persons.set(False)


async def process_vision(
    files: list[str],
    documents: list[dict],
    prompt: str,
    llm_config: LLMConfig,
    library_path: str,
    task_id: str | None,
    tool_config: VisionToolConfig,
    *,
    # Vision-specific (from VISION_CONFIG_SCHEMA)
    vision_mode: str = "llm",
    language: str = "en",
    language_source: str = "run",
    max_image_dimension: int = 2048,
    force_ocr: bool = False,
    # LLM parameters (from BASE_CONFIG_SCHEMA)
    temperature: float | None = None,
    max_tokens: int | None = None,
    # Output format (from BASE_CONFIG_SCHEMA)
    output_format: str = "text",
    output_options: dict | None = None,
    # Reference values (from BASE_CONFIG_SCHEMA)
    reference_values: dict[str, list] | None = None,
    match_mode: str = "prefer",
    # Context (from BASE_CONFIG_SCHEMA)
    context: str | list[str] | None = None,
    input_metadata: dict | None = None,
    # Thinking mode (from BASE_CONFIG_SCHEMA)
    thinking_mode: str = "off",
    # Storage (from BASE_CONFIG_SCHEMA)
    save_to_db: bool = True,
    save_to_file_flag: bool = False,
    return_boxes: bool = False,
    force_return_boxes: bool = False,
    #: Apple Vision as a line FINDER: the boxes of its lines, no text (`source.recipe.apple-finds-lines-on-print`).
    keep_text: bool = True,
    metadata_field: str | None = None,
    custom_metadata: dict | None = None,
    # Applied to the final LLM text BEFORE any save (#4329). Lets a markup
    # tool (convert) sanitize/validate model output; raising inside it fails
    # the file loudly instead of persisting a bad artifact.
    postprocess_text: Any | None = None,
    # Structured payload stamped onto every saved artifact's `data` (#4329) —
    # e.g. {"target_format": "svg"} so renderers pick the right surface.
    artifact_data: dict | None = None,
    # When vision_mode="kraken" AND this names a recognition model (a catalog id
    # like "kraken-mccatmus", or a .mlmodel path), Kraken READS each segmented
    # line and the transcript is tied to its baselines. Absent, the kraken seam
    # stays segment-only (baselines, empty text) exactly as before.
    kraken_recognition_model: str | None = None,
    # vision_mode="kraken" with no recognition model: "model" has the run's vision model read
    # each line Kraken found (the teacher labelling lines for a Kraken reader to learn from).
    lines_read_by: str = "kraken",
    read_granularity: str | None = None,  # how the model is asked per call, as a bake-off measured it (#5722)
    read_all_lines: bool = False,  # a redo reads every line again; else only the lines this reader has not read
    prompt_fragments: list[str] | None = None,  # `llm/prompt_fragments.py` ids the step sends (#6199)
) -> dict[str, Any]:
    """Process images with vision AI.

    This is the shared core function for all vision tools.
    Supports all BASE_CONFIG options plus vision-specific options.
        output_options: Format-specific options
        reference_values: Known values to match against
        match_mode: How to use reference values
        context: Previous text/transcription
        input_metadata: Existing metadata to include in prompt
        save_to_db: Whether to save results
        metadata_field: Override metadata field
        custom_metadata: Additional metadata to save

    Returns:
        Dict with text, value, texts, values, results, artifacts, error
    """
    from fichero_server.llm import vision, LLMConfig
    from fichero_server.llm.provider_batch import is_capturing

    if is_capturing():  # a provider batch's capture run: its answers are stand-ins, nothing is kept (#5940)
        save_to_db = save_to_file_flag = False
    language = normalize_vision_language(language)
    _language_source.set(language_source)

    if isinstance(files, str):
        files = [files]

    if not files:
        logger.warning("process_vision: no input files — all selected IDs may be stale/invalid")
        return {
            "text": "",
            "value": None,
            "texts": [],
            "values": [],
            "results": [],
            "artifacts": [],
            "output_files": [],
            "page_records": [],
        }

    # FAN-IN (2026-08-04): several files can map to ONE document. `zoom` in tile
    # mode splits a page into N strips and pairs every strip with the SAME
    # document, so this tool then runs N times for one page and each result did
    #
    #     doc.page_content = content          # llm_base.py, an ASSIGNMENT
    #
    # Last strip wins: on a page tiled into ten strips, nine transcriptions were
    # produced, paid for, and thrown away. Daniel: "the final transcript is not
    # all bits put back together." It was not a reconciliation failure — every
    # model did its job and the loss happened after all of them.
    #
    # Fixed by suppressing the per-strip page-content write and doing ONE
    # ordered join at the end. Ordered is the whole point: appending inside the
    # per-file path would fix the truncation and introduce scrambling, because
    # the fan-out is concurrent. `texts` stays index-aligned to `files`
    # (asyncio.gather preserves argument order and the chunks are consumed in
    # order), so joining by index is the only place the true order is known.
    #
    # Strictly gated: when every file has its own document — the ordinary case
    # for every other tool — nothing below changes and behaviour is identical.
    _fan_in_indices_by_doc: dict[str, list[int]] = {}
    _tool_writes_page_text = tool_config.update_page_content  # the tool's own setting, before a fan-in defers it
    if tool_config.update_page_content:
        for _i in range(len(files)):
            _doc = documents[_i] if _i < len(documents) else None
            _doc_id = _doc.get("id") if isinstance(_doc, dict) else None
            # Two segments of one page are two reads, each written on its own segment (#5604),
            # never joined into the page's text.
            if _doc_id and segment_target_of(_doc) is None:
                _fan_in_indices_by_doc.setdefault(str(_doc_id), []).append(_i)
        _fan_in_indices_by_doc = {
            doc_id: idxs for doc_id, idxs in _fan_in_indices_by_doc.items() if len(idxs) > 1
        }
    if _fan_in_indices_by_doc:
        logger.info(
            "process_vision: %d document(s) receive multiple files (max %d) — "
            "deferring page_content to one ordered join per document",
            len(_fan_in_indices_by_doc),
            max(len(idxs) for idxs in _fan_in_indices_by_doc.values()),
        )
        tool_config = dataclasses.replace(tool_config, update_page_content=False)

    # vision_mode="auto" picks the engine from the resolved provider:
    # apple → Apple Vision OCR (free, local, OCR-only); anything else
    # → LLM vision path (sends image as data URI to a vision-capable
    # LLM). Lets one preset work for users on Apple OR cloud vision.
    if vision_mode == "auto":
        provider = (getattr(llm_config, "provider", "") or "").lower()
        vision_mode = "apple" if provider == "apple" else "llm"

    # Apple Vision is a RECOGNITION pass, not a generative model: it ignores
    # the prompt entirely and returns the page's text. For Transcribe that is
    # the right answer. For Describe, Caption, Classify or Table it is the
    # page's OCR handed back as though it answered the question — a wrong
    # answer that reports success, which is the same failure class as the
    # pre-extracted-text passthrough and just as invisible downstream.
    #
    # A tool that has not declared `supports_apple_vision` must not be run on
    # it. Raise, naming the swap, rather than silently produce OCR: the caller
    # can pick a generative vision model and get a real answer.
    _resolved_provider = (getattr(llm_config, "provider", "") or "").lower()
    _resolved_model = (getattr(llm_config, "model", "") or "").lower().strip()
    if (
        not tool_config.supports_apple_vision
        and _resolved_provider == "apple"
        and _resolved_model in ("", "default", "apple-vision")
    ):
        raise ValueError(
            f"Apple Vision performs OCR and ignores the prompt, so it cannot "
            f"answer what '{tool_config.artifact_type}' asks. Choose a "
            f"generative vision model for this step, or use Transcribe if the "
            f"page's text is what you want."
        )

    # Override LLMConfig with user values if provided
    effective_config = llm_config
    if temperature is not None or max_tokens is not None:
        effective_config = dataclasses.replace(
            llm_config,
            temperature=temperature
            if temperature is not None
            else llm_config.temperature,
            max_tokens=max_tokens if max_tokens is not None else llm_config.max_tokens,
        )

    # A return_boxes reply carries the page's text TWICE — once as `text`,
    # again across one box per line — wrapped in JSON scaffolding. On any
    # dense page that overruns LLMConfig's 2048 default and the reply is cut
    # off mid-object. A truncated reply is not EMPTY, so the empty-response
    # retry below never fired: json.loads failed and the page's entire
    # geometry was thrown away while the transcription was salvaged, which
    # reads as "the model didn't give us boxes" when it gave us most of them
    # (a detect-regions reply cut off mid-box, 2026-08-28;
    # five vision calls logged output=2048 exactly — the cap's signature).
    if return_boxes and effective_config.max_tokens < _BOXES_MIN_MAX_TOKENS:
        effective_config = dataclasses.replace(
            effective_config, max_tokens=_BOXES_MIN_MAX_TOKENS
        )

    # Thinking is emitted into the SAME output stream as the answer, so the
    # ceiling has to cover both. Every paleography preset declares
    # thinking_mode "long" and inherited the answer-sized ceiling, which is
    # why asking the model to think harder produced a WORSE transcription:
    # Opus 5 spent the budget reasoning and its answer stopped mid-word.
    if thinking_mode and thinking_mode != "off":
        effective_config = dataclasses.replace(
            effective_config,
            max_tokens=token_budget_for_thinking(
                thinking_mode, effective_config.max_tokens
            ),
        )

    # Build path -> document_id mapping
    path_to_doc = {}
    if documents:
        for doc in documents:
            if isinstance(doc, dict) and doc.get("path"):
                for path_key in iter_document_lookup_paths(doc["path"]):
                    register_path_mapping(path_to_doc, path_key, doc.get("id"))
    # Per-page fan-out (#891) pairs files[i] with documents[i] — for a
    # parent PDF expanded into N page children, every file_path is the
    # parent path and the unique info lives in the document dict (its
    # own .id and .page_content). Path-keyed lookup collapses those, so
    # build the existing-text + page-id maps by index instead.
    existing_text_by_index: list[str] = []
    page_doc_id_by_index: list[str | None] = []
    page_index_by_index: list[int | None] = []
    page_doc_dict_by_index: list[dict | None] = []
    if documents:
        for index, doc in enumerate(documents):
            if segment_target_of(doc) is not None:
                # A segment (#5604): its picture is the file, so nothing of the page's (its text,
                # its PDF page, its stored transcription) stands in for reading it.
                existing_text_by_index.append("")
                page_doc_id_by_index.append(doc.get("id"))
                page_index_by_index.append(None)
                page_doc_dict_by_index.append(doc)
                continue
            if isinstance(doc, dict):
                metadata = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
                raw_transcription = metadata.get("transcription")
                doc_id = doc.get("id")
                if (
                    (not isinstance(raw_transcription, str) or not raw_transcription.strip())
                    and library_path
                    and doc_id
                ):
                    try:
                        from fichero_server.db import db_manager
                        from fichero_server.models import Document

                        db = db_manager.get_database(library_path)
                        live_doc = db.get(Document, str(doc_id))
                        live_metadata = live_doc.metadata if live_doc else {}
                        if isinstance(live_metadata, dict):
                            raw_transcription = live_metadata.get("transcription")
                            # Refresh text_length from live record; the payload
                            # metadata may be from an older snapshot.
                            if live_metadata.get("text_length") is not None:
                                metadata = {**metadata, "text_length": live_metadata["text_length"]}
                    except Exception as exc:
                        logger.debug(
                            "process_vision: could not reload transcription "
                            "metadata for %s: %s",
                            doc_id,
                            exc,
                        )
                pc = doc.get("page_content")
                expected_text_length = metadata.get("text_length")
                transcription_text = (
                    raw_transcription.strip()
                    if isinstance(raw_transcription, str)
                    else ""
                )
                # Trigger PDF text-layer fallback when the stored transcription
                # is shorter than expected (truncated) OR completely absent while
                # text_length indicates the page has real content.
                raw_is_truncated = (
                    isinstance(expected_text_length, int)
                    and expected_text_length > len(transcription_text) + 50
                )
                if raw_is_truncated and index < len(files):
                    file_path = str(files[index])
                    page_index = _page_index_from_document(doc, metadata)
                    if file_path.lower().endswith(".pdf") and page_index is not None:
                        page_texts = _try_pdf_text_layer_cached(file_path)
                        if page_texts and page_index < len(page_texts):
                            layer_text = page_texts[page_index]
                            logger.info(
                                "process_vision: transcription for doc %s "
                                "has %d chars (expected ~%d) — replacing with "
                                "PDF text layer page %d (%d chars)",
                                doc_id,
                                len(transcription_text),
                                expected_text_length or 0,
                                page_index + 1,
                                len(layer_text),
                            )
                            raw_transcription = layer_text
                # Page content can be overwritten by later narrative/catalogue
                # tools. For transcribe passthrough, prefer the raw extracted
                # PDF/OCR text stored in metadata so Extract All Entities sees
                # the source page, not a previous summary — UNLESS the user
                # edited page_content: a hand correction outranks the stored
                # machine OCR everywhere, exactly as save_artifact already
                # refuses to promote over it (Daniel 2026-08-15: "why did it
                # not use the correct content").
                # Check the LIVE row, not the workflow-state snapshot: the
                # edit stamp and the corrected text may postdate the dict.
                user_edited_pc: str | None = None
                if library_path and doc_id:
                    try:
                        from fichero_server.db import db_manager as _dbm  # noqa: PLC0415
                        from fichero_server.models import Document as _Doc  # noqa: PLC0415
                        from fichero_server.workflows.curation_guard import (  # noqa: PLC0415
                            page_content_is_user_edited,
                        )

                        _live = _dbm.get_database(library_path).get(_Doc, str(doc_id))
                        if _live is not None and page_content_is_user_edited(_live)                                 and isinstance(_live.page_content, str) and _live.page_content.strip():
                            user_edited_pc = _live.page_content
                    except Exception:  # noqa: BLE001 — stale-dict fallback below
                        user_edited_pc = None
                if user_edited_pc is None and isinstance(metadata, dict)                         and metadata.get("page_content_user_edited_at")                         and isinstance(pc, str) and pc.strip():
                    user_edited_pc = pc
                if user_edited_pc is not None:
                    existing = user_edited_pc
                else:
                    existing = (
                        raw_transcription
                        if isinstance(raw_transcription, str) and raw_transcription.strip()
                        else pc if isinstance(pc, str) and pc.strip()
                        else ""
                    )
                existing_text_by_index.append(existing)
                page_doc_id_by_index.append(doc_id)
                page_doc_dict_by_index.append(doc if doc_id else None)
                page_index = (
                    _page_index_from_document(doc, metadata)
                    if doc.get("parent_id")
                    else None
                )
                page_index_by_index.append(page_index)
            else:
                existing_text_by_index.append("")
                page_doc_id_by_index.append(None)
                page_index_by_index.append(None)
                page_doc_dict_by_index.append(None)
    logger.debug(
        f"process_vision: {len(files)} files, {len(documents)} documents, "
        f"{len(path_to_doc)} path mappings, "
        f"{sum(1 for t in existing_text_by_index if t)} with pre-extracted text"
    )

    # Build reference section
    ref_section = build_reference_section(reference_values, match_mode)
    # The step's named prompt fragments, minus those the project switched off; the run keeps their ids and versions.
    from fichero_server.llm import prompt_fragments as _pf

    _fragment_kind = _pf.LINE if vision_mode == "kraken" and lines_read_by in ("model", "apple") else _pf.PAGE
    _fragment_db = None
    if prompt_fragments and library_path:
        from fichero_server.db import db_manager as _fdbm

        _fragment_db = _fdbm.get_database(library_path)
    fragment_text, fragment_records = _pf.resolve(prompt_fragments, _fragment_kind, _pf.project_off(_fragment_db))
    if fragment_text and _fragment_kind == _pf.PAGE:
        prompt = f"{prompt} {fragment_text}"

    # Build output constraint
    output_constraint = build_output_constraint(output_format, output_options)

    from fichero_server.llm.reasoning_policy import written_reasoning_mode  # the preamble, not where the maker refuses it (#8297)
    thinking_preamble = build_thinking_preamble(written_reasoning_mode(effective_config, thinking_mode))

    results = []
    texts = []
    values = []
    artifact_ids = []
    output_files = []
    page_records: list[dict] = []
    notes: list[str] = []

    # Text-format extensions whose content is already plain text — no
    # vision call needed. Mirrors loaders/document_loader.py:TEXT_FORMATS
    # so Transcribe behaves like ingest for these files. Without this,
    # Catalogue (Mixed) on a folder containing .md crashes the vision
    # API with "cannot identify image file". See #884.
    text_format_suffixes = {
        ".txt", ".md", ".markdown", ".rst", ".html", ".htm", ".xml", ".csv",
    }

    # #2543: one circuit breaker per RUN, shared across all the concurrent
    # per-file tasks below (asyncio.gather). After K consecutive quota/
    # rate-limit failures for a provider it OPENS, so the remaining files for
    # that provider fail fast instead of hammering a dead provider for ~99k
    # calls. The breaker's internal state is asyncio.Lock-guarded so it is safe
    # under the bounded-concurrent gather. `_vision_backoff` holds the
    # exponential-backoff knobs reused for the retryable path.
    _vision_breaker = ProviderCircuitBreaker(threshold=_vision_breaker_threshold())
    _vision_backoff = _vision_backoff_settings()

    # Per-file processing is extracted into a coroutine so the node can run the
    # files BOUNDED-CONCURRENTLY (#2539) instead of strictly one-at-a-time.
    # Each call uses its OWN local accumulators and returns them; the driver
    # below merges the per-file outcomes back in input order so
    # results/texts/values/records/artifacts stay index-aligned to `files`
    # (asyncio.gather preserves argument order). The big try/except keeps the
    # existing per-file ERROR ISOLATION: one file failing records its error and
    # never aborts the siblings or the node.
    async def _process_file(file_index: int, file_path: str) -> dict:
        file_context = (
            context[file_index]
            if isinstance(context, list) and file_index < len(context)
            else context if isinstance(context, str)
            else None
        )
        # The instructions every page shares come first and the page's own context last, so the shared part is a prefix
        # the provider can cache (`recipes-run.speed.cloud-prompt-cached`).
        shared = f"{thinking_preamble}{prompt}{ref_section}{output_constraint}"
        page_context = build_context_section(file_context, input_metadata)
        final_prompt = f"{shared}\n\n{page_context}" if page_context else shared
        cloud_pages.shared_prefix.set(shared)  # this page's task only: gather copies the context per page
        results: list = []
        texts: list = []
        values: list = []
        artifact_ids: list = []
        output_files: list = []
        page_records: list[dict] = []
        #: What this file's reads caught, in words (#5522).
        notes: list[str] = []

        def _outcome() -> dict:
            return {
                "results": results,
                "texts": texts,
                "values": values,
                "artifact_ids": artifact_ids,
                "output_files": output_files,
                "page_records": page_records,
                "notes": notes,
                "reading_prompt": final_prompt,
            }

        # #2543: route every vision/LLM call for this file through the shared
        # per-provider circuit breaker + exponential backoff. `make_coro` is a
        # zero-arg callable returning a fresh awaitable so retries re-issue the
        # request. On a retryable (429/quota/rate-limit) error it backs off and
        # retries; once K consecutive failures OPEN the breaker for this
        # provider, this and every subsequent file for that provider raise
        # ProviderRateLimitedError WITHOUT calling the provider. The shared
        # vision semaphore is released during each backoff sleep (handled inside
        # call_with_breaker) so a backed-off file never pins a concurrency slot.
        _vision_provider = getattr(effective_config, "provider", "") or "unknown"

        async def _vision_resilient(make_coro):
            def call():
                return call_with_breaker(
                    make_coro,
                    provider=_vision_provider,
                    breaker=_vision_breaker,
                    semaphore=_vision_sem,
                    label=Path(file_path).name,
                    **_vision_backoff,
                )

            from fichero_server.execution.jobs import hold_lane
            from fichero_server.llm.places import runs_on_this_mac
            from fichero_server.llm.providers import get_provider_info

            _provider = (effective_config.provider or "").lower()
            _info = get_provider_info(_provider)
            if _info is not None and _info.is_builtin:
                return await call()  # Apple Vision and the like: the OS's own, no model of ours
            if is_capturing():
                return await call()  # a batch's capture run: nothing is called, so no lane is held and no page job kept
            # Every page a model reads is a job, a child of its step (#5353): a model served on
            # this Mac (MLX, Ollama, LM Studio at a loopback address) holds the local-model lane,
            # so Kraken or the embedder never load beside it (#5358); a model off this Mac (a
            # cloud, or an Ollama on another machine, #5586) takes the network lane, whose cap is
            # one per Mac, shared by every run (`activity.run.lane-cap-per-mac`).
            from fichero_server.llm.local_inference import page_lines_context, reading_with_context

            # A model on this Mac is judged for this page's own context: its working lines' answer (#5641).
            with reading_with_context(page_lines_context(library_path, doc_id_for_file)
                                      if runs_on_this_mac(effective_config) else None):
                return await hold_lane(
                    library_path, "read-a-page", doc_id_for_file or Path(file_path).name,
                    model=f"{_provider}:{effective_config.model}", work=call, run_id=task_id,
                    lane="local-ml" if runs_on_this_mac(effective_config) else "network",
                )

        try:
            # Pre-extracted text fast path. If the document record for
            # this file already has non-empty page_content (because
            # ingest extracted it via Kreuzberg / PDFTextLoader at
            # import time), there is no reason to re-OCR. Treat the
            # existing text as the transcription. Covers digital PDFs,
            # DOCX, EPUB, etc. — anything Kreuzberg can extract on
            # ingest. Index-paired with documents[file_index] so
            # per-page fan-out works (page children share parent path).
            # #884 follow-up + #891.
            existing_text = (
                existing_text_by_index[file_index]
                if file_index < len(existing_text_by_index)
                else ""
            )
            # Compute per-page index first so we can gate the doc-id fallback.
            requested_page_index = (
                page_index_by_index[file_index]
                if file_index < len(page_index_by_index)
                else None
            )
            # Prefer the page-doc's own id when present (per-page fan
            # out passes the page child as documents[i]); fall back to
            # the path-based lookup for callers that don't use the
            # per-index pattern.  In per-page mode, NEVER fall back to
            # resolve_path_to_doc: file_path is the parent PDF's path,
            # so the fallback would silently route to the parent.  If
            # the page id is missing, skip and warn instead. (#2430)
            _page_doc_id = (
                page_doc_id_by_index[file_index]
                if file_index < len(page_doc_id_by_index)
                else None
            )
            if requested_page_index is not None and not _page_doc_id:
                logger.warning(
                    "Per-page mode: missing page doc id for file_index=%d "
                    "file=%s — skipping artifact to avoid routing to parent PDF",
                    file_index,
                    file_path,
                )
                results.append({"file": file_path, "text": "", "value": None})
                texts.append("")
                values.append(None)
                return _outcome()
            doc_id_for_file = _page_doc_id or resolve_path_to_doc(path_to_doc, file_path)
            _source_note = page_source_note(library_path, doc_id_for_file)
            if _source_note:  # the same words every reading path says about the source (#8408)
                shared = f"{shared}\n\n{_source_note.strip()}"
                final_prompt = f"{shared}\n\n{page_context}" if page_context else shared
                cloud_pages.shared_prefix.set(shared)
            # A segment's own picture (#5604) is read as it is: the page's edited image never
            # replaces it, and the page's cached read never answers for it.
            _segment_target = segment_target_of(
                page_doc_dict_by_index[file_index] if file_index < len(page_doc_dict_by_index) else None
            )
            # THE page's current image (`media/current_image.py`, #6296): the edit chain applied, else the newest rendition, else
            # the original. Every reader below sends it, and what a finder measures on it is carried back to the photograph.
            _page_image = None
            if library_path and doc_id_for_file and _segment_target is None:
                _page_image = _current_page_image_of(library_path, doc_id_for_file)
                if _page_image is not None and (vision_mode == "kraken" or (vision_mode == "apple" and not keep_text)):
                    # a step that finds or cuts lines needs a frame it can follow (a whole-page read does not)
                    _page_image = _page_image.for_geometry()
                if _page_image is not None and not _page_image.is_original:
                    file_path = _page_image.path
                    logger.info("page image for %s: %s", doc_id_for_file, _page_image.why)
            # `return_boxes` is a VISIBLE toggle on the transcribe node (it has
            # no `x-hidden` in the config schema, so the editor renders it), but
            # only the Gemini LLM path can honour it. Ticking it with any other
            # provider used to RAISE, which the per-file handler recorded as a
            # failed file: the user asked for a decoration their model cannot
            # produce and lost the transcription as a result. Same data-loss
            # class as a geometry parse failure (#4553 follow-up).
            #
            # So: transcribe normally and record WHY there is no geometry.
            # `_llm_geometry_unavailable` exists for exactly this and writes
            # NOT_SUPPORTED plus a human-readable reason onto the artifact, so
            # this is not a silent fallback — the answer to "where are my
            # boxes?" travels with the record instead of being swallowed.
            #
            # `_boxes_requested` is a per-file copy of the node's
            # `return_boxes`, NOT a rebinding of it: assigning to the closed-over
            # name inside this nested function would make it local to every
            # invocation and raise UnboundLocalError on the read above.
            _boxes_unsupported_reason: str | None = None
            _boxes_requested = return_boxes
            if _boxes_requested:
                if vision_mode != "llm":
                    _boxes_unsupported_reason = (
                        f"return_boxes needs the LLM vision path; this run used "
                        f"vision_mode={vision_mode!r}"
                    )
                elif not (force_return_boxes or _supports_return_boxes(effective_config)):
                    _boxes_unsupported_reason = (
                        f"{getattr(effective_config, 'provider', 'unknown')}/"
                        f"{getattr(effective_config, 'model', 'unknown')} cannot "
                        "return text geometry; return_boxes requires "
                        "provider=google with a Gemini model"
                    )
                if _boxes_unsupported_reason:
                    logger.warning(
                        "return_boxes requested but unavailable for %s: %s — "
                        "transcribing without geometry",
                        Path(file_path).name,
                        _boxes_unsupported_reason,
                    )
                    _boxes_requested = False
            if _boxes_requested and _page_image is not None and _page_image.frame_unknown:
                # the boxes are the point and are stored on the photograph: an edit whose place on it is not known is not sent
                _page_image = _page_image.for_geometry()
                file_path = _page_image.path
            # Pre-loaded page-doc dict (eliminates db.get re-fetch in save_artifact, #2430)
            _preloaded_doc = (
                page_doc_dict_by_index[file_index]
                if file_index < len(page_doc_dict_by_index)
                else None
            )
            # `accepts_extracted_text` gates this passthrough: only a tool
            # whose ANSWER is the page's text may skip the model. Without the
            # gate, Table/Describe/Extract on an already-transcribed page
            # returned that transcription verbatim (#see LLMToolConfig).
            # Kraken is EXCLUDED: it must always run its own segmenter+recogniser
            # so the baseline-tied geometry is captured on an artifact, even when
            # the page already has text — the promote-only-if-empty guard (below,
            # in save_artifact) is what keeps that run from overwriting the good
            # existing content.
            if (
                existing_text
                and not force_ocr
                and tool_config.accepts_extracted_text
                and vision_mode != "kraken"
            ):
                logger.info(
                    f"Pre-extracted text passthrough: {Path(file_path).name} "
                    f"({len(existing_text)} chars, doc_id={doc_id_for_file})"
                )
                # #4309: even the passthrough must not drop geometry the
                # engine can provide — for a PDF, the text layer's word boxes
                # come from the text layer on the same pass. Best-effort: text-only
                # (None) when the layer has no usable boxes.
                _passthrough_geometry: OCRGeometryResult | None = None
                if file_path.lower().endswith(".pdf"):
                    try:
                        _pt_geoms = _pdf_text_layer_geometry_cached(file_path)
                    except Exception as _pt_exc:
                        logger.warning(
                            "Passthrough geometry unavailable for %s: %s",
                            Path(file_path).name,
                            _pt_exc,
                        )
                        _pt_geoms = None
                    if _pt_geoms:
                        _pt_idx = (
                            requested_page_index
                            if requested_page_index is not None
                            else (0 if len(_pt_geoms) == 1 else None)
                        )
                        if _pt_idx is not None and 0 <= _pt_idx < len(_pt_geoms):
                            _passthrough_geometry = _pt_geoms[_pt_idx]
                results.append(
                    {"file": file_path, "text": existing_text, "value": existing_text}
                )
                texts.append(existing_text)
                values.append(existing_text)
                page_records.extend(
                    _build_page_records_for_file(
                        library_path,
                        doc_id_for_file,
                        existing_text,
                        None,
                    )
                )
                if save_to_db and library_path:
                    artifact_id = await save_artifact(
                        file_path=file_path,
                        content=existing_text,
                        document_id=doc_id_for_file,
                        library_path=library_path,
                        llm_config=effective_config,
                        task_id=task_id,
                        tool_config=tool_config,
                        ocr_geometry=_passthrough_geometry,
                        data=artifact_data,
                        metadata_field=metadata_field,
                        custom_metadata=custom_metadata,
                        document=_preloaded_doc,
                        promote_page_content_only_if_empty=(vision_mode == "kraken"),
                    )
                    if artifact_id:
                        artifact_ids.append(artifact_id)
                return _outcome()

            # Text-file fast path: read directly and treat as the
            # "transcription" output. We still save the artifact and
            # update page_content downstream so Extract All Entities
            # gets text input. Skips Apple Vision / LLM vision entirely.
            suffix = Path(file_path).suffix.lower()
            if suffix in text_format_suffixes:
                try:
                    file_text = Path(file_path).read_text(
                        encoding="utf-8", errors="replace"
                    )
                except OSError as e:
                    logger.warning(
                        f"Text-file fast path: cannot read {file_path}: {e}"
                    )
                    file_text = ""
                logger.info(
                    f"Text-format passthrough ({suffix}): {Path(file_path).name}"
                )
                results.append({"file": file_path, "text": file_text, "value": file_text})
                texts.append(file_text)
                values.append(file_text)
                page_records.extend(
                    _build_page_records_for_file(
                        library_path,
                        doc_id_for_file,
                        file_text,
                        None,
                    )
                )
                # Persist as an artifact so downstream nodes that read
                # artifacts (not page_content) still see the text.
                if save_to_db and library_path and file_text:
                    artifact_id = await save_artifact(
                        file_path=file_path,
                        content=file_text,
                        document_id=doc_id_for_file,
                        library_path=library_path,
                        llm_config=effective_config,
                        task_id=task_id,
                        tool_config=tool_config,
                        data=artifact_data,
                        metadata_field=metadata_field,
                        custom_metadata=custom_metadata,
                        document=_preloaded_doc,
                        promote_page_content_only_if_empty=(vision_mode == "kraken"),
                    )
                    if artifact_id:
                        artifact_ids.append(artifact_id)
                return _outcome()

            per_page_texts: list[str] | None = None
            per_page_geometries: list[OCRGeometryResult | None] | None = None
            page_geometry: OCRGeometryResult | None = None
            # Per-node thinking capture (Daniel, 2026-08-11): a thinking
            # model's reasoning was parsed, logged truncated, and DISCARDED —
            # uninvestigable after the run. Captured per page and persisted
            # on the artifact's data ("thinking") so a run can be audited.
            per_page_thinking: list[str | None] | None = None
            page_thinking_single: str | None = None
            # The model's own finish reason for this read (#5522): "length" means it stopped short.
            _finish_reason, _diagnostics = None, None  # finish reason (#5522) and sanitized provider facts (#8268) of the last answer
            per_page_finish: list[str | None] | None = None
            per_page_failures: list[dict] = []  # a whole-PDF read's declined or failed pages, kept beside its other pages (#8268)

            # PDF text-layer short-circuit (#957, #1033, #1064). A born-digital
            # PDF (InDesign export, LaTeX, Word→PDF) already carries a
            # selectable text layer; re-deriving it with vision OCR is wasted
            # compute and usually noisier than the native text. Computed UP
            # FRONT — before the skip-if-artifact cache — because the embedded
            # text layer is the authoritative source and must beat a stale
            # cached OCR artifact (#1064: a pre-#1033 Apple Vision artifact was
            # shielding this short-circuit and serving garbage on every run).
            # `force_ocr` overrides it for a PDF whose own text layer is garbage.
            pdf_layer_used = False
            _llm_multipage = False  # set True when LLM path processes all PDF pages
            image_uri: str | None = None  # set in LLM single-page path; guard retry (#2241)
            if (
                not force_ocr
                and tool_config.supports_apple_vision
                # LLM mode must render+call LLM; kraken must run its own
                # segmenter — neither may short-circuit to the PDF text layer.
                and vision_mode not in ("llm", "kraken")
                and file_path.lower().endswith(".pdf")
            ):
                layer = _try_pdf_text_layer_cached(file_path)
                if layer is not None:
                    if (
                        requested_page_index is not None
                        and 0 <= requested_page_index < len(layer)
                    ):
                        per_page_texts = [layer[requested_page_index]]
                    else:
                        # list(): callers downstream expect a list, and a
                        # cached tuple must never be handed out directly.
                        per_page_texts = list(layer)
                    pdf_layer_used = True
                    # #4309: the text layer's word boxes ride along with the
                    # text — the text layer localizes every word, so
                    # geometry is captured on this first pass too. Degrades to
                    # text-only (None) when the layer has no usable boxes.
                    _layer_geoms = _pdf_text_layer_geometry_cached(file_path)
                    if _layer_geoms:
                        if requested_page_index is not None:
                            if 0 <= requested_page_index < len(_layer_geoms):
                                page_geometry = _layer_geoms[requested_page_index]
                        else:
                            per_page_geometries = list(_layer_geoms)
                    logger.info(
                        "PDF text layer present — skipped vision OCR "
                        "for %s (%s)",
                        Path(file_path).name,
                        f"page {requested_page_index + 1}"
                        if requested_page_index is not None
                        else f"{len(per_page_texts)} pages",
                    )
                    parts = []
                    for offset, t in enumerate(per_page_texts):
                        if t:
                            page_number = (
                                requested_page_index + 1
                                if requested_page_index is not None
                                else offset + 1
                            )
                            if len(per_page_texts) > 1:
                                parts.append(f"--- Page {page_number} ---")
                            parts.append(t)
                    text = "\n\n".join(parts)
                    parsed = text

            # Skip-if-done: use the existing artifact if one already exists
            # for this (document, artifact_type) and the tool config allows it.
            # Avoids re-OCRing files already processed by a previous workflow
            # run, making Catalogue idempotent when composed with Transcribe.
            # Skipped for a born-digital PDF (pdf_layer_used) — its fresh text
            # layer beats any cached artifact, including stale OCR garbage (#1064).
            # `force_ocr` also bypasses THIS gate (Daniel, 2026-08-21: a
            # re-run with the same model returned the same wrong text —
            # "platinum" read as "petitions" — and deleting the artifact was
            # the only way to get a fresh pass). The advanced toggle is the
            # user saying "run it again for real"; honoring it only for the
            # text-layer shortcut but not the artifact cache made a deliberate
            # re-run indistinguishable from a no-op.
            if (
                not pdf_layer_used
                and not force_ocr
                and _segment_target is None
                and tool_config.skip_if_artifact_exists
                and save_to_db
                and library_path
            ):
                # Key the cache on provider+model so a re-run with a different
                # model (e.g. qwen-vl-3.5 → qwen-vl-3.6v) produces a new
                # artifact instead of silently reusing the old model's output.
                # Apple Vision has no provider/model, so falls back to the
                # unkeyed match (any transcription artifact for this doc).
                cache_provider = getattr(llm_config, "provider", None) if vision_mode != "apple" else None
                cache_model = getattr(llm_config, "model", None) if vision_mode != "apple" else None
                try:
                    existing = find_existing_artifact(
                        document_id=doc_id_for_file,
                        file_path=file_path,
                        artifact_type=tool_config.artifact_type,
                        library_path=library_path,
                        provider=cache_provider,
                        model=cache_model,
                        image=_page_image.signature if _page_image is not None else None,
                        # Whole-picture answers (anything but a transcription) survive Prepare changing the image; position words stay as saved.
                        reuse_across_prepare=(
                            _page_image.kind if _page_image is not None and vision_mode == "llm"
                            and tool_config.artifact_type != "transcription" else None),
                    )
                except ArtifactLookupError as exc:
                    # Skip-if-done cache read FAILED — we cannot prove a cached
                    # transcription exists, so do NOT silently skip-as-hit nor
                    # treat it as a clean miss. Log loud and fall through to the
                    # real OCR/LLM path (visible re-run on an unknown). (#2511)
                    logger.error(
                        "Skip-if-done cache check FAILED for %s — re-running "
                        "(could not consult cache, not assuming miss): %s",
                        Path(file_path).name,
                        exc,
                    )
                    existing = None
                cached_text = getattr(existing, "content", None) if existing else None
                if isinstance(cached_text, str) and cached_text:
                    logger.info(
                        f"Skip-if-done: reusing cached {tool_config.artifact_type} "
                        f"artifact for {Path(file_path).name}"
                    )
                    results.append(
                        {"file": file_path, "text": cached_text, "value": cached_text, "cached": True}
                    )
                    texts.append(cached_text)
                    values.append(cached_text)
                    artifact_ids.append(existing.id)
                    page_records.extend(
                        _build_page_records_for_file(
                            library_path,
                            doc_id_for_file,
                            cached_text,
                            None,
                        )
                    )
                    return _outcome()

            # Process with Apple Vision or LLM (the PDF text-layer
            # short-circuit ran above, before the skip-if-artifact cache).
            if pdf_layer_used:
                # Born-digital PDF text layer: this is not OCR, so stamp the
                # saved artifact with a provenance label that distinguishes it
                # from Apple Vision OCR.
                save_config = LLMConfig(provider="pdf_text", model="pdf-text-layer")
            elif vision_mode == "apple" and tool_config.supports_apple_vision:
                logger.info(f"Apple Vision: {Path(file_path).name}")
                # Geometry is captured on the SAME pass as the text (#4309):
                # Apple Vision always localizes what it recognizes, so the
                # boxes ride along instead of being thrown away.
                if file_path.lower().endswith(".pdf"):
                    # No usable text layer (checked above) → OCR
                    # page-by-page so we can propagate per-page content
                    # to page child documents after saving the parent.
                    if requested_page_index is not None:
                        _page_result = await apple_vision_ocr_pdf_page_geometry_async(
                            file_path,
                            requested_page_index,
                            language,
                        )
                        text = _page_result.text
                        per_page_texts = [text]
                        page_geometry = _apple_geometry_result(_page_result)
                    else:
                        _page_results = await apple_vision_ocr_pages_geometry_async(
                            file_path,
                            language,
                        )
                        per_page_texts = [r.text for r in _page_results]
                        per_page_geometries = [
                            _apple_geometry_result(r) for r in _page_results
                        ]
                        parts = []
                        for i, t in enumerate(per_page_texts):
                            if t:
                                if len(per_page_texts) > 1:
                                    parts.append(f"--- Page {i + 1} ---")
                                parts.append(t)
                        text = "\n\n".join(parts)
                else:
                    # Faint pencil reads dramatically better with the page
                    # noise stripped (2026-08-24 eval on one page:
                    # near-total word recall on the background_removed
                    # rendition vs ~2/3 on the original). A rendition with
                    # transform=None IS the node's frame by contract, so the
                    # normalized boxes stay valid everywhere.
                    _vision_result = await apple_vision_ocr_with_geometry_async(
                        file_path,  # the page's current image (`_page_image`)
                        language,
                        # The page's existing transcript anchors the recovery
                        # of lines Vision misses at ordinary spacing.
                        reference_text=existing_text or None,
                    )
                    text = _vision_result.text
                    page_geometry = _apple_geometry_result(_vision_result)
                    if _page_image is not None:  # its boxes are fractions of that image: carried to the photograph
                        page_geometry = _page_image.geometry_to_photograph(page_geometry)
                if not keep_text:
                    # Apple as a line FINDER (image, requested PDF page, every PDF page): its boxes, never its text
                    # (`source.recipe.apple-finds-lines-on-print`).
                    text = ""
                    if per_page_texts is not None:
                        per_page_texts = [""] * len(per_page_texts)
                    page_geometry = page_geometry and lines_only(page_geometry)
                    if per_page_geometries is not None:
                        per_page_geometries = [g and lines_only(g) for g in per_page_geometries]
                # Apple Vision doesn't use LLM params, parse as text
                parsed = text
            elif vision_mode == "kraken":
                # Kraken's neural segmenter finds LINES — a polygon and a
                # baseline per written line — and reads NOTHING, so the geometry
                # IS the whole output and the text stays empty (#4671). It works
                # on a page IMAGE; a PDF page is rendered through the SAME
                # shared batch-render seam Apple Vision and the LLM branch
                # already use for a PDF page (#4892) — see
                # `_render_pdf_page_to_temp_png`.
                logger.info(f"Kraken segmenter: {Path(file_path).name}")

                async def _read_onto_working_lines(
                    image_path: str, found: Any, subject: str
                ) -> OCRGeometryResult:
                    """Read the lines the page already has (#5487): its working pass's
                    lines, on their own outlines and baselines, never found again. The
                    result names that pass (`READ_ONTO_PASS`) and each box its segment, so
                    the save writes readings onto those lines instead of a second pass."""
                    from PIL import Image as _Image

                    from fichero_server.execution.jobs import run_on_lane
                    from fichero_server.llm import working_lines as _wl

                    _lines_on = _page_image if _page_image is not None and image_path == _page_image.path else None
                    with _Image.open(_lines_on.photograph if _lines_on is not None else image_path) as _im:
                        _w, _h = found.page_size(_im)  # in the frame the lines were measured on (`media/upright.py`)
                    from fichero_server.db import db_manager as _dbm

                    def _unread(stamp: str | None) -> Any:
                        if read_all_lines:
                            return found
                        return _wl.unread_by(_dbm.get_database(library_path), found, stamp,
                                             image=_lines_on.signature if _lines_on is not None else ORIGINAL)

                    if not kraken_recognition_model:
                        from fichero_server.llm.line_reader import read_lines

                        whole = found
                        found = _unread(effective_config.model)
                        read = await read_lines(
                            image_path,
                            _wl.as_geometry(found, _w, _h, provider=effective_config.provider,
                                            model=effective_config.model),
                            effective_config, language=language,
                            **page_reading_source(library_path, doc_id_for_file),
                            **({"apple": True} if lines_read_by == "apple" else {}),
                            granularity=read_granularity, page_image=_lines_on, fragments=fragment_text,
                            working_image=_working_rendition_of(library_path, doc_id_for_file),
                        )
                        return _wl.whole_page(_dbm.get_database(library_path), whole, read, effective_config.model)
                    from fichero_server.llm import kraken_runtime as _kr
                    from fichero_server.llm import trocr_runtime as _tr

                    _trocr_repo = _tr.repo_of(kraken_recognition_model)
                    if _trocr_repo:  # a TrOCR model reads the lines Kraken found (`.model-search-trocr-runs-here`, #5981)
                        _stamp, _provider = _trocr_repo, "trocr"
                    else:
                        _model_path, _model_id = _kr.resolve_recognition_model(kraken_recognition_model)
                        _stamp, _provider = _model_id or _model_path, "kraken"
                    whole = found
                    found = _unread(_stamp)
                    geometry = _wl.as_geometry(found, _w, _h, provider=_provider, model=_stamp)
                    _px = [_wl.in_pixels(row, _w, _h) for row in found.lines]
                    _read_frame = found.frame
                    if _lines_on is not None:  # the lines are carried onto the current image, which is opened as it is
                        _px, _read_frame = _lines_on.carry_lines(_px, found.frame)
                    _texts = await run_on_lane(
                        library_path, "read-a-line", subject, model=f"{_provider}:{_stamp}", run_id=task_id,
                        fn=(lambda: _tr.read_lines(image_path, _trocr_repo, _px, frame=_read_frame)) if _trocr_repo
                        else (lambda: _kr.read_given_lines(image_path, _model_path, _px, frame=_read_frame)),
                    )
                    _boxes, _joined, _cursor, _blank = [], [], 0, []
                    for _box, _text in zip(geometry.boxes, _texts):
                        if not _text:
                            _blank.append(_box.metadata["segment_id"])  # looked at, no writing (#5758)
                            logger.debug("line left without a reading: %s on %s — Kraken read it as empty text",
                                        _box.metadata["segment_id"], image_path)
                            continue
                        _boxes.append(_box.model_copy(update={
                            "text": _text, "char_start": _cursor, "char_end": _cursor + len(_text),
                            "source": "kraken-htr",
                            # How sure Kraken was of the line, kept on its reading (#5707, #5694's bar).
                            "confidence": getattr(_text, "confidence", None),
                            # Where each character sits on the line, kept on its reading
                            # (`segment-editor.char-positions-kept`).
                            "metadata": {**_box.metadata, **_wl.character_facts(_text)}}))
                        _joined.append(_text)
                        _cursor += len(_text) + 1
                    # Most or every line came back empty: a failed read, not 'no writing' (review 64). The lines stay
                    # unread, each saying the reader came back empty (#6219), so a second Start or the next reader
                    # takes the page and the step is partial, not done.
                    _blank_seen = len(_blank)
                    _blank, _failed = _wl.empty_lines_why(_blank, len(geometry.boxes))
                    if _failed:
                        logger.warning("kraken reader: %d of %d lines on %s came back empty: a failed read, they stay unread",
                                       len(_failed), len(geometry.boxes), image_path)
                    elif _blank_seen:
                        logger.info("kraken reader: %d of %d lines on %s left without a reading",
                                    _blank_seen, len(geometry.boxes), image_path)
                    return _wl.whole_page(_dbm.get_database(library_path), whole, geometry.model_copy(update={
                        "text": "\n".join(_joined), "boxes": _boxes, "source": "kraken-htr",
                        "metadata": {**geometry.metadata, _wl.NO_WRITING_KEY: _blank,
                                     "lines_unanswered": {**(geometry.metadata.get("lines_unanswered") or {}),
                                                          **_failed}}}), _stamp)

                def _working_lines_of(doc_id: str) -> Any:
                    from fichero_server.db import db_manager as _dbm
                    from fichero_server.llm.working_lines import working_lines

                    return working_lines(_dbm.get_database(library_path), doc_id)

                async def _kraken_process_image(
                    image_path: str, *, page_index: int | None, onto_page: bool = True
                ) -> OCRGeometryResult:
                    """Segment/recognize one already-resolved image path.
                    `page_index` is set only when `image_path` is a rendered
                    PDF page — stamped onto the result (and each box) as
                    provenance naming which render produced it (#4892).
                    `onto_page`: the image is the page `doc_id_for_file`, so a reader
                    reads that page's own lines when it has them (#5487)."""
                    # Each page is a job on the local-model lane (#5358): visible in
                    # Activity, grouped by model so a folder keeps one reader loaded,
                    # never beside another heavy model. Only the Kraken call is the
                    # job; a vision model reading its lines (below) waits on the
                    # network and runs here, off the lane.
                    from fichero_server.execution.jobs import run_on_lane

                    _page_subject = doc_id_for_file or Path(image_path).name
                    # One line pass per page, read many times (#5487, ruled 2026-10-05): a
                    # reader reads the lines of the page's working pass and its words become
                    # readings on them. Lines are found only when the page has none.
                    _found_lines = None
                    if (
                        (kraken_recognition_model or lines_read_by in ("model", "apple"))
                        and onto_page and save_to_db and library_path and doc_id_for_file
                    ):
                        _found_lines = await asyncio.to_thread(_working_lines_of, doc_id_for_file)
                    if _found_lines is not None:
                        result = await _read_onto_working_lines(image_path, _found_lines, _page_subject)
                    elif kraken_recognition_model:
                        # A recognition model is configured: Kraken READS
                        # each line and the transcript is tied to its
                        # baseline (#4671 follow-up).
                        from fichero_server.llm.kraken_runtime import (
                            recognize_to_geometry,
                            resolve_recognition_model,
                        )
                        _model_path, _model_id = resolve_recognition_model(
                            kraken_recognition_model
                        )
                        result = await run_on_lane(
                            library_path, "read-a-line", _page_subject,
                            model=f"kraken:{_model_id or _model_path}", run_id=task_id,
                            fn=lambda: recognize_to_geometry(
                                image_path, _model_path, model_id=_model_id, rendition_id=None,
                                **page_direction(library_path, doc_id_for_file),
                            ),
                        )
                    else:
                        # No recognition model: segment-only, exactly as
                        # before — baselines/polygons, and an empty
                        # transcript is the truthful value (the geometry
                        # rides on the result).
                        from fichero_server.llm.kraken_runtime import segment_to_geometry
                        result = await run_on_lane(
                            library_path, "find-lines", _page_subject, model="kraken:blla",
                            run_id=task_id,
                            fn=lambda: segment_to_geometry(
                                image_path, rendition_id=None,
                                **page_direction(library_path, doc_id_for_file),
                            ),
                        )
                        if lines_read_by in ("model", "apple"):
                            from fichero_server.llm.line_reader import read_lines

                            result = await read_lines(
                                image_path, result, effective_config, language=language,
                                **page_reading_source(library_path, doc_id_for_file),
                                **({"apple": True} if lines_read_by == "apple" else {}),
                                granularity=read_granularity, fragments=fragment_text,
                                working_image=_working_rendition_of(library_path, doc_id_for_file),
                            )
                    if _found_lines is None and _page_image is not None and image_path == _page_image.path:
                        # Found (and read) on the page's current image: its lines are carried back to the photograph, the
                        # frame every stored line is in (`media/current_image.py`).
                        result = _page_image.geometry_to_photograph(result)
                    if page_index is not None:
                        result = result.model_copy(
                            update={
                                "metadata": {
                                    **result.metadata,
                                    "pdf_page_render": {
                                        "page_index": page_index,
                                        "dpi": _KRAKEN_PDF_RENDER_DPI,
                                    },
                                },
                                "boxes": [
                                    box.model_copy(update={"page_index": page_index})
                                    for box in result.boxes
                                ],
                            }
                        )
                    return result

                if file_path.lower().endswith(".pdf"):
                    if requested_page_index is not None:
                        # Per-page fan-out: render THIS page through the
                        # shared seam, segment it, clean up the temp render.
                        _kraken_tmp_path = await asyncio.to_thread(
                            _render_pdf_page_to_temp_png,
                            file_path,
                            requested_page_index,
                        )
                        try:
                            page_geometry = await _kraken_process_image(
                                _kraken_tmp_path, page_index=requested_page_index
                            )
                        finally:
                            Path(_kraken_tmp_path).unlink(missing_ok=True)
                        text = page_geometry.text
                        parsed = text
                    else:
                        # Whole multi-page PDF selected as one document, no
                        # page fan-out yet: follow the Apple/LLM branches'
                        # own answer to this (#2215/#4892) — process every
                        # page and populate per_page_texts/per_page_geometries
                        # so the SAME generic _propagate_to_page_children
                        # path below fans them out to page child documents,
                        # rather than writing one combined blob onto the
                        # parent PDF.
                        with _PDF_RENDER_LOCK:
                            _kraken_cg_images, _kraken_num_pages = (
                                _batch_render_pdf_pages_to_cgimages(
                                    file_path, dpi=_KRAKEN_PDF_RENDER_DPI
                                )
                            )
                        per_page_texts = []
                        per_page_geometries = []
                        for _kp_idx in range(_kraken_num_pages):
                            if _kraken_cg_images[_kp_idx] is None:
                                per_page_texts.append("")
                                per_page_geometries.append(None)
                                continue
                            _kp_img = flatten_for_opaque_format(
                                _cgimage_to_pil_image(_kraken_cg_images[_kp_idx])
                            )
                            _kp_fd, _kp_tmp_path = tempfile.mkstemp(suffix=".png")
                            os.close(_kp_fd)
                            _kp_img.save(_kp_tmp_path, format="PNG")
                            try:
                                _kp_geometry = await _kraken_process_image(
                                    _kp_tmp_path, page_index=_kp_idx, onto_page=False
                                )
                            finally:
                                Path(_kp_tmp_path).unlink(missing_ok=True)
                            per_page_texts.append(_kp_geometry.text)
                            per_page_geometries.append(_kp_geometry)
                        text = "\n\n".join(t for t in per_page_texts if t)
                        parsed = text
                else:
                    page_geometry = await _kraken_process_image(
                        file_path, page_index=None  # the page's current image (`_page_image`)
                    )
                    text = page_geometry.text
                    parsed = text
            else:
                logger.info(f"LLM Vision: {Path(file_path).name}")
                # Check if we should use HF Inference API for thinking models
                from fichero_server.llm import (
                    is_thinking_model,
                    vision_inference_api,
                    parse_thinking_response,
                )

                # #2215 — whole-PDF, no per-page fan-out: process every page
                # so per_page_texts is populated and _propagate_to_page_children
                # can write each page's text to its page child document.
                # When the workflow has already expanded to page children
                # (requested_page_index is not None), fall through to the
                # single-page path which writes directly to the page child doc.
                if file_path.lower().endswith(".pdf") and requested_page_index is None:
                    _llm_multipage = True
                    try:
                        from fichero_server.media.pdf_render import PdfPages

                        with PdfPages(file_path) as _fd:
                            _llm_num_pages = _fd.count
                    except Exception:
                        try:
                            _, _llm_num_pages = _render_pdf_page_to_cgimage(file_path, 0)
                        except Exception:
                            _llm_num_pages = 1
                    logger.info(
                        "LLM Vision PDF: processing all %d pages of %s",
                        _llm_num_pages,
                        Path(file_path).name,
                    )
                    _llm_page_texts: list[str] = []
                    _llm_page_geometries: list[OCRGeometryResult | None] = []
                    _llm_page_thinking: list[str | None] = []
                    _llm_page_finish: list[str | None] = []
                    _llm_page_errors: dict[int, BaseException] = {}
                    for _page_idx in range(_llm_num_pages):
                        _page_finish_now: str | None = None
                        try:
                            _page_uri = await _pdf_page_to_data_uri_async(
                                file_path,
                                page_index=_page_idx,
                                max_dimension=max_image_dimension,
                            )
                            refuse_empty_image(_page_uri, effective_config, file_path)
                            if is_thinking_model(effective_config.model):
                                _raw = await _vision_resilient(
                                    lambda: vision_inference_api(
                                        images=[_page_uri],
                                        prompt=final_prompt,
                                        model=effective_config.model,
                                        api_key=effective_config.api_key,
                                        temperature=effective_config.temperature,
                                        max_tokens=effective_config.max_tokens,
                                    )
                                )
                                _ans, _thk = parse_thinking_response(_raw)
                                if _thk:
                                    logger.info("Thinking (page %d): %s...", _page_idx, _thk[:100])
                                _llm_page_texts.append(str(_ans or ""))
                                _llm_page_thinking.append(_thk or None)
                                _llm_page_finish.append(_page_finish_now)
                                # Geometries stay index-aligned with texts: this branch captures none.
                                _llm_page_geometries.append(
                                    _llm_geometry_unavailable(
                                        effective_config,
                                        return_boxes=_boxes_requested,
                                        reason=(
                                            "thinking-model inference path "
                                            "captures no geometry"
                                        ),
                                    )
                                )
                            else:
                                _pt = await _vision_resilient(
                                    lambda: vision(
                                        images=[_page_uri],
                                        prompt=final_prompt,
                                        config=effective_config,
                                        language=language,
                                        recognition_only_ok=(
                                            tool_config.supports_apple_vision
                                        ),
                                    )
                                )
                                _payload = _pt if isinstance(_pt, str) else ""
                                _page_finish_now = finish_reason_of(_pt)
                                if _boxes_requested:
                                    _page_text, _geometry = (
                                        _return_boxes_text_and_geometry(
                                            _payload,
                                            llm_config=effective_config,
                                            page_index=_page_idx,
                                        )
                                    )
                                    _llm_page_geometries.append(_geometry)
                                    _llm_page_texts.append(_page_text)
                                    _llm_page_thinking.append(None)
                                    _llm_page_finish.append(_page_finish_now)
                                else:
                                    _llm_page_geometries.append(
                                        _llm_geometry_unavailable(
                                            effective_config,
                                            return_boxes=_boxes_requested,
                                            reason=_boxes_unsupported_reason,
                                        )
                                    )
                                    _llm_page_texts.append(_payload)
                                    _llm_page_thinking.append(None)
                                    _llm_page_finish.append(_page_finish_now)
                        except (ProviderRateLimitedError, EmptyImageRefused):
                            # #2543: breaker is OPEN for this provider — abort
                            # the per-page loop and fail this file fast rather
                            # than silently emitting empty pages. Propagates to
                            # the per-file handler, which records the loud error. #8113: so does an empty page image.
                            raise
                        except Exception as _pe:
                            logger.warning(
                                "LLM Vision: page %d of %s failed: %s",
                                _page_idx, Path(file_path).name, _pe,
                            )
                            _llm_page_errors[_page_idx] = _pe
                            _llm_page_texts.append("")
                            _llm_page_thinking.append(None)
                            _llm_page_finish.append(_page_finish_now)
                            _llm_page_geometries.append(
                                _llm_geometry_unavailable(
                                    effective_config,
                                    return_boxes=_boxes_requested,
                                    reason=(
                                        f"page {_page_idx} failed before "
                                        f"geometry could be captured: {_pe}"
                                    ),
                                )
                            )
                    if postprocess_text is not None:
                        # #4329: sanitize per PAGE (the per-page artifacts are
                        # what render); the combined text below is only the
                        # node's text port.
                        _llm_page_texts = [
                            postprocess_text(t) if (t or "").strip() else t
                            for t in _llm_page_texts
                        ]
                    per_page_texts = _llm_page_texts
                    per_page_geometries = _llm_page_geometries
                    per_page_thinking = _llm_page_thinking
                    # Index-aligned with the pages, like the thinking: a page that failed has no reason.
                    per_page_finish = _llm_page_finish
                    for _fi, _fe in failed_pages(_llm_page_texts, _llm_page_finish, _llm_page_errors).items():
                        _fk = classify_vision_failure(_fe) if _fe else VISION_ERROR_REFUSAL
                        per_page_failures.append({"page": _fi + 1, "error_kind": _fk, "error": f"page {_fi + 1} of {Path(file_path).name} [{_fk}]: {describe_vision_failure(_fk)}; the other pages are kept"})
                        notes.append(per_page_failures[-1]["error"])
                        _log_vision_warning(notes[-1], file_path)
                    _parts: list[str] = []
                    for _i, _t in enumerate(per_page_texts):
                        if _t:
                            if _llm_num_pages > 1:
                                _parts.append(f"--- Page {_i + 1} ---")
                            _parts.append(_t)
                    text = "\n\n".join(_parts)
                    parsed = parse_output(text, output_format, output_options)
                else:
                    # Single page (per-page fan-out) or non-PDF.
                    # #670: PDFs must be rendered to a raster PNG before being
                    # sent to the vision LLM.  file_to_data_uri only handles
                    # standard image formats; passing a raw PDF produces either
                    # a crash, a mis-labelled MIME type, or unreadable bytes.
                    if file_path.lower().endswith(".pdf"):
                        _pdf_page_idx = requested_page_index  # not None: per-page fan-out
                        logger.info(
                            "LLM Vision PDF: rendering page %d of %s",
                            _pdf_page_idx,
                            Path(file_path).name,
                        )
                        image_uri = await _pdf_page_to_data_uri_async(
                            file_path,
                            page_index=_pdf_page_idx,
                            max_dimension=max_image_dimension,
                        )
                    else:
                        # A page the recipe prepared is read from its prepared
                        # rendition, the page's own frame (#5580).
                        image_uri = await file_to_data_uri_async(
                            file_path,  # the page's current image (`_page_image`)
                            max_dimension=max_image_dimension,
                        )

                    refuse_empty_image(image_uri, effective_config, file_path)

                    if is_thinking_model(effective_config.model):
                        # Use Inference API for thinking models
                        logger.info(
                            f"Using HF Inference API for thinking model: {effective_config.model}"
                        )
                        try:
                            text = await _vision_resilient(
                                lambda: vision_inference_api(
                                    images=[image_uri],
                                    prompt=final_prompt,
                                    model=effective_config.model,
                                    api_key=effective_config.api_key,
                                    temperature=effective_config.temperature,
                                    max_tokens=effective_config.max_tokens,
                                )
                            )

                            # Parse thinking response
                            answer, thinking = parse_thinking_response(text)

                            # Log thinking process if present
                            if thinking:
                                logger.info(f"Model thinking process: {thinking[:200]}...")
                                page_thinking_single = thinking

                            # Use answer for further processing
                            parsed = parse_output(answer, output_format, output_options)

                        except Exception as e:
                            logger.error(f"HF Inference API failed: {e}")
                            raise
                    else:
                        # Use standard LangChain router for regular models
                        text = await _vision_resilient(
                            lambda: vision(
                                images=[image_uri],
                                prompt=final_prompt,
                                config=effective_config,
                                language=language,
                                recognition_only_ok=(
                                    tool_config.supports_apple_vision
                                ),
                            )
                        )
                        _finish_reason, _diagnostics = finish_reason_of(text), diagnostics_of(text)
                        # Parse output according to format
                        parsed = parse_output(text, output_format, output_options)
                    if _boxes_requested:
                        text, page_geometry = _return_boxes_text_and_geometry(
                            text,
                            llm_config=effective_config,
                            page_index=requested_page_index,
                        )
                        if _page_image is not None:  # the model's fractions are of the image it was sent: carried to the photograph
                            page_geometry = _page_image.geometry_to_photograph(page_geometry)
                        parsed = parse_output(text, output_format, output_options)
                    else:
                        # #4309: no geometry from this pass — say WHY on the
                        # artifact rather than leaving the field null, which
                        # the overlay cannot tell apart from a blank page.
                        page_geometry = _llm_geometry_unavailable(
                            effective_config,
                            return_boxes=_boxes_requested,
                            reason=_boxes_unsupported_reason,
                        )

            # Apply reference matching
            if reference_values:
                parsed = apply_reference_matching(parsed, reference_values)

            # Empty-response retry: one quick retry recovers most empties from provider load; still empty, fail the file rather
            # than save an empty Transcription (#837). `[sin texto]` is the prompt's no-text token, a real result.
            # Not for _llm_multipage (its pages failed individually). Carries WHY it failed onto the error payload as `error_kind`.
            _empty_failure_kind: str | None = VISION_ERROR_REFUSAL if re.search("content_filter|refus", finish_reason_of(text) or "", re.I) else None
            _empty_failure_detail: str | None = None
            # An empty transcript is a FAILURE only for the LLM path. Apple OCR
            # and Kraken segmentation both legitimately produce empty text (a
            # blank page; a segmenter that reads nothing), so neither triggers
            # the LLM retry.
            if not (text or "").strip() and vision_mode not in ("apple", "kraken") and not _llm_multipage and image_uri is not None and not _empty_failure_kind:
                logger.warning(
                    f"Vision LLM returned empty for {Path(file_path).name}; "
                    f"retrying once before declaring failure"
                )
                # Built BEFORE the try so the final attempt in the except
                # handler cannot trip over an unbound name.
                retry_config = dataclasses.replace(
                    effective_config,
                    max_tokens=max(8192, effective_config.max_tokens * 2),
                    reasoning_effort="disabled",
                )
                try:
                    # A reasoning model can burn its whole ceiling in the reasoning channel and hand back EMPTY content
                    # (qwen3.6-plus, 2026-08-24: output = max_tokens exactly), so the retry raises the ceiling and asks for
                    # the least reasoning the model allows (`llm/reasoning_policy.py`: off, or its lowest effort where
                    # reasoning is mandatory, #8297). A genuinely empty page still comes back empty and fails below.
                    text = await _vision_resilient(
                        lambda: vision(
                            images=[image_uri],
                            prompt=final_prompt,
                            config=retry_config,
                            language=language,
                            recognition_only_ok=(
                                tool_config.supports_apple_vision
                            ),
                        )
                    )
                    _finish_reason, _diagnostics = finish_reason_of(text), diagnostics_of(text)
                    parsed = parse_output(text, output_format, output_options)
                    if reference_values:
                        parsed = apply_reference_matching(parsed, reference_values)
                except ProviderRateLimitedError:
                    # #2543: breaker opened during the empty-response retry —
                    # fail this file fast instead of saving an empty result.
                    raise
                except Exception as retry_exc:
                    _empty_failure_kind = classify_vision_failure(retry_exc)
                    _empty_failure_detail = str(retry_exc)
                    logger.warning(
                        "Retry failed for %s [%s]: %s",
                        Path(file_path).name,
                        _empty_failure_kind,
                        retry_exc,
                    )
                    # ONE more attempt, and only for timeout-shaped failures.
                    # A refusal repeats; a rate limit is the breaker's job. A
                    # timeout is the one failure plausibly about the network,
                    # and it is the one Daniel kept losing whole pages to.
                    if is_retryable_vision_failure(_empty_failure_kind):
                        await asyncio.sleep(_EMPTY_RETRY_BACKOFF_SECONDS)
                        logger.warning(
                            "Timed-out vision call for %s; one final attempt "
                            "after %.1fs backoff",
                            Path(file_path).name,
                            _EMPTY_RETRY_BACKOFF_SECONDS,
                        )
                        try:
                            text = await _vision_resilient(
                                lambda: vision(
                                    images=[image_uri],
                                    prompt=final_prompt,
                                    config=retry_config,
                                    language=language,
                                    recognition_only_ok=(
                                        tool_config.supports_apple_vision
                                    ),
                                )
                            )
                            _finish_reason, _diagnostics = finish_reason_of(text), diagnostics_of(text)
                            parsed = parse_output(
                                text, output_format, output_options
                            )
                            if reference_values:
                                parsed = apply_reference_matching(
                                    parsed, reference_values
                                )
                            _empty_failure_kind = None
                            _empty_failure_detail = None
                        except ProviderRateLimitedError:
                            raise
                        except Exception as final_exc:
                            _empty_failure_kind = classify_vision_failure(
                                final_exc
                            )
                            _empty_failure_detail = str(final_exc)
                            logger.warning(
                                "Final vision attempt failed for %s [%s]: %s",
                                Path(file_path).name,
                                _empty_failure_kind,
                                final_exc,
                            )

            # #4329: markup tools sanitize/validate the model output BEFORE
            # anything is saved or rendered. A postprocess raise fails this
            # file loudly (recorded per-file below) — never a bad artifact.
            if (
                postprocess_text is not None
                and not _llm_multipage  # multipage already sanitized per page
                and (text or "").strip()
            ):
                try:
                    text = postprocess_text(text)
                except TranscriptionCommentaryError:
                    # The thinking preamble asked the model to delimit its
                    # reasoning and answer after it — a protocol weak models
                    # fail wholesale (gemini-3.1-flash-lite: 11/12 files,
                    # Ann's paleography run 2026-08-24, everything inside an
                    # unclosed <think>). The refusal is correct; the RECOVERY
                    # is to drop the preamble and let the model just answer.
                    # One retry, sanitized again — still commentary → the
                    # original loud failure stands.
                    if not thinking_preamble or image_uri is None:
                        raise
                    logger.warning(
                        "Transcription came back reasoning-only for %s; "
                        "retrying once WITHOUT the thinking preamble",
                        Path(file_path).name,
                    )
                    bare_prompt = final_prompt[len(thinking_preamble):]
                    text = await _vision_resilient(
                        lambda: vision(
                            images=[image_uri],
                            prompt=bare_prompt,
                            config=effective_config,
                            language=language,
                            recognition_only_ok=(
                                tool_config.supports_apple_vision
                            ),
                        )
                    )
                    _finish_reason, _diagnostics = finish_reason_of(text), diagnostics_of(text)
                    text = postprocess_text(text)
                parsed = parse_output(text, output_format, output_options)
                if reference_values:
                    parsed = apply_reference_matching(parsed, reference_values)

            # Apple as a line FINDER keeps no text on purpose: its lines are the output, so empty text is not "no
            # text found" (`source.recipe.apple-finds-lines-on-print`).
            _lines_found_without_text = not keep_text and bool(
                (page_geometry and page_geometry.boxes)
                or any(g and g.boxes for g in per_page_geometries or [])
            )
            if (not (text or "").strip() and not _lines_found_without_text
                    and (vision_mode == "apple" or _resolved_provider == "apple")):
                # Apple's text recognition found no text on the page: that is what it found, not a failed read,
                # and reading again would find the same nothing (`source.recipe.no-text-found-is-not-a-failure`,
                # #5668: a run counted blank versos as failed reads and offered to read them again).
                notes.append("Apple's text recognition found no text on this page")
                results.append({"file": file_path, "text": "", "value": ""})
                texts.append("")
                values.append(None)
                return _outcome()

            # A model asked to read Kraken's lines that answered for none of them wrote nothing: a failure too (#8297).
            _no_line_answered = (page_geometry.metadata.get("partial_read") if vision_mode == "kraken" and page_geometry is not None
                                 and page_geometry.metadata.get("lines_read") == 0 else None)
            if not (text or "").strip() and (vision_mode != "kraken" or _no_line_answered) and not _lines_found_without_text:
                # Kraken is a SEGMENTER: it reads nothing, so empty text is the
                # expected result, not a failed transcription — its baseline/
                # polygon geometry (page_geometry) is what this run produces and
                # gets saved below. Every other mode treats empty text as a
                # failure.
                #
                # Name the failure instead of guessing at it. `error_kind` is
                # the machine-readable half (the UI groups per-model failure
                # chips by it); the sentence is the operator-readable half.
                error_kind = _empty_failure_kind or classify_vision_failure(None)
                msg = (
                    f"Vision LLM returned no transcription for "
                    f"{Path(file_path).name} after retries [{error_kind}]: {f'{_no_line_answered}; ' if _no_line_answered else ''}"
                    f"{describe_vision_failure(error_kind, detail=_empty_failure_detail)}"
                    f"{f' (finish reason: {_finish_reason})' if _finish_reason else ''}. " f"{diagnostics_words(_diagnostics, file_path, requested_page_index, image_uri)}"
                    f"Model {effective_config.model}, provider {effective_config.provider}. No transcription artifact saved."
                )
                logger.warning(msg)
                _log_vision_warning(msg, file_path)
                results.append(
                    {
                        "file": file_path,
                        "text": "",
                        "value": "",
                        "error": msg,
                        "error_kind": error_kind, **({"lines_read": 0} if _no_line_answered else {}),
                    }
                )
                texts.append("")
                values.append(None)
                return _outcome()

            # Boxes were the POINT of this run, not a decoration on a
            # transcription (Daniel, 2026-09-07 — Detect Regions VLM passes
            # force_return_boxes=True; a plain transcribe with return_boxes does
            # NOT, so its salvaged transcript is still kept below). A paid model
            # call came back, and not one parseable box came out of it. Never
            # report that as success: surface it loudly with the reason and a
            # snippet of what the model actually returned, and do NOT save a
            # boxless "regions" artifact that reads as a page with no text on it.
            if force_return_boxes and _boxes_requested:
                _boxes_geoms = per_page_geometries or (
                    [page_geometry] if page_geometry is not None else []
                )
                if _boxes_geoms and not any(
                    g is not None and g.boxes for g in _boxes_geoms
                ):
                    _reason = next(
                        (
                            g.metadata.get(GEOMETRY_REASON_KEY)
                            for g in _boxes_geoms
                            if g is not None and g.metadata.get(GEOMETRY_REASON_KEY)
                        ),
                        "the reply contained no parseable bounding boxes",
                    )
                    _snippet = " ".join((text or "").split())[:400]
                    msg = (
                        f"Detect Regions (VLM) called "
                        f"{getattr(effective_config, 'provider', 'unknown')}/"
                        f"{getattr(effective_config, 'model', 'unknown')} on "
                        f"{Path(file_path).name} and it replied "
                        f"({len(text or '')} chars) but produced NO parseable "
                        f"regions — {_reason}. Nothing was saved; the call still "
                        f"cost money. Reply snippet: {_snippet!r}"
                    )
                    logger.warning(msg)
                    _log_vision_warning(msg, file_path)
                    results.append(
                        {
                            "file": file_path,
                            "text": "",
                            "value": None,
                            "error": msg,
                            "error_kind": VISION_ERROR_NO_BOXES,
                        }
                    )
                    texts.append("")
                    values.append(None)
                    return _outcome()

            # A model's read is checked before it lands (#5522); a flagged read lands marked, never as the page's text.
            # Only a MODEL's read is checked: a text layer or Apple/Kraken recognition does not loop.
            _model_read = not pdf_layer_used and (
                vision_mode == "llm"
                or (vision_mode == "kraken" and lines_read_by == "model" and not kraken_recognition_model)
            )
            _read_flag: dict | None = None
            _page_flags: list[dict | None] | None = None
            _expected = await asyncio.to_thread(expected_script, library_path, doc_id_for_file, reading_kind=tool_config.reading_kind, target_language=tool_config.target_language) if _model_read and (tool_config.reading_kind or tool_config.artifact_type == "transcription") else None
            if _model_read:
                _reader = _reader_label(vision_mode, effective_config, kraken_recognition_model, lines_read_by)[1]
                if per_page_texts and requested_page_index is None:
                    _page_flags = [
                        _flag_for_read(
                            _pt_text,
                            finish_reason=per_page_finish[_pi] if per_page_finish and _pi < len(per_page_finish) else None,
                            geometry=per_page_geometries[_pi] if per_page_geometries and _pi < len(per_page_geometries) else None,
                            line_count=None,
                            model=_reader, expected_script=_expected,
                        )
                        for _pi, _pt_text in enumerate(per_page_texts)
                    ]
                    for _pi, _pf in enumerate(_page_flags):
                        if _pf is not None:
                            _note = f"{_pf['reason']} on page {_pi + 1} of {Path(file_path).name}; kept the earlier reading"
                            notes.append(_note)
                            _log_vision_warning(_note, file_path)
                    if not any(_page_flags):
                        _page_flags = None
                else:
                    if vision_mode == "kraken" and page_geometry is not None:
                        _lines = page_geometry.metadata.get("lines_found")
                        if _partial := page_geometry.metadata.get("partial_read"):  # lines read of lines found (#8297)
                            notes.append(f"{_partial} on {_page_label(_preloaded_doc, file_path)}")
                            _log_vision_warning(notes[-1], file_path)
                    elif save_to_db and library_path and doc_id_for_file:
                        _lines = await asyncio.to_thread(_page_lines, library_path, doc_id_for_file)
                    else:
                        _lines = None
                    _read_flag = _flag_for_read(
                        text, finish_reason=_finish_reason, geometry=page_geometry,
                        line_count=_lines if isinstance(_lines, int) else None, model=_reader, expected_script=_expected,
                    )
                    if _read_flag is not None:
                        _kept = (
                            "kept the earlier reading" if (existing_text or "").strip()
                            else "the page keeps no text from it"
                        )
                        _note = f"{_read_flag['reason']} on {_page_label(_preloaded_doc, file_path)}; {_kept}"
                        notes.append(_note)
                        _log_vision_warning(_note, file_path)

            result = {"file": file_path, "text": text, "value": parsed}
            if _read_flag is not None:
                result[READ_FLAG_KEY] = _read_flag
                result["warning"] = notes[-1]
                if failure_of(_read_flag):  # a confident wrong script fails the page; every other flag stays a warning
                    result.update(error=_read_flag["reason"], error_kind=WRONG_SCRIPT)
            if _page_flags is not None:
                result["page_read_flags"] = _page_flags
            if per_page_failures:
                result["page_failures"] = per_page_failures
                # the warning is the first failed page, never a later unrelated note
                result.setdefault("warning", per_page_failures[0]["error"])

            # Episode ledger (2026-08-12, episode-capture program): one
            # training-grade record per model exchange — per page on the
            # whole-PDF path, one for a single-page/image call. Library and
            # run identity ride the contextvars the builder set; recording
            # is auxiliary by contract, so a failure here is loud but never
            # fails the file.
            _ep_single_id: str | None = None
            _ep_page_ids: list[str | None] = []
            try:
                from fichero_server.observability import episodes

                _ep_doc_id = resolve_path_to_doc(path_to_doc, file_path)
                _ep_model = {
                    "provider": _reader_label(vision_mode, effective_config, kraken_recognition_model, lines_read_by)[0],
                    "model": _reader_label(vision_mode, effective_config, kraken_recognition_model, lines_read_by)[1],
                    "temperature": getattr(effective_config, "temperature", None),
                    "use_case": tool_config.artifact_type,
                }
                if per_page_texts and requested_page_index is None:
                    for _ep_idx, _ep_text in enumerate(per_page_texts):
                        _ep_page_ids.append(episodes.record(
                            subject={
                                "document_id": _ep_doc_id,
                                "file": file_path,
                                "page_index": _ep_idx,
                            },
                            model=_ep_model,
                            exchange={
                                "prompt": final_prompt,
                                "output": _ep_text,
                                "thinking": (
                                    per_page_thinking[_ep_idx]
                                    if per_page_thinking
                                    and _ep_idx < len(per_page_thinking)
                                    else None
                                ),
                            },
                        ))
                else:
                    _ep_single_id = episodes.record(
                        subject={
                            "document_id": _ep_doc_id,
                            "file": file_path,
                            "page_index": requested_page_index,
                        },
                        model=_ep_model,
                        exchange={
                            "prompt": final_prompt,
                            "output": text,
                            "thinking": page_thinking_single,
                        },
                    )
            except Exception as exc:
                logger.error("episode recording failed for %s: %s", file_path, exc)

            # Save to database
            if save_to_db and library_path:
                # Persist single-page thinking on the artifact's data so the
                # run is investigable after the fact (per-node capture,
                # 2026-08-11). The multipage path threads per_page_thinking
                # into _propagate_to_page_children instead.
                # Distinct name: assigning to `artifact_data` here would make
                # it local to this closure and UnboundLocalError every read
                # above (the parameter lives in the enclosing scope).
                effective_artifact_data = artifact_data
                if _page_image is not None:  # what the model was sent: the skip-if-done cache and the line resume compare it (#6296)
                    effective_artifact_data = {**(artifact_data or {}), IMAGE_READ: _page_image.signature, IMAGE_KIND: _page_image.kind}
                if page_thinking_single:
                    effective_artifact_data = {
                        **(effective_artifact_data or {}),
                        "thinking": page_thinking_single,
                    }
                # Provenance join (2026-08-12, Daniel: "can we click on an
                # artifact and see how it was produced?"): the artifact
                # carries its episode's id, so the inspector resolves the
                # exact model call — prompt, thinking, timing — in one hop.
                if _ep_single_id:
                    effective_artifact_data = {
                        **(effective_artifact_data or {}),
                        "episode_id": _ep_single_id,
                    }
                # A flagged read lands marked, and writes nothing onto the page (#5522).
                _save_tool_config = tool_config
                if _read_flag is not None:
                    effective_artifact_data = {**(effective_artifact_data or {}), READ_FLAG_KEY: _read_flag}
                    _save_tool_config = dataclasses.replace(
                        tool_config, update_page_content=False, trigger_embedding=False, reading_kind=None,
                        attribute_key=None,
                    )
                # The model's answer, parsed and matched to the step's choices, is what an attribute
                # tool writes onto the node (#5600); the artifact keeps the raw answer.
                _attribute_value = parsed if _save_tool_config.attribute_key else None
                # Set proper provider/model labels for local processing
                save_config = effective_config
                if pdf_layer_used:
                    save_config = LLMConfig(provider="pdf_text", model="pdf-text-layer")
                elif vision_mode in ("apple", "kraken"):
                    # LLMConfig is already imported at the top of process_vision
                    # (closure scope); a local re-import here would shadow it and
                    # break the pdf_text branch above (referenced-before-assign).
                    # Kraken's result is Kraken's, never the default vision model's (#5387).
                    _p, _m = _reader_label(vision_mode, effective_config, kraken_recognition_model, lines_read_by)
                    save_config = LLMConfig(provider=_p, model=_m)

                # Read onto the page's own lines (#5487): the words become readings on the
                # working pass's lines, written once the artifact (the reader's page text,
                # naming who read it) is saved; the artifact keeps no second copy of the
                # lines, so no second line pass is made.
                from fichero_server.llm.working_lines import READ_ONTO_PASS

                _onto_pass = (
                    page_geometry.metadata.get(READ_ONTO_PASS)
                    if vision_mode == "kraken" and page_geometry is not None and _segment_target is None
                    else None
                )
                if _onto_pass:
                    effective_artifact_data = {**(effective_artifact_data or {}), READ_ONTO_PASS: _onto_pass}

                def _write_onto_lines(saved_artifact_id: str) -> None:
                    from fichero_server.db import db_manager as _dbm
                    from fichero_server.llm.working_lines import (
                        CHARACTER_FACT_KEYS,
                        NO_WRITING_KEY,
                        cut_words_after_read,
                        mark_no_writing,
                        mark_unread_reasons,
                        write_readings,
                    )

                    _flagged = [b for b in page_geometry.boxes
                                if b.metadata.get("segment_id") and READ_FLAG_KEY in b.metadata]
                    if _flagged:
                        logger.info("%d lines on %s flagged by the check", len(_flagged), doc_id_for_file)
                    for b in _flagged:
                        logger.debug("line left without a reading: %s on %s — the check flagged its reading (%s)",
                                     b.metadata["segment_id"], doc_id_for_file, b.metadata[READ_FLAG_KEY].get("kind"))
                    mark_no_writing(_dbm.get_database(library_path), page_geometry.metadata.get(NO_WRITING_KEY) or [],
                                    model=page_geometry.model, run_id=task_id, library_path=library_path)
                    # A line the model refused, or answered with text that is not a reading, says why (#5894).
                    mark_unread_reasons(_dbm.get_database(library_path),
                                        page_geometry.metadata.get("lines_unanswered") or {},
                                        run_id=task_id, library_path=library_path)

                    # A line whose read the checker flagged (#5522) gets no reading: it
                    # would otherwise count over a better one.
                    write_readings(
                        _dbm.get_database(library_path), document_id=doc_id_for_file,
                        readings=[(b.metadata["segment_id"], b.text, b.confidence,
                                   {key: b.metadata[key] for key in CHARACTER_FACT_KEYS if b.metadata.get(key)})
                                  for b in page_geometry.boxes
                                  if b.metadata.get("segment_id") and READ_FLAG_KEY not in b.metadata],
                        artifact_id=saved_artifact_id, run_id=task_id or f"read-a-line:{saved_artifact_id}",
                        library_path=library_path,
                    )
                    # Lines Kraken read with character positions are cut into words by themselves (owner 2026-11-13).
                    cut_words_after_read(
                        _dbm.get_database(library_path), doc_id_for_file,
                        [b.metadata["segment_id"] for b in page_geometry.boxes
                         if b.metadata.get("segment_id") and b.metadata.get("char_positions")
                         and READ_FLAG_KEY not in b.metadata],
                        run_id=task_id, library_path=library_path,
                    )

                # #2249/#2395: when per_page_texts is populated (whole-PDF path) and
                # the current doc is the parent (path_to_doc has its path, so
                # page children haven't been expanded yet by sources.py), route
                # per-page texts directly to page-child artifacts and skip
                # writing the concatenated transcript to the parent artifact.
                # Falls back to the parent artifact when no page children exist
                # (PDFs not yet ingested with per-page expansion).
                # Guard: only trigger whole-PDF propagation when ALL pages were
                # processed (requested_page_index is None). In per-page fan-out
                # mode (requested_page_index is set), per_page_texts has exactly
                # one element but it belongs to the focused page — running
                # _propagate_to_page_children would write that page's text to
                # page child #1 (index 0) regardless of the actual page, clobbering
                # sibling content. Instead fall through to save_artifact with
                # doc_id_for_file (the page child's own ID). (#2395/#2396)
                _whole_pdf_parent = None
                if per_page_texts and requested_page_index is None:
                    _whole_pdf_parent = resolve_path_to_doc(path_to_doc, file_path)
                    if (
                        not _whole_pdf_parent
                        and library_path
                        and len(per_page_texts) > 1
                    ):
                        # #2523 backstop: the per-page `documents` port was not
                        # wired into this node (path_to_doc is empty), so the
                        # parent can't be found in the map. Resolve it straight
                        # from the DB by path so the whole-PDF guard below fires
                        # (split per-page / fail loud) instead of letting
                        # save_artifact route the combined transcript onto the
                        # parent PDF. Single-page PDFs are left alone — there the
                        # parent IS the page and saving onto it is correct.
                        try:
                            from fichero_server.db import db_manager as _dbm
                            from fichero_server.models import Document as _Document

                            _parent = find_document_by_path(
                                _dbm.get_database(library_path),
                                _Document,
                                file_path,
                            )
                            if _parent is not None:
                                _whole_pdf_parent = _parent.id
                        except Exception as _resolve_exc:
                            logger.warning(
                                "Whole-PDF backstop: could not resolve parent for "
                                "%s by path: %s",
                                file_path,
                                _resolve_exc,
                            )
                if _whole_pdf_parent:
                    page_artifact_ids = await _propagate_to_page_children(
                        _whole_pdf_parent,
                        per_page_texts,
                        library_path,
                        artifact_type=tool_config.artifact_type,
                        llm_config=save_config,
                        page_geometries=per_page_geometries,
                        artifact_data=effective_artifact_data,
                        page_thinking=per_page_thinking,
                        page_episode_ids=_ep_page_ids,
                        page_flags=_page_flags,
                        update_page_content=_tool_writes_page_text,
                    )
                    if page_artifact_ids is None and len(per_page_texts) > 1:
                        # Multi-page PDF with NO page children. Per #2430 /
                        # one-page-at-a-time rule: never write the
                        # concatenated whole-PDF transcript onto the parent. Try
                        # to split on the spot, then re-propagate per-page.
                        try:
                            from fichero_server.db import db_manager as _dbm
                            from fichero_server.importers.ingest import _create_pdf_page_children
                            from fichero_server.models import Document as _Document

                            _db = _dbm.get_database(library_path)
                            _parent_doc = _db.get(_Document, _whole_pdf_parent)
                            if _parent_doc is not None:
                                # #4395: same reasoning as the sources
                                # backfill — a page split out here is a normal
                                # page and must be searchable.
                                _create_pdf_page_children(
                                    _parent_doc, Path(file_path), _db, auto_embed=True
                                )
                        except Exception as _split_exc:
                            logger.error(
                                "Whole-PDF guard: on-the-spot split failed for "
                                "%s: %s",
                                file_path,
                                _split_exc,
                            )
                        page_artifact_ids = await _propagate_to_page_children(
                            _whole_pdf_parent,
                            per_page_texts,
                            library_path,
                            artifact_type=tool_config.artifact_type,
                            llm_config=save_config,
                            page_geometries=per_page_geometries,
                            artifact_data=effective_artifact_data,
                            page_thinking=per_page_thinking,
                            page_episode_ids=_ep_page_ids,
                            page_flags=_page_flags,
                            update_page_content=_tool_writes_page_text,
                        )
                        if page_artifact_ids is None:
                            # Still unsplittable. FAIL LOUD rather than write a
                            # combined --- Page N --- blob onto the parent PDF
                            # (#2430, no-silent-fallback).
                            raise ValueError(
                                f"Per-page transcription guard: PDF "
                                f"{Path(file_path).name} has {len(per_page_texts)} "
                                f"pages but could not be split into page children; "
                                f"refusing to write a combined transcript onto the "
                                f"parent (one-page-at-a-time, #2430)."
                            )
                        artifact_ids.extend(page_artifact_ids)
                    elif page_artifact_ids is None:
                        # Genuinely single-page PDF (per_page_texts has one entry):
                        # the parent IS the page, so saving the transcript onto it
                        # is correct — no combined blob, no granularity bug.
                        artifact_id = await save_artifact(
                            file_path=file_path,
                            content=text,
                            document_id=doc_id_for_file,
                            library_path=library_path,
                            llm_config=save_config,
                            task_id=task_id,
                            tool_config=_save_tool_config,
                            ocr_geometry=None if _onto_pass else (
                                page_geometry
                                or (
                                    per_page_geometries[0]
                                    if per_page_geometries
                                    else None
                                )
                            ),
                            data=effective_artifact_data,
                            metadata_field=metadata_field,
                            custom_metadata=custom_metadata,
                            document=_preloaded_doc,
                            promote_page_content_only_if_empty=(vision_mode == "kraken"),
                            attribute_value=_attribute_value,
                        )
                        if artifact_id:
                            result["artifact_id"] = artifact_id
                            artifact_ids.append(artifact_id)
                            if _onto_pass:
                                await asyncio.to_thread(_write_onto_lines, artifact_id)
                        else:
                            logger.warning(f"save_artifact returned None for {file_path}")
                    elif isinstance(page_artifact_ids, list):
                        artifact_ids.extend(page_artifact_ids)
                else:
                    artifact_id = await save_artifact(
                        file_path=file_path,
                        content=text,
                        document_id=doc_id_for_file,
                        library_path=library_path,
                        llm_config=save_config,
                        task_id=task_id,
                        tool_config=_save_tool_config,
                        ocr_geometry=None if _onto_pass else page_geometry,
                        data=effective_artifact_data,
                        metadata_field=metadata_field,
                        custom_metadata=custom_metadata,
                        document=_preloaded_doc,
                        promote_page_content_only_if_empty=(vision_mode == "kraken"),
                        attribute_value=_attribute_value,
                    )
                    if artifact_id:
                        result["artifact_id"] = artifact_id
                        artifact_ids.append(artifact_id)
                        if _onto_pass:
                            await asyncio.to_thread(_write_onto_lines, artifact_id)
                    else:
                        logger.warning(f"save_artifact returned None for {file_path}")

            # Save to file
            if save_to_file_flag and library_path:
                output_path = await llm_save_to_file(
                    content=text,
                    data=parsed if isinstance(parsed, dict) else None,
                    library_path=library_path,
                    document_id=doc_id_for_file,
                    file_path=file_path,
                    tool_config=tool_config,
                    output_format=output_format,
                )
                if output_path:
                    output_files.append(output_path)
                    result["output_file"] = output_path

            results.append(result)
            texts.append(text)
            values.append(parsed)
            # A flagged read feeds nothing downstream (#5522): a flagged page's record falls back to
            # the page's own text, and a flagged single read makes no record.
            if _read_flag is None:
                page_records.extend(
                    _build_page_records_for_file(
                        library_path,
                        doc_id_for_file,
                        text,
                        [
                            "" if _page_flags and _pi < len(_page_flags) and _page_flags[_pi] else _t
                            for _pi, _t in enumerate(per_page_texts)
                        ] if per_page_texts else per_page_texts,
                    )
                )

        except RUN_PAUSING_ERRORS:
            raise  # the run is asked to pause (#6671): the page is read again on Continue, not recorded failed
        except ProviderRateLimitedError as e:
            # #2543: the per-provider circuit breaker is OPEN — record a loud,
            # unmistakable per-file error so the run surfaces WHY it stopped
            # transcribing instead of silently burning the remaining files.
            err = failure_text(e)
            msg = (
                f"Vision processing skipped for {Path(file_path).name}: {err}"
            )
            logger.error(msg)
            _log_vision_warning(msg, file_path)
            results.append(
                {"file": file_path, "text": "", "value": None, "error": err}
            )
            texts.append("")
            values.append(None)
        except TypeError as e:
            # A signature mismatch is OUR bug, not a provider failure, and the
            # broad handler below would turn it into an empty page and a
            # warning — every file "processed", nothing transcribed, run green
            # (#4504). #4497 added `language=` to `vision()`; five call doubles
            # did not follow, and the swallow is why that shipped for hours as
            # a passing suite. Provider errors still degrade gracefully; a call
            # we got wrong fails loudly, because there is no fallback that
            # makes a wrong call right.
            if _is_call_signature_error(str(e)):
                logger.error(
                    "Vision call signature mismatch on %s — this is a bug in "
                    "the caller, not the provider: %s",
                    Path(file_path).name,
                    e,
                )
                raise
            err = failure_text(e)
            if _is_non_retriable_provider_error(err):
                msg = f"Vision processing failed for {Path(file_path).name} with non-retriable provider/auth/quota error: {err}"
                logger.error(msg)
                _log_vision_warning(msg, file_path)
            else:
                msg = f"Vision processing failed for {Path(file_path).name}: {err}"
                logger.error(msg)
                _log_vision_warning(msg, file_path)
            results.append(
                {"file": file_path, "text": "", "value": None, "error": err}
            )
            texts.append("")
            values.append(None)
        except (WorkflowCancelled, WorkflowPaused, JobCancelled):
            # Stop and Pause are not failures (#4402): a page stopped or paused while it waited
            # for the lane must end the run as cancelled or paused, not as this file's error.
            raise
        except Exception as e:
            err = failure_text(e)
            err = describe_vision_failure(VISION_ERROR_KEY_REFUSED, detail=err) if classify_vision_failure(e) == VISION_ERROR_KEY_REFUSED else err
            if _is_non_retriable_provider_error(err):
                msg = f"Vision processing failed for {Path(file_path).name} with non-retriable provider/auth/quota error: {err}"
                logger.error(msg)
                _log_vision_warning(msg, file_path)
            else:
                msg = f"Vision processing failed for {Path(file_path).name}: {err}"
                # The traceback too (#5534): a failure whose message was empty left nothing to
                # say where it came from.
                logger.error(msg, exc_info=True)
                _log_vision_warning(msg, file_path)
            results.append(
                {"file": file_path, "text": "", "value": None, "error": err,
                 **_refusal_of(e)}
            )
            texts.append("")
            values.append(None)

        return _outcome()

    # Run the per-file coroutines BOUNDED-CONCURRENTLY (#2539). Each task
    # acquires the shared vision semaphore (builder._get_vision_semaphore,
    # capped at VISION_FAN_OUT_CONCURRENCY) around its WHOLE body — exactly as
    # builder.py wraps each fan-out tool call — so the peak number of
    # simultaneously in-flight vision/LLM calls stays capped even though every
    # file is scheduled. asyncio.gather preserves argument order, so merging the
    # outcomes below keeps results/texts/values/records/artifacts index-aligned
    # to `files`. Files are scheduled in bounded windows so a huge `files` list
    # never materialises an unbounded number of coroutines at once (peak overlap
    # is still the semaphore cap, not the window size).
    from fichero_server.workflows.builder import VISION_FAN_OUT_CONCURRENCY, _get_vision_semaphore, _is_remote_model
    from fichero_server.workflows.builder import vision_slot

    # `_vision_sem` is still the raw semaphore, handed to call_with_breaker so
    # a backed-off file frees its slot during the sleep. The *acquisition*
    # below goes through `vision_slot()` instead, which is re-entrant: when
    # process_vision runs inside a fan-out branch the builder already holds
    # this branch's slot, and re-acquiring the same non-reentrant semaphore
    # deadlocked the whole run (#4553).
    _vision_sem = _get_vision_semaphore()
    activity_db_path = None
    if library_path:
        from fichero_server.db import db_manager

        # Activity attribution is auxiliary: get_database() raises
        # LibraryNotFoundError (an OSError) for a missing library (#5136),
        # so a bad/fake path (tests, races) must degrade to unscoped
        # activity with a loud log — never crash the transcription fan-out.
        try:
            activity_db_path = str(db_manager.get_database(library_path).path)
            # A path that does not exist on disk is not a library db —
            # get_database() CREATES real ones, so the only way here is a
            # test double (a MagicMock db_manager stringifies its .path repr,
            # and the activity tracker then CREATED a junk file literally
            # named "<MagicMock name='db_manager.get_database().path' …>" in
            # the CWD — the repo-root polluter, task #14). Degrade to
            # unscoped, same contract as the OSError arm.
            if not Path(activity_db_path).exists():
                logger.error(
                    "activity scoping: resolved db path %s does not exist — "
                    "files will log unscoped",
                    activity_db_path,
                )
                activity_db_path = None
        except OSError as exc:
            logger.error(
                "activity scoping: library db unavailable at %s (%s) — "
                "files will log unscoped",
                library_path,
                exc,
            )

    # Kraken reads one page at a time (its own lock already serialises the reading; this stops four pages at once
    # loading and decoding images beside it, #5846).
    _page_gate = one_page_at_a_time(vision_mode)
    # A hosted model's page takes a remote slot and never waits on Kraken's memory gate (`vision_slot(remote=)`).
    _remote = vision_mode != "kraken" and _is_remote_model(llm_config)
    if vision_mode == "kraken":
        note_who_started_the_run(task_id, library_path)

    async def _run_one(file_index: int, file_path: str) -> dict:
        activity_scope = _vision_activity_db_path.set(activity_db_path)
        try:
            # The page gate first, so a page waiting for Kraken does not hold a vision slot others could use.
            async with _page_gate(), vision_slot(remote=_remote, neural=vision_mode == "apple"):
                return await _process_file(file_index, file_path)
        except TypeError as exc:
            # The inner handler deliberately re-raises a malformed CALL (#4504).
            # This outer net is here so one file's failure cannot abort its
            # siblings — but catching the re-raise here would undo that and
            # restore the silent no-op one level up, which is exactly how the
            # #4497 breakage stayed green. A caller bug is not per-file, it is
            # every file, so isolating it protects nothing and hides everything.
            if _is_call_signature_error(str(exc)):
                raise
            err = failure_text(exc)
            logger.error(
                "Vision per-file task crashed for %s: %s",
                Path(file_path).name,
                err,
            )
            return {
                "results": [
                    {"file": file_path, "text": "", "value": None, "error": err}
                ],
                "texts": [""],
                "values": [None],
                "artifact_ids": [],
                "output_files": [],
                "page_records": [],
            }
        except (WorkflowCancelled, WorkflowPaused, JobCancelled):
            raise  # Stop or Pause, not a crash: see `_process_file`
        except Exception as exc:  # defensive: _process_file already isolates
            # per-file errors via its own try/except, but never let an
            # unexpected escape abort the sibling files.
            if isinstance(exc, RUN_PAUSING_ERRORS) and (node := get_current_node()) and node.run_id:
                # The run is asked to pause (#6671): the page is not a failed page, Continue reads it again.
                raise WorkflowPaused(node.run_id) from exc
            err = failure_text(exc)
            logger.error(
                "Vision per-file task crashed for %s: %s",
                Path(file_path).name,
                err,
            )
            return {
                "results": [
                    {"file": file_path, "text": "", "value": None, "error": err,
                     **_refusal_of(exc)}
                ],
                "texts": [""],
                "values": [None],
                "artifact_ids": [],
                "output_files": [],
                "page_records": [],
            }
        finally:
            _vision_activity_db_path.reset(activity_scope)

    # ENTRY-SCOPED RUNS (2026-08-23): give region nodes their own pixels.
    #
    # `files[i]` is paired POSITIONALLY with `documents[i]`. For a node that is
    # a band of its parent — a diary entry — `files[i]` is the whole page, so
    # running a tool "on the entry" runs it on everything around the entry too.
    #
    # This rewrites the list ELEMENT-WISE. It cannot change the length, and
    # that is the entire reason for its shape: a filter or a comprehension that
    # dropped an entry would shift every later file against its document and
    # mis-pair the whole batch silently. Rewriting in place cannot do that.
    #
    # Anything that is not a region node is left exactly as it was, so the
    # ordinary page path is untouched.
    files = _substitute_region_crops(files, documents, library_path)

    # A bounded pool, not waves: a worker takes the next page as soon as it finishes one (`vision_slot` bounds calls).
    _workers = max(VISION_FAN_OUT_CONCURRENCY * 8, 32)
    _reading_prompts: list[str] = []
    _outcomes: list[dict | None] = [None] * len(files)
    _next = iter(range(len(files)))

    async def _worker() -> None:
        for _i in _next:
            _outcomes[_i] = await _run_one(_i, files[_i])

    await asyncio.gather(*(_worker() for _ in range(min(_workers, len(files)))))
    for _outcome in _outcomes:
        results.extend(_outcome["results"])
        texts.extend(_outcome["texts"])
        values.extend(_outcome["values"])
        artifact_ids.extend(_outcome["artifact_ids"])
        output_files.extend(_outcome["output_files"])
        page_records.extend(_outcome["page_records"])
        notes.extend(_outcome.get("notes") or [])
        if _outcome.get("reading_prompt") and _outcome["reading_prompt"] not in _reading_prompts:
            _reading_prompts.append(_outcome["reading_prompt"])  # every reading run records its prompt (#8408)

    # The deferred page-content write for fan-in documents — see the note where
    # `_fan_in_indices_by_doc` is built. One write per document, joining its
    # files' texts in FILE ORDER, which is the order the tiles were cut in.
    _join_failures: list[str] = []
    if _fan_in_indices_by_doc and library_path and save_to_db:
        # A page with a flagged strip keeps its text (#5522): joining would put the flagged read
        # onto the page through the back door. `results` is one entry per file, like `texts`.
        _flagged_files = {
            i for i, r in enumerate(results) if isinstance(r, dict) and r.get(READ_FLAG_KEY)
        }
        _fan_in_indices_by_doc = {
            doc_id: idxs for doc_id, idxs in _fan_in_indices_by_doc.items()
            if not _flagged_files.intersection(idxs)
        }
        _join_failures = _write_joined_page_content(
            indices_by_doc=_fan_in_indices_by_doc,
            texts=texts,
            library_path=library_path,
        )

    # Check for errors
    errors = [r.get("error") for r in results if r.get("error")]
    error_msg = None
    if errors:
        if len(files) == 1:
            error_msg = errors[0]
        else:
            error_msg = f"{len(errors)}/{len(files)} failed: {errors[0]}"

    # A page whose transcription never reached the database is a FAILED run, even
    # when every file was read successfully — the visible outcome is a page that
    # kept its old text. Kept separate from the per-file count above so the
    # "N/M failed" arithmetic still describes files, not writes.
    if _join_failures:
        joined = "; ".join(_join_failures)
        error_msg = f"{error_msg}; {joined}" if error_msg else joined

    # For single file, return the value directly; for multiple, return list
    single_value = values[0] if len(values) == 1 else values

    # WHAT THIS RUN ACTUALLY DID (2026-08-23). The per-file skip-if-done path
    # already recorded {"cached": True} and the artifact it reused; nothing
    # aggregated it, so a node that reused everything reported the same bare
    # "completed in 0ms" as a node that did the work in no time. Those are
    # different facts and a reader could not tell them apart.
    #
    # A run has to be narratable from its log alone — Daniel re-ran a page,
    # saw 0ms, and had no way to learn whether anything happened.
    _reused = [r for r in results if isinstance(r, dict) and r.get("cached")]
    _reused_artifacts = [
        a for a in artifact_ids if a
    ] if len(_reused) == len(results) and results else []

    return {
        "text": "\n\n".join(texts),
        "value": single_value,
        "texts": texts,
        "values": values,
        "results": results,
        # Counts, not booleans: a partial reuse (3 of 5 pages cached) is the
        # common shape and "cached: true/false" cannot express it.
        "reused_count": len(_reused),
        "processed_count": len(results) - len(_reused),
        "reused_artifact_ids": _reused_artifacts,
        # Canonical records port for workflow edges (e.g.
        # transcribe.records -> extract_all.records). Keep the legacy
        # page_records key for callers that read it directly.
        "records": page_records,
        "artifacts": artifact_ids,
        "output_files": output_files,
        "page_records": page_records,
        # What the read checker caught, one sentence each (#5522): the step reports them.
        "notes": notes,
        "prompt_fragments": fragment_records,
        "reading_prompts": _reading_prompts,
        "error": error_msg,
    }
