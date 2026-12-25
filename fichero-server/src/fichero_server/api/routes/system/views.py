"""HTML knowledge-surface routes for document reading panes."""

from __future__ import annotations

import csv
import difflib
import io
import json
import logging
from pathlib import Path
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse

from fichero_server.api.main import get_library_database, whole_library_reader_only
from fichero_server.db import Database
from fichero_server.models.knowledge import Annotation, KnowledgeClaim, KnowledgeEntity
from fichero_server.models import Artifact, ContentRepresentation, DocType, Document, FileType, Segment
from fichero_server.core.off_loop import off_loop

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/view", tags=["views"])
#: A whole page of HTML for the Reader: bulk by nature, never trimmed for an agent (`openapi.mcp.answers-fit-an-agent`).
BULK = {"x-fichero-bulk": True}


_TEMPLATES = None
_GLOBAL_KG_LIMIT = 250


def _templates():
    """Build the Jinja2 environment on first render (#3985).

    Importing jinja2 (via Jinja2Templates) at module scope put it and
    markupsafe on the engine boot path — api.main imports every route module to
    register routers, but templates are only needed when an HTML view actually
    renders.
    """
    global _TEMPLATES
    if _TEMPLATES is None:
        from fastapi.templating import Jinja2Templates

        _TEMPLATES = Jinja2Templates(
            # parents[2]: routes/system/views.py -> routes/system -> routes -> api (#2569)
            directory=str(Path(__file__).resolve().parents[2] / "templates")
        )
        from fichero_server.api.routes.system.fonts import FALLBACK_FAMILIES, font_face_css

        # The bundled fonts (#5210): declared once for every page, named after the system fonts
        # so they only draw what those lack.
        _TEMPLATES.env.globals["bundled_font_faces"] = font_face_css()
        _TEMPLATES.env.globals["bundled_font_families"] = FALLBACK_FAMILIES
    return _TEMPLATES


