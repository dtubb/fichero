"""Import a PDF's embedded annotation layer (/Annots) as Fichero annotations.

Bbox program step 3's missing half (2026-08-25): the W3C/IIIF EXPORT was
fixed with the 2026-08-20 review, but highlights and notes a person already
made in Preview/Acrobat never entered Fichero at all — the annotation layer
of a marked-up PDF silently vanished on import. Archival rule: what the
source carries, the record keeps.

Pure extraction is separated from persistence so the mapping is testable
without a database. Coordinates: PDF rects are bottom-left-origin points; they are flipped to
top-left, rotated into the displayed page, and normalized by its size, which yields exactly the
fractions ``SourceAnchor`` stores, with ``rendition_id=None`` — the PDF
page's own frame IS the node frame for its rendered page child.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

#: PDF annotation subtypes → Fichero AnnotationKind values.
#: Text markup keeps its OWN kind (Q6, applied 2026-09-27): an underline and a strike are
#: judgements, not tints, and the engine has had `underline` and `strikethrough` since 2026-08-30 --
#: folding them into "highlight" lost what the mark said. Squiggly has no kind of its own and is
#: an underline. Sticky notes and free text become notes. Square, Circle and Ink still become
#: highlights over their rect until kinds exist for them. Everything else -- links, form widgets,
#: stamps -- is chrome, not scholarship, and is skipped.
_MARKUP_KINDS = {"Highlight": "highlight", "Underline": "underline", "Squiggly": "underline", "StrikeOut": "strikethrough"}
_NOTE_TYPES = {"Text", "FreeText"}
_REGION_TYPES = {"Square", "Circle", "Ink"}


def extract_pdf_annotations(pdf_path: str) -> list[dict[str, Any]]:
    """Every importable annotation in the PDF, one dict per annot.

    Returns dicts with: ``page_index``, ``kind`` ("highlight" | "note"),
    ``subtype`` (the PDF's own name), ``rect`` (normalized [x, y, w, h],
    top-left origin), ``quads`` (list of normalized quad rects for multi-line
    text markup, empty otherwise), ``text`` (the annot's /Contents),
    ``author``, ``color`` (hex or None), ``created`` (raw PDF date or None).

    A PDF with no annotation layer returns [] — cheaply, so ingest can call
    this unconditionally.
    """
    from fichero_server.media.ocr_geometry import pdf_rect_to_display
    from fichero_server.media.pdf_text import PdfFile

    results: list[dict[str, Any]] = []
    with PdfFile(pdf_path) as pdf:
        for page_index, page in enumerate(pdf.pages()):
            box = page.cropbox
            rotation = int(page.rotation or 0) % 360
            crop_w, crop_h = float(box.width), float(box.height)
            page_w, page_h = (crop_h, crop_w) if rotation in (90, 270) else (crop_w, crop_h)
            if page_w <= 0 or page_h <= 0:
                continue

            def display_rect(xs: list[float], ys: list[float]) -> list[float]:
                """[x, y, w, h] fractions of the displayed page from PDF-space (bottom-left origin) coordinates."""
                x0, y1 = min(xs) - float(box.left), float(box.top) - min(ys)
                x1, y0 = max(xs) - float(box.left), float(box.top) - max(ys)
                x0, y0, x1, y1 = pdf_rect_to_display(rotation, page_w, page_h, x0, y0, x1, y1)
                return [x0 / page_w, y0 / page_h, max(x1 - x0, 0.0) / page_w, max(y1 - y0, 0.0) / page_h]

            for annot in pdf.annotations(page):
                subtype = str(annot.get("/Subtype", "")).lstrip("/")
                if subtype in _MARKUP_KINDS:
                    kind = _MARKUP_KINDS[subtype]
                elif subtype in _REGION_TYPES:
                    kind = "highlight"
                elif subtype in _NOTE_TYPES:
                    kind = "note"
                else:
                    continue

                rect = [float(v) for v in annot.get("/Rect", [])]
                if len(rect) != 4:
                    continue
                quads: list[list[float]] = []
                if subtype in _MARKUP_KINDS:
                    # QuadPoints arrive as 4 points per quad; each quad is one
                    # line fragment of a multi-line highlight.
                    points = [float(v) for v in annot.get("/QuadPoints", [])]
                    for i in range(0, len(points) - 7, 8):
                        quads.append(display_rect(points[i:i + 8:2], points[i + 1:i + 8:2]))

                stroke = [float(c) for c in annot.get("/C", [])]
                color = "#%02x%02x%02x" % tuple(int(c * 255) for c in stroke) if len(stroke) == 3 else None
                results.append({
                    "page_index": page_index,
                    "kind": kind,
                    "subtype": subtype,
                    "rect": display_rect([rect[0], rect[2]], [rect[1], rect[3]]),
                    "quads": quads,
                    "text": str(annot.get("/Contents") or "").strip(),
                    "author": str(annot.get("/T") or "").strip() or None,
                    "color": color,
                    "created": str(annot.get("/CreationDate") or "") or None,
                })
    return results


def import_pdf_annotations(
    db: Any,
    parent_document: Any,
    pdf_path: str,
    page_children_by_index: dict[int, Any] | None = None,
) -> int:
    """Persist the PDF's annotation layer as Annotation rows; returns count.

    Each annotation lands on its PAGE child when one exists (that is the node
    whose frame the coordinates describe), else on the parent with
    ``page_index`` carrying the page. Failure of any single annot logs and
    skips — a torn annot must not fail the import that carries the pages.
    """
    from fichero_server.models import SourceAnchor
    from fichero_server.models.knowledge import Annotation

    extracted = extract_pdf_annotations(pdf_path)
    if not extracted:
        return 0

    pages = page_children_by_index or {}
    saved = 0
    for raw in extracted:
        try:
            page_doc = pages.get(raw["page_index"])
            # The union rect only, for now: SourceAnchor.polygon is ONE
            # closed outline ([[x, y], …]), and a multi-line highlight's
            # quads are disjoint rects — forcing them into a polygon would
            # draw a lie. Per-quad fidelity is a follow-up refinement; the
            # quads are preserved in the extraction should it come.
            target_id = page_doc.id if page_doc else parent_document.id
            anchor = SourceAnchor(
                document_id=target_id,
                rect=raw["rect"],
                space="normalized",
            )
            annotation = Annotation(
                document_id=target_id,
                page_id=page_doc.id if page_doc else None,
                page_index=raw["page_index"],
                kind=raw["kind"],
                text=raw["text"] or None,
                color=raw["color"],
                anchor=anchor,
                # The PDF's own author string when it has one — provenance
                # the file carried; else the layer name, so an imported annot
                # is always distinguishable from one made in Fichero.
                created_by=raw["author"] or "pdf_annots",
            )
            db.save(annotation)
            saved += 1
        except Exception as exc:
            logger.warning(
                "Skipping unimportable PDF annotation (page %s, %s): %s",
                raw.get("page_index"), raw.get("subtype"), exc,
            )
    if saved:
        logger.info(
            "Imported %d PDF annotation(s) from %s", saved, pdf_path
        )
    return saved
