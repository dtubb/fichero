"""Split pages: find the document in a photograph and cut an open spread at its gutter.

The `split-pages` job's built-in card (`prep.find-the-page`, `prep.split-at-the-gutter`, #5382).
Unlike `split_images` (a fixed grid, kept for regular grids), it cuts where the pages actually
meet: Apple Vision's document outline first, then the darkest column in the outline's middle
band, with a confidence (see `media/page_split.py` for the measured reasons). A closed notebook is
never cut; an unclear gutter is proposed for review, not cut. Pages come out in reading order as
child items of the photograph, each with its own rendition and `region_in_parent`, the same shape
the in-app split and `split_images` write. The source file is never changed.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from fichero_server.llm import LLMConfig
from fichero_server.media import page_split
from fichero_server.media.enhance import node_config, split as split_step
from fichero_server.workflows.registry import register_tool
from fichero_server.workflows.tools.image_edit_chains import describe_no_effect, persist_workflow_child_regions
from fichero_server.workflows.tools.run_scratch import run_scratch_dir
from fichero_server.workflows.tools.split_images import (
    _IMAGE_SUFFIXES,
    _extension_for_format,
    _same_format_as,
    _save_image,
)
from fichero_server.workflows.tools.image_edit_chains import pdf_pages_as_images
from fichero_server.workflows.types import DataType, PortDef, State

logger = logging.getLogger(__name__)

SPLIT_PAGES_CONFIG = {
    # direction, use_apple_vision and min_confidence are `media.enhance.split.Params`: the node config is built from that model
    **node_config(split_step.Params),
    "output_format": {
        "type": "string",
        "enum": ["jpg", "png", "tiff", "webp"],
        "description": "Format of the cut pages. Default: the source's own (a JPEG photo stays JPEG).",
    },
    "compression_quality": {"type": "integer", "default": 90, "minimum": 1, "maximum": 100,
                            "description": "JPEG/WebP compression quality."},
    "output_dir": {"type": "string", "default": "", "description": "Optional output directory."},
}


def split_pages_file(file_path: str | Path, output_dir: str | Path, *, direction: str = "ltr",
                     use_apple_vision: bool = True, min_confidence: float = page_split.MIN_GUTTER_CONFIDENCE,
                     output_format: str | None = None, compression_quality: int = 90,
                     outline: page_split.Outline | None = None) -> dict[str, Any]:
    """Cut one photograph into its page(s). `outline` overrides detection (tests, a person's correction).

    The image is held upright (the EXIF turn applied) and every frame of a multi-page file is cut; each part is tagged
    `frame: "upright"`, the frame its `region_in_parent` is measured on (`media/upright.py`)."""
    source, output_root = Path(file_path), Path(output_dir)
    try:
        if source.suffix.lower() not in _IMAGE_SUFFIXES:
            raise ValueError(f"Unsupported input file type: {source.suffix}")
        from PIL import Image

        from fichero_server.media.upright import upright

        fmt = output_format or _same_format_as(source)
        ext = _extension_for_format(fmt)
        output_root.mkdir(parents=True, exist_ok=True)
        parts, outputs, plans = [], [], []
        with Image.open(source) as opened:
            frames = max(1, int(getattr(opened, "n_frames", 1)))  # a multi-page TIFF is every frame, not frame 0 only
            for frame in range(frames):
                opened.seek(frame)
                image = upright(opened)  # held upright: a spread shot on its side is still wide
                if frame == 0 and outline is None and use_apple_vision:
                    from fichero_server.workflows.tools.vision_base import _apple_vision_call_sync

                    # The engine-wide Apple Vision gate and deadline (#5392), as `split_pages` uses.
                    outline = _apple_vision_call_sync(page_split.detect_document_outline, str(source))
                frame_outline = (outline if frame == 0 else None) or page_split.whole_frame(image.width, image.height)
                _, account = split_step.run(image, split_step.Params(direction=direction, use_apple_vision=False,
                                                                      min_confidence=min_confidence), frame_outline)
                plan = {k: v for k, v in account.items() if k != "step"}  # every page's box is in the account
                plans.append(plan)
                for x, y, w, h in plan["pages"]:
                    index = len(parts) + 1
                    output = output_root / f"{source.stem}_page_{index:02d}.{ext}"
                    _save_image(image.crop((x, y, x + w, y + h)), output, output_format=fmt,
                                compression_quality=compression_quality)
                    outputs.append(str(output))
                    parts.append({"part": index, "bbox": [x, y, w, h], "source_size": [image.width, image.height],
                                  "output_file": str(output), "decision": plan["decision"], "tiff_frame": frame,
                                  "frame": "upright"})  # measured on the upright picture (media/upright.py)
        details = {**plans[0], "frames": plans} if len(plans) > 1 else plans[0]
        return {"source": str(source), "outputs": outputs, "output_files": outputs, "parts": parts,
                "details": details, "error": None}
    except Exception as exc:
        logger.warning("split_pages failed for %s: %s", source, exc)
        return {"source": str(source), "outputs": [], "output_files": [], "parts": [], "details": {},
                "error": str(exc)}


def store_gutter_proposals(inputs: dict[str, Any], state: State, results: list[dict[str, Any]]) -> list[str]:
    """Keep what a split was unsure of on the photograph (`metadata.prep_proposals.gutter`, listed by `prepare_check`), through
    `page_crop._propose`, the one writer of a proposal: a spread whose gutter is unclear is proposed, not cut. A photograph a
    later run is sure of (cut, or one page) has its proposal withdrawn. Of a multi-frame TIFF, the first unclear frame is kept.
    Returns the ids of the documents given a proposal."""
    from fichero_server.workflows.tools.image_edit_chains import _candidate_document_ids, _doc_for_source, _document_by_source_path

    library_path = state.get("library_path") or inputs.get("library_path")
    if not library_path:
        return []
    from fichero_server.actions.registry import ActionContext
    from fichero_server.db import db_manager
    from fichero_server.recipes.page_crop import _propose

    db = db_manager.get_database(library_path)
    ctx = ActionContext(actor="split-pages", library_path=str(library_path), is_bootstrap=True)
    by_path = _document_by_source_path(db, _candidate_document_ids(inputs, state), library_path)
    stored: list[str] = []
    for result in results:
        details = result.get("details") or {}
        doc = _doc_for_source(by_path, result.get("source"))
        if doc is None or result.get("error") or not details:  # a failed split has no decision to keep
            continue
        unclear = next((d for d in (details.get("frames") or [details]) if d.get("decision") == "proposed"), None)
        proposal = None if unclear is None else {"x": unclear.get("gutter_x"), "confidence": unclear.get("gutter_confidence"),
                                                   "box": unclear.get("outline"), "words": [unclear["reason"]]}
        _propose(db, doc.id, "gutter", proposal, ctx)
        if proposal is not None and not ((doc.metadata or {}).get("prep_answered") or {}).get("gutter"):
            stored.append(doc.id)
    return stored


@register_tool(
    name="split_pages",
    display_name="Split Pages",
    description="Find the document in a photograph and cut an open book or notebook at its gutter "
    "into pages, in reading order; a closed cover or single page is kept whole, an unclear gutter "
    "is proposed for review. Sources are never changed.",
    category="transform",
    icon="book.pages",
    color="orange",
    uses_llm=False,
    supports_batch=True,
    input_ports=[PortDef(id="files", name="Files", port_type="input", data_type=DataType.FILES,
                         required=True, description="Photographs of documents.")],
    output_ports=[
        PortDef(id="output_files", name="Pages", port_type="output", data_type=DataType.FILES,
                description="The cut pages."),
        PortDef(id="parts", name="Parts", port_type="output", data_type=DataType.JSON,
                description="Each page's box in its photograph, and the decision for each photograph."),
    ],
    config_schema=SPLIT_PAGES_CONFIG,
    sort_order=32,
)
async def split_pages(inputs: dict[str, Any], state: State, llm_config: LLMConfig) -> dict[str, Any]:
    """Split each input photograph into its pages and attach them as child items."""
    files = inputs.get("files") or state.get("input_files", [])
    if isinstance(files, str):
        files = [files]
    files = pdf_pages_as_images(files, inputs, state)  # a PDF page is read as its picture (#8109)
    output_dir = inputs.get("output_dir") or str(run_scratch_dir(state, "split-pages"))
    use_vision = bool(inputs.get("use_apple_vision", True))

    results = []
    for file_path in files:
        outline = None
        outline_error = None
        if use_vision:
            # Through the engine-wide Apple Vision gate and deadline (#5392): a stuck call fails
            # this photograph, not the run.
            from fichero_server.workflows.tools.vision_base import _apple_vision_call

            try:
                outline = await _apple_vision_call(page_split.detect_document_outline, str(file_path))
            except Exception as exc:  # the photo falls back to its whole frame, said so in details
                logger.warning("split_pages: no outline for %s (%s)", file_path, exc)
                outline_error = f"Apple Vision found no outline: {exc}"
        results.append(split_pages_file(
            file_path, output_dir, direction=inputs.get("direction", "ltr"), use_apple_vision=False,
            min_confidence=float(inputs.get("min_confidence", page_split.MIN_GUTTER_CONFIDENCE)),
            output_format=inputs.get("output_format"),
            compression_quality=inputs.get("compression_quality", 90), outline=outline))
        if outline_error:
            results[-1].setdefault("details", {})["outline_error"] = outline_error

    proposed = store_gutter_proposals(inputs, state, results)
    # Only a real cut becomes child pages: a cover or a proposal is not a new page of the photograph.
    cut = [{**r, "parts": [p for p in r["parts"] if p["decision"] == "split"]} for r in results]
    child_report = persist_workflow_child_regions(inputs, state, results=cut, part_key="parts",
                                                  role="split_page", method="split-pages", name="page")
    output_files = [p["output_file"] for r in cut for p in r["parts"]]
    no_effect = describe_no_effect(files, output_files, {
        "renditions": child_report["children"],
        "already_children": child_report.get("already_children", 0),
        "skipped_reason": child_report.get("skipped_reason"),
    })
    decisions = [{"source": r["source"], **r["details"]} for r in results if r["details"]]
    errors = [r["error"] for r in results if r.get("error")]
    return {
        "output_files": output_files,
        "files": output_files,
        "count": len(output_files),
        "children": child_report["children"],
        "child_report": child_report,
        "no_effect": no_effect,
        "parts": [p for r in cut for p in r["parts"]],
        "decisions": decisions,
        "needs_review": [d["source"] for d in decisions if d.get("needs_review")],
        "proposals_stored": proposed,
        "results": results,
        "error": errors[0] if len(errors) == 1 else (f"{len(errors)} files failed" if errors else None),
    }