def _json_for_script(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


def _page_number(page_label: str | None) -> int | None:
    if not page_label:
        return None
    digits = "".join(ch for ch in page_label if ch.isdigit())
    return int(digits) if digits else None


def _page_children(db: Database, document: Document) -> list[Document]:
    """This document's page children in their real sequence.

    A group's pages are its children whatever their kind (photographed leaves are image files,
    not PDF pages), in the group's own order: the Reader reads a group as one document (#5570).
    """
    if document.doc_type == DocType.group:
        from fichero_server.core.naturalsort import natural_key

        members = [
            child for child in db.query(Document, parent_id=document.id) if child.deleted_at is None
        ]
        return sorted(members, key=lambda child: (child.sort_order, natural_key(child.name)))
    child_pages = db.query(Document, parent_id=document.id, doc_type=DocType.page)
    child_pages.sort(key=lambda doc: (doc.sequence or 0, doc.name))
    return child_pages


def _region_children(db: Database, document: Document) -> list[Document]:
    """This document's REGION children — extracted zones carrying
    ``region_in_parent`` (diary entries, segmentation splits) — in sequence.

    Soft-deleted regions stay out: a removed entry is invisible clutter the
    reader must not resurrect (diary re-extraction soft-deletes, 2026-08-23).
    """
    children = db.query(Document, parent_id=document.id)
    regions = [
        child
        for child in children
        if child.region_in_parent is not None and child.deleted_at is None
    ]
    regions.sort(key=lambda doc: (doc.sequence or 0, doc.name))
    return regions


#: The `region_in_parent.method` of a hand-drawn crop (`crop_image_child_impl`): an edit of the page's
#: picture, never a section of its text (#6579).
USER_CROP_METHOD = "user-crop"


def region_sections(regions: list[Document]) -> list[Document]:
    """The regions a page READS AS, or none: then the page reads as itself (#6579, owner 2026-11-13).

    A page with no page children used to list every region child as a Reader section, so an image
    page's crops showed as "Page 1 … crop — No transcription yet", "Page 2 …", and the page's own text,
    from its lines, was never shown. A hand-drawn crop is never a section; other regions (diary
    entries, splits) are the sections only when one of them has text of its own. Pure."""
    sections = [
        region
        for region in regions
        if region.region_in_parent is None or region.region_in_parent.method != USER_CROP_METHOD
    ]
    has_text = any(region.page_content and region.page_content.strip() for region in sections)
    return sections if has_text else []


def region_cohort(regions: list[Document], anchor: Document) -> list[Document]:
    """ALL regions of the anchor's view — never just the one (2026-08-29).

    Daniel's ruling: a region-scoped reader shows every sibling region of the
    same extraction — same page, same output type — as one listed run. The
    cohort key is what region nodes actually carry about their producer:
    ``node_kind`` (the output type: "entry", segment, …) and ``prototype_key``.
    Region nodes carry no run id today, so "same model run" is approximated by
    "same producer shape on the same parent" — pure over loaded documents so
    the rule is unit-testable without a database.
    """
    key = (anchor.node_kind, anchor.prototype_key)
    return [
        region
        for region in regions
        if (region.node_kind, region.prototype_key) == key
    ]


#: Artifact types whose content is a TABLE, not prose (Daniel, 2026-08-29
#: bedtime): the reader renders these as a real HTML table. One member today —
#: `table_extract` (and the Accounts → Spreadsheet preset built on it) writes
#: artifact_type "table" in csv / json_rows / json_columns / markdown styles.
TABLE_ARTIFACT_TYPES = frozenset({"table"})


def markup_render_payload(artifact: Artifact) -> dict[str, str] | None:
    """SVG/HTML artifacts render as themselves in the ARTIFACT view (Daniel,
    2026-08-30: "render in the reader csv or html or svg or whatever").

    Detection is honest: the declared type when a producer names one, else a
    content sniff — a converter's output should not need a registry change to
    display. Safety is by construction, decided HERE and enforced by the
    template: SVG travels as a data-URI ``<img>`` (no script can execute in
    an image context) and HTML as a fully sandboxed ``<iframe srcdoc>``
    (empty sandbox = no scripts, no navigation). Nothing is ever inlined
    into the page's own DOM.
    """
    import base64

    content = (artifact.content or "").strip()
    if not content:
        return None
    kind = (artifact.artifact_type or "").lower()
    head = content[:512].lstrip().lower()
    if kind == "svg" or head.startswith("<svg") or head.startswith("<?xml") and "<svg" in head:
        encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
        return {"type": "svg", "data_uri": f"data:image/svg+xml;base64,{encoded}"}
    if kind == "html" or head.startswith("<!doctype html") or head.startswith("<html"):
        return {"type": "html", "srcdoc": content}
    return None


def table_payload(artifact: Artifact) -> dict[str, object] | None:
    """Parse a table artifact into ``{"headers": [...]|None, "rows": [[...]]}``.

    Server-side and via the stdlib `csv` module, never a hand-rolled split —
    quoted fields carrying commas are exactly why the accounts preset quotes
    every field. Shapes, in the order table_extract can produce them:
    structured json_rows (in ``data`` or as JSON content), json_columns,
    a markdown table, and CSV (the preset default). Ragged rows are padded to
    the widest row — a short ledger line is short, not dropped. Returns None
    when nothing tabular can be read, so the caller falls back to text.
    """
    structured = _structured_table(artifact)
    if structured is not None:
        return structured
    content = (artifact.content or "").strip()
    if not content:
        return None
    lines = [line for line in content.splitlines() if line.strip()]
    if lines and all(line.lstrip().startswith("|") for line in lines):
        return _markdown_table(lines)
    return _csv_table(content)


def _structured_table(artifact: Artifact) -> dict[str, object] | None:
    """json_rows / json_columns payloads, from ``data`` or JSON content."""
    candidates: list[dict] = []
    if isinstance(artifact.data, dict):
        candidates.append(artifact.data)
    content = (artifact.content or "").strip()
    if content.startswith("{"):
        try:
            parsed = json.loads(content)
        except ValueError:
            parsed = None
        if isinstance(parsed, dict):
            candidates.append(parsed)
    for payload in candidates:
        rows = payload.get("rows")
        if isinstance(rows, list) and rows:
            headers = payload.get("headers")
            return _normalized_table(
                headers if isinstance(headers, list) else None,
                [row if isinstance(row, list) else [row] for row in rows],
            )
        columns = payload.get("columns")
        if isinstance(columns, dict) and columns:
            names = list(columns.keys())
            depth = max((len(v) for v in columns.values() if isinstance(v, list)), default=0)
            return _normalized_table(
                names,
                [
                    [
                        (columns[name][i] if isinstance(columns[name], list) and i < len(columns[name]) else "")
                        for name in names
                    ]
                    for i in range(depth)
                ],
            )
    return None


def _markdown_table(lines: list[str]) -> dict[str, object] | None:
    """A ``| a | b |`` table; the dashed separator row names the header."""
    rows: list[list[str]] = []
    has_header = False
    for index, line in enumerate(lines):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if index == 1 and cells and all(set(cell) <= set("-: ") for cell in cells):
            has_header = True
            continue
        rows.append(cells)
    if not rows:
        return None
    headers = rows.pop(0) if has_header and rows else None
    return _normalized_table(headers, rows)


def _csv_table(content: str) -> dict[str, object] | None:
    """CSV via the stdlib reader. First row is the header when more rows
    follow — table_extract's include_headers defaults on and the accounts
    preset always emits one; a single-row table has nothing to head."""
    rows = [row for row in csv.reader(io.StringIO(content)) if row]
    if not rows:
        return None
    if len(rows) == 1:
        # A single row has nothing to head — render it as data.
        return _normalized_table(None, rows)
    return _normalized_table(rows[0], rows[1:])


def _normalized_table(
    headers: list | None, rows: list[list]
) -> dict[str, object] | None:
    """Stringify cells and pad ragged rows to the widest row/header."""
    width = max(
        [len(headers) if headers else 0] + [len(row) for row in rows], default=0
    )
    if width == 0:
        return None
    def pad(row: list) -> list[str]:
        cells = ["" if cell is None else str(cell) for cell in row]
        return cells + [""] * (width - len(cells))
    return {
        "headers": pad(headers) if headers else None,
        "rows": [pad(row) for row in rows],
    }


def represented_pages(
    pages: list[dict[str, object]], artifacts: list[Artifact], representation: str
) -> list[dict[str, object]]:
    """The SAME page list, read through one representation type (2026-08-29).

    Daniel's ruling: the reader flips between representations of the same
    scope — Content / Transcript / Translation — by re-requesting the SAME
    WebKit page with a ``representation`` parameter, never through a second
    renderer. Each page's content becomes its LATEST artifact of that type;
    a page with no such artifact is an empty page, not a gap — the sequence
    must keep matching the preview (#4356). Pure for unit tests.
    """
    latest: dict[str, Artifact] = {}
    for artifact in artifacts:
        if artifact.artifact_type != representation:
            continue
        # A table artifact may carry ONLY structured data (json_rows lands in
        # `data`); prose representations need text.
        has_table_data = (
            representation in TABLE_ARTIFACT_TYPES and bool(artifact.data)
        )
        if not (artifact.content and artifact.content.strip()) and not has_table_data:
            continue
        current = latest.get(artifact.document_id)
        if current is None or (artifact.created_at, artifact.version) > (
            current.created_at,
            current.version,
        ):
            latest[artifact.document_id] = artifact
    result: list[dict[str, object]] = []
    for page in pages:
        artifact = latest.get(str(page["id"]))
        content = artifact.content if artifact and artifact.content else ""
        entry: dict[str, object] = {
            **page,
            "content": content,
            "has_content": bool(content.strip()),
        }
        # A table-family representation ships the PARSED table alongside the
        # raw text (Daniel, 2026-08-29 bedtime): the template renders a real
        # <table>, falling back to the text when nothing tabular parsed.
        if artifact is not None and representation in TABLE_ARTIFACT_TYPES:
            table = table_payload(artifact)
            entry["table"] = table
            if table is not None:
                # A parsed table IS content, even when it arrived as
                # structured data with no text alongside.
                entry["has_content"] = True
        result.append(entry)
    return result


def artifact_pages(
    pages: list[dict[str, object]], artifact: Artifact
) -> list[dict[str, object]]:
    """ONE artifact read over the page list (Daniel, 2026-08-30: the reader
    needs an ARTIFACT view - "the extract csv, rendered. or a translation").

    The page owning the artifact carries its content (table-parsed when the
    artifact is table-family); every other page is an empty section, so the
    sequence still matches the preview (#4356). An artifact anchored to the
    PARENT document (not any listed page) renders as a single section named
    for it - a document-level CSV is one table, not a page walk. Pure for
    unit tests.
    """
    table = table_payload(artifact) if artifact.artifact_type in TABLE_ARTIFACT_TYPES else None
    markup = markup_render_payload(artifact)
    content = artifact.content or ""
    has_content = bool(content.strip()) or table is not None
    owner = str(artifact.document_id)
    if not any(str(page["id"]) == owner for page in pages):
        entry: dict[str, object] = {
            "id": owner,
            # The same keys every page entry carries (`transcript_pages`), so
            # `transcript_text` and the reader never meet a short entry (#6578).
            "number": None,
            "label": artifact.step_name or artifact.artifact_type or "Artifact",
            "title": artifact.step_name or artifact.artifact_type or "Artifact",
            "is_region": False,
            "name": artifact.step_name or artifact.artifact_type or "Artifact",
            "page_label": None,
            "page_number": None,
            "content": content,
            "has_content": has_content,
        }
        if table is not None:
            entry["table"] = table
        if markup is not None:
            entry["markup_render"] = markup
        return [entry]
    result: list[dict[str, object]] = []
    for page in pages:
        if str(page["id"]) == owner:
            entry = {**page, "content": content, "has_content": has_content}
            if table is not None:
                entry["table"] = table
            if markup is not None:
                entry["markup_render"] = markup
        else:
            entry = {**page, "content": "", "has_content": False}
        result.append(entry)
    return result


#: The two representations that are READINGS OVER THE MARKUP AND OUTPUTS, not
#: artifact substitutions (Daniel, 2026-08-30 rulings 5 + 6): "annotations"
#: renders the scope's user markup grouped by page with page citations — the
#: Marked idea, a review surface over the markup; "compare" lays the scope's
#: recent artifacts of one type side by side with a labeled word diff.
ANNOTATIONS_REPRESENTATION = "annotations"
COMPARE_REPRESENTATION = "compare"

#: Reader-facing names for annotation kinds. A `rating` is a CHECK — the
#: reading-discipline glyph (✓ / ✓✓ / ✓✓✓), never a star rating.
ANNOTATION_KIND_LABELS = {
    "highlight": "Highlight",
    "note": "Note",
    "rating": "Check",
    "bookmark": "Bookmark",
    "comment": "Comment",
    "line": "Line",
    "underline": "Underline",
    "strikethrough": "Strikethrough",
}


def annotation_groups(
    annotations: list[Annotation], pages: list[dict[str, object]]
) -> list[dict[str, object]]:
    """The scope's annotations, grouped by page and CITED to it ("p. 14") —
    the Marked-for-Mac review surface (Daniel, 2026-08-30 ruling 5: "a
    reader view that shows what is highlighted/checked/noted, cited properly
    to its page").

    Each entry shows its anchored text where derivable: `char_start`/
    `char_end` slice the owning page's transcript (the #913 substrate);
    bbox-anchored entries fall back to their captured `ocr_text` and always
    carry their kind, so a margin check with no text still reads as "Check".
    Annotations that resolve to no listed page group under a document-level
    section rather than vanishing. Pure over loaded rows for unit tests.
    """
    pages_by_id = {str(page["id"]): page for page in pages}
    grouped: dict[object, dict[str, object]] = {}
    for ann in annotations:
        page = pages_by_id.get(str(ann.page_id or "")) or pages_by_id.get(
            str(ann.document_id or "")
        )
        if page is None and ann.page_index is not None and 0 <= ann.page_index < len(pages):
            page = pages[ann.page_index]

        anchored: str | None = None
        if (
            page is not None
            and ann.char_start is not None
            and ann.char_end is not None
            and ann.char_end > ann.char_start
        ):
            anchored = str(page.get("content") or "")[ann.char_start:ann.char_end].strip() or None
        if anchored is None and getattr(ann, "ocr_text", None):
            anchored = ann.ocr_text

        kind = ann.kind.value if hasattr(ann.kind, "value") else str(ann.kind)
        entry: dict[str, object] = {
            "id": ann.id,
            "kind": kind,
            "kind_label": ANNOTATION_KIND_LABELS.get(kind, kind.capitalize()),
            # Checks read as their glyphs: rating 1-3 → ✓ / ✓✓ / ✓✓✓ (the
            # model allows up to 5; every one renders honestly).
            "checks": "✓" * ann.rating if kind == "rating" and ann.rating else None,
            "text": ann.text,
            "rating": ann.rating,
            "color": ann.color,
            "tags": list(ann.tags or []),
            "anchored_text": anchored,
            "created_at": ann.created_at.isoformat() if ann.created_at else None,
            # Entry order within a page: reading order when the span is known,
            # else creation order at the end of the page's list.
            "_order": (
                0 if ann.char_start is not None else 1,
                ann.char_start or 0,
                ann.created_at.isoformat() if ann.created_at else "",
            ),
        }
        number = page.get("number") if page is not None else None
        key = number if page is not None else None
        group = grouped.get(key)
        if group is None:
            group = {
                "page_number": number,
                "page_id": str(page["id"]) if page is not None else None,
                "page_label": page.get("label") if page is not None else None,
                # The citation the ruling asks for. Document-level marks are
                # cited to the document, honestly, not to an invented page.
                "citation": f"p. {number}" if number is not None else "Document",
                "entries": [],
            }
            grouped[key] = group
        group["entries"].append(entry)

    ordered = sorted(
        grouped.values(),
        # Pages in sequence; the document-level group last.
        key=lambda g: (g["page_number"] is None, g["page_number"] or 0),
    )
    for group in ordered:
        group["entries"].sort(key=lambda e: e["_order"])
        for entry in group["entries"]:
            del entry["_order"]
    return ordered


def diff_word_tokens(base: str, other: str) -> list[list[str]]:
    """Word-level diff of ``other`` against ``base`` as ``[word, op]`` token
    pairs, op in {"same", "ins", "del"} — stdlib difflib, kept readable rather
    than perfect (Daniel, 2026-08-30 ruling 6). Deleted words from ``base``
    appear in place so the column shows what the previous output had that this
    one dropped. The template escapes every word; this never emits markup.
    """
    base_words = base.split()
    other_words = other.split()
    tokens: list[list[str]] = []
    matcher = difflib.SequenceMatcher(None, base_words, other_words, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            tokens.extend([word, "same"] for word in other_words[j1:j2])
        elif tag == "insert":
            tokens.extend([word, "ins"] for word in other_words[j1:j2])
        elif tag == "delete":
            tokens.extend([word, "del"] for word in base_words[i1:i2])
        else:  # replace = the old words out, the new words in, adjacent
            tokens.extend([word, "del"] for word in base_words[i1:i2])
            tokens.extend([word, "ins"] for word in other_words[j1:j2])
    return tokens


#: How many columns a compare view shows when no run-stamped group narrows it.
COMPARE_COLUMN_LIMIT = 4


def _compare_group_of(artifact: Artifact) -> str | None:
    """The inputs-stamped fan-out group, when a run carried one. The runner
    does not copy workflow inputs onto artifacts today — `Artifact` has no
    metadata dict — so the only place a stamp can ride is the structured
    ``data`` payload; honored when present, never required."""
    if isinstance(artifact.data, dict):
        value = artifact.data.get("compare_group")
        if value:
            return str(value)
    return None


def compare_columns(
    artifacts: list[Artifact],
    compare_types: list[str],
    limit: int = COMPARE_COLUMN_LIMIT,
) -> dict[str, object]:
    """The scope's recent artifacts of one type, one COLUMN per artifact,
    each labeled with the provenance the artifact actually carries — model /
    provider / step_name — never an invented name (Daniel, 2026-08-30 ruling
    6: compare outputs side by side with a labeled diff).

    When artifacts carry a ``compare_group`` stamp (a fan-out run tagging its
    outputs), the NEWEST group is the comparison — that run's outputs belong
    together. Otherwise the latest ``limit`` artifacts of the type compare.
    Columns order oldest → newest so the diff reads left to right; each
    column after the first carries word tokens diffed against its left
    neighbor. Pure for unit tests.
    """
    wanted = [
        a
        for a in artifacts
        if a.artifact_type in compare_types and (a.content or "").strip()
    ]
    grouped = False
    if not wanted:
        chosen: list[Artifact] = []
    else:
        stamped = [a for a in wanted if _compare_group_of(a)]
        if stamped:
            newest = max(stamped, key=lambda a: (a.created_at, a.version))
            group_key = _compare_group_of(newest)
            chosen = [a for a in wanted if _compare_group_of(a) == group_key]
            grouped = True
        else:
            chosen = sorted(wanted, key=lambda a: (a.created_at, a.version))[-limit:]
    chosen.sort(key=lambda a: (a.created_at, a.version))

    columns: list[dict[str, object]] = []
    previous: str | None = None
    for artifact in chosen:
        content = (artifact.content or "").strip()
        # Honest labeling: the fields the artifact actually carries, in
        # usefulness order. An artifact with no provenance at all is named
        # by its type — the one thing every artifact states.
        label_parts = [
            part
            for part in (artifact.model or artifact.provider, artifact.step_name)
            if part
        ]
        columns.append(
            {
                "artifact_id": artifact.id,
                "document_id": artifact.document_id,
                "label": " · ".join(label_parts) or artifact.artifact_type,
                "model": artifact.model,
                "provider": artifact.provider,
                "step_name": artifact.step_name,
                "created_at": artifact.created_at.isoformat() if artifact.created_at else None,
                "compare_group": _compare_group_of(artifact),
                "tokens": (
                    [[word, "same"] for word in content.split()]
                    if previous is None
                    else diff_word_tokens(previous, content)
                ),
            }
        )
        previous = content
    return {"types": list(compare_types), "columns": columns, "grouped": grouped}


#: The engine's upload temp-file prefix (`db/storage.py`). A name starting with it is a storage
#: artifact, never something a person chose or would recognise (the app's
#: `DocumentTitle.storageNamePrefix`, #4416).
_STORAGE_NAME_PREFIX = "fichero_upload_"


def _recognisable_name(name: str | None) -> str | None:
    name = (name or "").strip()
    return name if name and not name.startswith(_STORAGE_NAME_PREFIX) else None


def page_title(document: Document, page: Document | None, number: int) -> str:
    """What a Reader page's header says it is (#5290): not "PAGE 1".

    - a page of a PDF is "<file>.pdf › Page N": its own name is a storage artifact;
    - any other page (an image in an item) is its own file name, when it has a real one;
    - a document that is its own single page is its own name;
    - otherwise "Page N", never a storage name or an id.
    """
    fallback = f"Page {number}"
    if page is None:
        return _recognisable_name(document.name) or fallback
    parent = _recognisable_name(document.name)
    if document.file_type is not FileType.pdf:
        own = _recognisable_name(page.name)
        if own:
            return own
    return f"{parent} › {fallback}" if parent else fallback


def transcript_pages(document: Document, child_pages: list[Document]) -> list[dict[str, object]]:
    """Every page of the document, in order — including pages with NO content.

    The reader used to be built from the assembled transcript text, which only
    carried pages that had `page_content`. Untranscribed pages vanished, so
    "page 5" in the reader was a different page than "page 5" in the preview and
    every cross-pane action (find match, transcribe this page, jump to page)
    pointed at the wrong sheet (#4356). The page list is now the document's page
    CHILDREN: an empty page is a page with empty content, never a gap.

    Pure over the loaded documents so the ordering + empty-page rule are
    unit-testable without a database.
    """
    from fichero_server.loaders.document_loader import _strip_rtf

    if not child_pages:
        # A leaf document (or a single page) is its own one-page transcript.
        content = _strip_rtf(document.page_content) if document.page_content else ""
        reason = document.metadata.get("no_text_reason")
        if not content.strip() and not reason:
            return []
        leaf: dict[str, object] = {
            "id": document.id,
            "number": document.sequence or 1,
            "label": document.name,
            "title": page_title(document, None, document.sequence or 1),
            "content": content,
            "has_content": bool(content.strip()),
            "is_region": document.region_in_parent is not None,
        }
        if not leaf["has_content"]:
            # The importer's sentence for a file nothing here reads (#7263): shown where the text would be.
            leaf["no_text_reason"] = reason
        return [leaf]

    pages: list[dict[str, object]] = []
    for index, page in enumerate(child_pages, start=1):
        content = _strip_rtf(page.page_content) if page.page_content else ""
        entry: dict[str, object] = {
            "id": page.id,
            "number": page.sequence or index,
            "label": page.name,
            "title": page_title(document, page, page.sequence or index),
            "content": content,
            "has_content": bool(content.strip()),
            # A region section (a diary entry, a segment) is NAMED — the
            # reader shows its label; an ordinary sheet is numbered.
            "is_region": page.region_in_parent is not None,
        }
        reason = page.metadata.get("no_text_reason")
        if reason and not entry["has_content"]:
            entry["no_text_reason"] = reason
        pages.append(entry)
    return pages


def with_page_level_readings(
    pages: list[dict[str, object]], readings: list[ContentRepresentation]
) -> list[dict[str, object]]:
    """An empty page shows the reading stored on the PAGE itself (#6470).

    A page-level reading (``segment_id`` None: a Regularised version of the whole sheet) belongs to
    no line, so the line-derived ``page_content`` never holds it and the Reader said "No transcription
    yet" beside a table that showed the text. A page with text from its lines is left alone. Of a
    page's own readings the one at ``as_written`` comes first, then the shipped levels in order; a
    person's over a machine's; the newest. ``reading_level`` says which one is shown. Pure."""
    from fichero_server.api.routes.document.segment_readings import _level_rank
    from fichero_server.models import ProvenanceKind
    from fichero_server.models.readings import counting_level

    by_page: dict[str, list[ContentRepresentation]] = {}
    for row in readings:
        is_page_reading = row.segment_id is None and row.kind == "transcription"
        if is_page_reading and row.retracted_at is None and row.content and row.content.strip():
            by_page.setdefault(str(row.document_id), []).append(row)
    result: list[dict[str, object]] = []
    for page in pages:
        rows = by_page.get(str(page["id"]))
        if page["has_content"] or not rows:
            result.append(page)
            continue
        best_level = min((counting_level(r.level) for r in rows), key=_level_rank)
        at_level = [r for r in rows if counting_level(r.level) == best_level]
        chosen = max(at_level, key=lambda r: (r.provenance_kind == ProvenanceKind.human, r.created_at, r.id))
        result.append({**page, "content": chosen.content, "has_content": True, "reading_level": best_level})
    return result


def page_line_map(db: Database, page_id: str, content: str) -> list[dict[str, object]]:
    """Which LINE each stretch of a page's text came from, as offsets into `content`
    (Q5, 3c part c: the Reader finds the line under its caret without wrapping any line in an
    element, so the DOM the claim highlighter walks stays exactly as it was).

    One entry per run of the page text that one line produced: a word's span is folded into
    its line's, so a caret anywhere on the line names the segment an order MOVES. Empty when
    the page has no pass, or when the text shown is not the text derived now (a stale cache):
    offsets into a different string would name the wrong line, and no map is better than that.

    Read from the page-text cache, which stores the map with the text from ONE derivation, so a
    render derives nothing (a derivation of a dense page is 0.5-1 s).
    """
    from fichero_server.actions.page_text_cache import cached_line_map

    # No stored map means the page is not a derived cache (no working pass, or a person's own
    # edit): `ensure_current` ran before this and stores the map with every text it refreshes.
    # Deriving here would rewrite what is not this derivation's to rewrite (test_derivation_version).
    lines = cached_line_map(db, page_id, content) or []
    return _with_directions(db, page_id, content, lines)


def _follow_order(db: Database, pages: list[dict[str, object]], order_id: str) -> bool:
    """Re-derive the page that owns ``order_id`` so its text and line map follow that order
    (`reader.order.switchable`, #6576). The page's stored text is the working order's and is not
    touched. True when a page was changed; an order of no page in view changes nothing."""
    from fichero_server.actions.page_text_cache import line_map
    from fichero_server.api.routes.document.reading_orders import order_for_text
    from fichero_server.api.routes.document.segment_readings import document_text

    order = order_for_text(db, order_id)
    changed = False
    for page in pages:
        if page.get("id") != order.document_id:
            continue
        derived = document_text(db, order.document_id, order=order_id)
        page["content"] = derived.text
        page["has_content"] = bool(derived.text.strip())
        page["lines"] = _with_directions(db, order.document_id, derived.text, line_map(db, derived))
        changed = True
    return changed


def _with_directions(
    db: Database, page_id: str, content: str, lines: list[dict[str, object]]
) -> list[dict[str, object]]:
    """Each mapped line's direction, resolved NOW (#5147 Reader half, #5171).

    Resolved at render, not stored with the map: a direction is a setting as much as a fact of
    the text, and a person setting a page to `ttb` changes no text, so nothing would refresh a
    stored copy -- the Genji stayed in rows after `source_setting.set direction=ttb`. The same
    `_direction_of` the derivation uses, on the line's own row and text and the page's line
    shapes: two queries per page, no readings read."""
    if not lines:
        return lines
    from fichero_server.api.routes.document.segment_readings import (
        _direction_of,
        _has_no_direction_of_its_own,
        direction_rungs,
        _lines_are_vertical,
        settle_neutral_directions,
    )

    rows = {row.id: row for row in db.query_in(Segment, "id", [str(line["segment_id"]) for line in lines])}
    page = db.get(Document, page_id)
    pass_ids = {row.pass_id for row in rows.values()}
    shapes = [row for row in db.query_in(Segment, "pass_id", sorted(pass_ids)) if row.deleted_at is None]
    vertical = _lines_are_vertical(shapes, page)
    rungs = direction_rungs(db, page)   # source and project: the same order as the derivation (#5172)
    directions: list[str | None] = []
    neutral: list[bool] = []
    blocks: list[str | None] = []
    for line in lines:
        row = rows.get(str(line["segment_id"]))
        text = content[int(line["char_start"]):int(line["char_end"])]
        direction, level = _direction_of(row, page, text, vertical, rungs) if row is not None else (None, None)
        directions.append(direction)
        neutral.append(row is not None and _has_no_direction_of_its_own(text, level))
        blocks.append(row.parent_segment_id if row is not None else None)
    sizes = [int(line["char_end"]) - int(line["char_start"]) for line in lines]
    settled, inherited = settle_neutral_directions(directions, neutral, blocks, sizes)
    return [
        {**line, "direction": direction,
         # The version the page saw, which a Reader edit that leaves the line out is checked against
         # (`representation.create_many` refuses the whole edit as stale when the line moved since).
         "version": rows[str(line["segment_id"])].version if str(line["segment_id"]) in rows else None,
         # Said, not left to look like the line's own answer (#5172): the line has no letters.
         **({"direction_basis": f"inherited from the {where}: no letters, only digits or marks"}
            if where else {})}
        for line, direction, where in zip(lines, settled, inherited)
    ]


#: How the reader should obtain the document's flat transcript. A closed set,
#: named rather than implied by a null `page_content`.
TRANSCRIPT_FROM_DOCUMENT = "document"  #: shipped verbatim — not derivable
TRANSCRIPT_FROM_PAGES = "pages"  #: rebuild with `transcript_text`'s join


def transcript_text(pages: list[dict[str, object]]) -> str:
    """The flat "Page N\\n…" transcript, carrying only pages WITH content.

    Deliberately unchanged by #4356: claim `source_char_start`/`source_char_end`
    offsets index into this string, so inserting empty pages here would shift
    every stored offset. The reader renders from the structured page list; this
    text stays the offset-stable reading of the same document.
    """
    # A page with no number (a document-level artifact, #6578) is joined under its
    # title, or its position; pages that have numbers keep their text exactly.
    return "\n\n".join(
        f"Page {page.get('number') or page.get('title') or page.get('label') or index}\n{page['content']}"
        for index, page in enumerate(pages, start=1)
        if page["has_content"]
    )


def _strip_document_rtf(content: str) -> str:
    from fichero_server.loaders.document_loader import _strip_rtf

    return _strip_rtf(content)


def _claim_payload(
    claims: list[KnowledgeClaim],
    entities_by_id: dict[str, KnowledgeEntity],
) -> list[dict[str, object]]:
    return [
        {
            "id": claim.id,
            "text": claim.text,
            "source_document_id": claim.source_document_id,
            "source_page_label": claim.source_page_label,
            "page_number": _page_number(claim.source_page_label),
            "source_excerpt": claim.source_excerpt,
            "source_char_start": claim.source_char_start,
            "source_char_end": claim.source_char_end,
            "entity_ids": list(claim.entity_ids or []),
            "subject_entity_id": claim.subject_entity_id,
            "subject_canonical": claim.subject_canonical,
            "predicate_verb": claim.predicate_verb,
            "object_phrase": claim.object_phrase,
            "time_start": claim.time_start,
            "time_end": claim.time_end,
            "time_precision": claim.time_precision,
            "confidence_source": claim.confidence_source,
            "claim_location": claim.claim_location,
            "claim_geo": (
                {
                    "lat": claim.claim_geo.lat,
                    "lon": claim.claim_geo.lon,
                    "precision_m": claim.claim_geo.precision_m,
                    "place_name": claim.claim_geo.place_name,
                }
                if claim.claim_geo
                else None
            ),
            "date_values": [
                {
                    "id": value.id,
                    "start": value.start,
                    "end": value.end,
                    "label": value.label,
                    "precision": value.precision,
                    "basis": value.basis.value,
                    "confidence": value.confidence,
                }
                for value in (claim.date_values or [])
            ],
            "place_values": [
                {
                    "id": value.id,
                    "label": value.label,
                    "lat": value.lat,
                    "lon": value.lon,
                    "precision_m": value.precision_m,
                    "geometry_type": value.geometry_type.value,
                    "basis": value.basis.value,
                    "confidence": value.confidence,
                    "places": list(value.places or []),
                }
                for value in (claim.place_values or [])
            ],
            "entity_names": [
                entities_by_id[entity_id].canonical_name
                for entity_id in (claim.entity_ids or [])
                if entity_id in entities_by_id
            ],
        }
        for claim in claims
    ]


def _document_scoped_entities(
    db: Database, doc_ids: set[str], claims: list[KnowledgeClaim]
) -> list[KnowledgeEntity]:
    entity_ids = {
        entity_id
        for claim in claims
        for entity_id in (claim.entity_ids or [])
    }
    entity_ids.update(db.knowledge_entity_ids_scoped_to_documents(doc_ids))
    scoped = db.query_in(KnowledgeEntity, "id", sorted(entity_ids))
    scoped.sort(key=lambda entity: entity.canonical_name.lower())
    return scoped


def _document_kg_payloads(
    db: Database, doc_scope: set[str]
) -> tuple[list[dict[str, object]], list[dict[str, object]], str | None]:
    """The document view's entities and claims, or empty lists and the reason they could not be read (#8393)."""
    try:
        claims = db.query_in(KnowledgeClaim, "source_document_id", doc_scope)
        entities = _document_scoped_entities(db, doc_scope, claims)
        entities_by_id = {entity.id: entity for entity in entities}
        entity_payload = [
            {
                "id": entity.id,
                "canonical_name": entity.canonical_name,
                "entity_type": entity.entity_type.value,
                "aliases": list(entity.aliases or []),
                "date_values": [
                    {
                        "id": value.id,
                        "start": value.start,
                        "end": value.end,
                        "label": value.label,
                        "precision": value.precision,
                        "basis": value.basis.value,
                        "confidence": value.confidence,
                    }
                    for value in (entity.date_values or [])
                ],
                "place_values": [
                    {
                        "id": value.id,
                        "label": value.label,
                        "lat": value.lat,
                        "lon": value.lon,
                        "precision_m": value.precision_m,
                        "geometry_type": value.geometry_type.value,
                        "basis": value.basis.value,
                        "confidence": value.confidence,
                        "places": list(value.places or []),
                    }
                    for value in (entity.place_values or [])
                ],
                "source_document_ids": list(entity.source_document_ids or []),
                "metadata": dict(entity.metadata or {}),
            }
            for entity in entities
        ]
        return entity_payload, _claim_payload(claims, entities_by_id), None
    except Exception as exc:
        logger.exception("document view: the knowledge graph could not be read")
        return [], [], f"{type(exc).__name__}: {exc}"


@router.get("/document/{doc_id}", response_class=HTMLResponse, openapi_extra=BULK)
@off_loop
def document_view(
    request: Request,
    doc_id: str,
    pages_filter: str | None = Query(default=None, alias="pages"),
    representation: str | None = Query(default=None),
    artifact_id: str | None = Query(default=None),
    compare_types: str | None = Query(default=None),
    order_id: str | None = Query(default=None, alias="order"),
    db: Database = Depends(get_library_database),
) -> HTMLResponse:
    requested = db.get(Document, doc_id)
    if requested is None:
        raise HTTPException(404, f"Document not found: {doc_id}")

    # A REGION request re-anchors to its parent (Daniel, 2026-08-29): a
    # region-scoped reader shows ALL regions of that view — same page, same
    # output type — never just the one region. The parent is the document the
    # view is OF; the requested region only names which cohort to list.
    document = requested
    if requested.region_in_parent is not None and requested.parent_id:
        parent = db.get(Document, requested.parent_id)
        if parent is not None:
            document = parent

    # A multi-page SELECTION rides the same renderer (Daniel, 2026-08-25:
    # "we already have the WebKit renderer — it's just telling it what to
    # render"): `?pages=id1,id2` narrows the assembled transcript to those
    # child pages (or child regions), in their real sequence. Unknown ids are
    # ignored rather than 404ing — a stale selection renders what still exists.
    selected_page_ids: set[str] | None = None
    if pages_filter:
        selected_page_ids = {p for p in pages_filter.split(",") if p}

    from fichero_server.api.routes.claim.claims import _descendant_doc_ids

    # Per-page PDFs store claims on children, so scope the graph to the full
    # document subtree and let query_in filter before hydration (#3224).
    doc_scope = _descendant_doc_ids(db, document.id)
    if selected_page_ids is not None:
        # Selection view: the parent's own claims plus the selected pages'.
        doc_scope = {document.id} | (set(doc_scope) & selected_page_ids)
    # The knowledge graph is read in its own guard (#8393): a failure there is reported beside the text
    # (`kg_error`), never in place of it.
    entity_payload, claim_payload, kg_error = _document_kg_payloads(db, doc_scope)

    # The reader's section list: page children when the document has them,
    # else its region children — the ONE WebKit renderer carries both
    # (2026-08-29). A region request narrows to the requested region's cohort.
    child_pages = _page_children(db, document)
    if document is not requested:
        child_pages = region_cohort(_region_children(db, document), requested)
    elif not child_pages:
        child_pages = region_sections(_region_children(db, document))
    if selected_page_ids is not None:
        child_pages = [p for p in child_pages if p.id in selected_page_ids]
    region_scoped = any(p.region_in_parent is not None for p in child_pages)
    # A page cached under an older derivation is re-derived once, here, before it is shown
    # (`page_text_cache.ensure_current`): the Reader is where a stale text is seen.
    from fichero_server.actions.page_text_cache import ensure_current

    refreshed = set(ensure_current(db, [document.id, *(p.id for p in child_pages)]))
    if refreshed:
        if document.id in refreshed:
            document = db.get(Document, document.id) or document
        child_pages = [db.get(Document, p.id) or p if p.id in refreshed else p for p in child_pages]
    pages = transcript_pages(document, child_pages)
    # A leaf with no stored text is still looked at as its one page: its lines may have readings (#6579).
    candidate_ids = [str(p["id"]) for p in pages] if pages or child_pages else [document.id]
    shown_empty = (
        set(candidate_ids) if not pages else {str(p["id"]) for p in pages if not p["has_content"]}
    )
    if shown_empty:
        readings = db.query_in(ContentRepresentation, "document_id", candidate_ids)
        # The stored text is a cache of the lines' readings; one that is empty while the lines have
        # readings (a write that missed the refresh) is derived now, with its line map (#6579).
        missed = sorted(
            shown_empty
            & {
                str(r.document_id)
                for r in readings
                if r.segment_id is not None and r.retracted_at is None and r.content and r.content.strip()
            }
        )
        if missed and ensure_current(db, missed, even_if_stamped=True):
            document = db.get(Document, document.id) or document
            child_pages = [db.get(Document, p.id) or p for p in child_pages]
            pages = transcript_pages(document, child_pages)
        if pages:
            # A reading stored on the page itself belongs to no line (#6470).
            pages = with_page_level_readings(pages, readings)
    annotations_payload: list[dict[str, object]] | None = None
    compare_payload: dict[str, object] | None = None
    if artifact_id:
        # The ARTIFACT view (Daniel, 2026-08-30): render exactly this
        # artifact - it outranks the representation switcher, and the
        # payload's representation names the artifact's own type so the
        # template styles it like its family.
        view_artifact = db.get(Artifact, artifact_id)
        if view_artifact is None:
            raise HTTPException(404, f"Artifact not found: {artifact_id}")
        representation = view_artifact.artifact_type or "artifact"
        pages = artifact_pages(pages, view_artifact)
    elif representation == ANNOTATIONS_REPRESENTATION:
        # The annotation review surface (Daniel, 2026-08-30 ruling 5): the
        # scope's markup, grouped by page, each entry cited to its page. The
        # annotations table is small and scope filtering spans three anchor
        # columns, so this filters in Python the way the list route does.
        scope = set(doc_scope)
        scoped = [
            ann
            for ann in db.query(Annotation)
            if {ann.document_id, ann.page_id, ann.folder_id} & scope
        ]
        annotations_payload = annotation_groups(scoped, pages)
    elif representation == COMPARE_REPRESENTATION:
        # The compare view (Daniel, 2026-08-30 ruling 6): the scope's recent
        # artifacts of the named type(s), side by side, labeled with their
        # real provenance and word-diffed against the column to their left.
        types = [t for t in (compare_types or "").split(",") if t]
        scope_ids = sorted({document.id, *(str(page["id"]) for page in pages)})
        artifacts = db.query_in(Artifact, "document_id", scope_ids)
        compare_payload = compare_columns(artifacts, types)
    elif representation and representation != "content":
        # The representation switcher re-requests THIS page with a
        # `representation` parameter — same scope, same renderer, different
        # reading. Latest artifact of that type per section (2026-08-29).
        artifacts = db.query_in(Artifact, "document_id", [str(p["id"]) for p in pages])
        pages = represented_pages(pages, artifacts, representation)
    order_followed = False
    if order_id and not artifact_id and representation in (None, "", "content"):
        order_followed = _follow_order(db, pages, order_id)
    if not artifact_id and representation in (None, "", "content"):
        # The line map (3c part c): a sidecar, never a change to the text or its markup.
        for page in pages:
            if page.get("has_content") and page.get("id") and "reading_level" not in page and "lines" not in page:
                page["lines"] = page_line_map(db, str(page["id"]), str(page["content"]))
    # Two sources, and which one applied decides whether the transcript has to
    # travel at all. When it comes from the page children it is `transcript_text`
    # — a PURE function of `pages` — so the client can rebuild it byte-for-byte.
    #
    # A page-filtered view ALWAYS derives from the (filtered) pages: the
    # document's own `page_content` is the WHOLE document's text, which would
    # silently widen a two-page selection back to everything. The same rule
    # covers a region-scoped view (the parent's text is not the region list)
    # and a representation view (the artifacts' text is not the document's).
    if (
        document.page_content
        and selected_page_ids is None
        and not region_scoped
        and not order_followed
        and not (representation and representation != "content")
    ):
        transcript = _strip_document_rtf(document.page_content)
        transcript_source = TRANSCRIPT_FROM_DOCUMENT
    else:
        transcript = transcript_text(pages)
        transcript_source = TRANSCRIPT_FROM_PAGES

    document_payload = {
        "id": document.id,
        "name": document.name,
        "doc_type": document.doc_type.value,
        "file_type": document.file_type.value if document.file_type else None,
        # Sent ONLY when it is not derivable. Every page's text already rides in
        # `pages` below, and `transcript_text` just re-joins those same strings
        # with "Page N" headers — so shipping both put the ENTIRE document text
        # on the wire twice. Measured on a 20-page document: 135.7 KB of
        # document JSON for 68 KB of unique text, exactly 2x. The client rebuilds
        # it with the identical join, so claim `source_char_start`/`_end` offsets
        # — which index into this exact string — stay valid to the byte.
        "page_content": transcript if transcript_source == TRANSCRIPT_FROM_DOCUMENT else None,
        # Which reading applies, stated rather than inferred from a null: the
        # client must never have to guess whether an absent transcript means
        # "derive it" or "this document has none".
        "transcript_source": transcript_source,
        # Which representation this view reads ("content" = the live text).
        # Stated so the page never has to infer it from its own URL.
        "representation": representation or "content",
        # Every page in sequence, empty ones included (#4356) — the reader
        # renders this list, so reader page N is preview page N.
        "pages": pages,
        # The markup review surface (ruling 5): non-null ONLY under
        # ?representation=annotations — page-grouped, page-cited entries.
        "annotations": annotations_payload,
        # The compare view (ruling 6): non-null ONLY under
        # ?representation=compare — labeled columns with word-diff tokens.
        "compare": compare_payload,
        # Why the knowledge graph is missing from this view, or null (#8393).
        "kg_error": kg_error,
    }

    return _templates().TemplateResponse(
        request=request,
        name="document_view.html",
        context={
            "document": document,
            "transcript": transcript,
            "document_json": _json_for_script(document_payload),
            "entities_json": _json_for_script(entity_payload),
            "claims_json": _json_for_script(claim_payload),
            "kg_error": kg_error,
        },
    )


@router.get("/kg/global", response_class=HTMLResponse, openapi_extra=BULK, dependencies=[Depends(whole_library_reader_only)])
@off_loop
def global_kg_view(
    request: Request,
    db: Database = Depends(get_library_database),
) -> HTMLResponse:
    """Render the shared KG web pane without document scoping.

    Used by OntologyBrowser graph mode so sidebar + inspector run through the
    same WebKit renderer path.
    """
    entity_count = db.count(KnowledgeEntity)
    claim_count = db.count(KnowledgeClaim)
    entities = db.query_page(KnowledgeEntity, limit=_GLOBAL_KG_LIMIT)
    entities_by_id = {entity.id: entity for entity in entities}
    from fichero_server.knowledge.trash_visibility import live_claims

    claims = live_claims(db.query_page(KnowledgeClaim, limit=_GLOBAL_KG_LIMIT))  # a superseded statement is out (#8575)

    document_payload = {
        "id": "__kg_global__",
        "name": "Knowledge Graph",
        "doc_type": "kg",
        "file_type": None,
        "page_content": "",
        "pages": [],
        "graph_summary": {
            "shown_entities": len(entities),
            "total_entities": entity_count,
            "shown_claims": len(claims),
            "total_claims": claim_count,
        },
    }
    entity_payload = [
        {
            "id": entity.id,
            "canonical_name": entity.canonical_name,
            "entity_type": entity.entity_type.value,
            "aliases": list(entity.aliases or []),
        }
        for entity in entities
    ]
    claim_payload = _claim_payload(claims, entities_by_id)

    return _templates().TemplateResponse(
        request=request,
        name="document_view.html",
        context={
            "document": SimpleNamespace(name="Knowledge Graph"),
            "transcript": "",
            "document_json": _json_for_script(document_payload),
            "entities_json": _json_for_script(entity_payload),
            "claims_json": _json_for_script(claim_payload),
        },
    )
