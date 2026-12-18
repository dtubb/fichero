"""Import a PDF's embedded annotation layer (/Annots) as Fichero annotations.

Bbox program step 3's missing half (2026-08-25): the W3C/IIIF EXPORT was
fixed with the 2026-08-20 review, but highlights and notes a person already
made in Preview/Acrobat never entered Fichero at all — the annotation layer
of a marked-up PDF silently vanished on import. Archival rule: what the
source carries, the record keeps.

Pure extraction is separated from persistence so the mapping is testable
without a database. Coordinates: `PdfPages.annotations` gives rectangles in
points of the unrotated page from its top-left corner; `pdf_rect_to_display`
turns them to the page as it is shown, and dividing by the shown page's size
yields the fractions ``SourceAnchor`` stores, with ``rendition_id=None`` — the
PDF page's own frame IS the node frame for its rendered page child.
"""

from __future__ import annotations

import logging
from typing import Any

from fichero_server.media.ocr_geometry import pdf_rect_to_display
from fichero_server.media.pdf_render import PdfPages

logger = logging.getLogger(__name__)

#: A PDF annotation's subtype → Fichero AnnotationKind value.
#: Text markup keeps its OWN kind (Q6, applied 2026-09-27): an underline and a strike are
#: judgements, not tints, and the engine has had `underline` and `strikethrough` since 2026-08-30 --
#: folding them into "highlight" lost what the mark said. Squiggly has no kind of its own and is
#: an underline. Sticky notes and free text become notes. Square, Circle and Ink still become
#: highlights over their rect until kinds exist for them. Everything else -- links, form widgets,
#: stamps -- is chrome, not scholarship, and is skipped.
_KINDS = {
    "Highlight": "highlight", "Underline": "underline", "Squiggly": "underline", "StrikeOut": "strikethrough",
    "Text": "note", "FreeText": "note",
    "Square": "highlight", "Circle": "highlight", "Ink": "highlight",
}


def extract_pdf_annotations(pdf_path: str) -> list[dict[str, Any]]:
    """Every importable annotation in the PDF, one dict per annot.

    Returns dicts with: ``page_index``, ``kind`` ("highlight" | "underline" |
    "strikethrough" | "note"), ``subtype`` (the PDF's own name), ``rect``
    (normalized [x, y, w, h], top-left origin), ``quads`` (list of normalized
    quad rects for multi-line text markup, empty otherwise), ``text`` (the
    annot's /Contents), ``author``, ``color`` (hex or None), ``created`` (raw
    PDF date or None).

    A PDF with no annotation layer returns [].
    """
    results: list[dict[str, Any]] = []
    with PdfPages(pdf_path) as pdf:
        for page_index, annotations in enumerate(pdf.annotations()):
            if not annotations:
                continue
            width, height = pdf.size(page_index)
            if width <= 0 or height <= 0:
                continue
            rotation = pdf.rotation(page_index)

            def normalized(box: tuple[float, float, float, float]) -> list[float]:
                x0, y0, x1, y1 = pdf_rect_to_display(rotation, width, height, *box)
                return [x0 / width, y0 / height, max(x1 - x0, 0.0) / width, max(y1 - y0, 0.0) / height]

            for subtype, box, quads, contents, author, created, colour in annotations:
                if subtype not in _KINDS:
                    continue
                results.append({
                    "page_index": page_index,
                    "kind": _KINDS[subtype],
                    "subtype": subtype,
                    "rect": normalized(box),
                    "quads": [normalized(quad) for quad in quads],
                    "text": contents.strip(),
                    "author": author.strip() or None,
                    "color": "#%02x%02x%02x" % colour if colour else None,
                    "created": created or None,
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
