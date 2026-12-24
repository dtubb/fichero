"""An agent note's anchor is a `SourceAnchor` (`source.builds-on-the-anchor`, #8185; manager ruling 2026-12-24).

The old shape (`AgentNoteSourceAnchor`: a document, a page, a case file, a page label and a character span) is accepted
for one release and converted here, by the agent-memory routes and once at open for the notes already stored:

- the anchor is on the note's document, else its page; a note naming only a case file is on the folder that case file
  names (its id, or the one folder with that name), and one naming none is refused (`CaseFileNotFound`);
- the case file and page label are kept as extra fields of the anchor;
- a page note whose span lies inside one line of the page's stored text (its line map, `cached_line_map`) names that
  line and its reading, and the span is measured on the reading; a span across lines, or a line read from its words,
  stays on the page, measured on the page's text.
"""

from __future__ import annotations

import logging
from typing import Any

from fichero_server.models import AgentNote, AgentNoteSourceAnchor, DocType, Document
from fichero_server.models.anchors import SourceAnchor

logger = logging.getLogger(__name__)
_DONE = "agent_note_anchors_migrated"


class CaseFileNotFound(LookupError):
    """A note names a case file that no folder of this library is."""

    def __init__(self, expediente: str) -> None:
        super().__init__(f"the case file {expediente!r} names no folder in this library: give its folder's id")


def case_file_id(db: Any, expediente: str) -> str:
    """The folder a case file names: its id, or the one folder with that name."""
    if db.get(Document, expediente) is not None:
        return expediente
    named = [d for d in db.query(Document, name=expediente) if d.doc_type == DocType.folder]
    if len(named) != 1:
        raise CaseFileNotFound(expediente)
    return named[0].id


def note_anchor(db: Any, anchor: SourceAnchor | AgentNoteSourceAnchor) -> SourceAnchor:
    """The note's anchor as a `SourceAnchor`, placed on a line where its span lies inside one."""
    if isinstance(anchor, AgentNoteSourceAnchor):
        kept = {key: value for key in ("expediente", "page_label") if (value := getattr(anchor, key)) is not None}
        document_id = anchor.document_id or anchor.page_id or case_file_id(db, anchor.expediente or "")
        anchor = SourceAnchor(document_id=document_id, page_id=anchor.page_id, char_start=anchor.char_start,
                              char_end=anchor.char_end, **kept)
    return _placed(db, anchor)


def _placed(db: Any, anchor: SourceAnchor) -> SourceAnchor:
    if anchor.segment_id or anchor.page_id is None or anchor.char_start is None or anchor.char_end is None:
        return anchor
    from fichero_server.actions.page_text_cache import cached_line_map

    page = db.get(Document, anchor.page_id)
    for line in (cached_line_map(db, page.id, page.page_content or "") or []) if page is not None else []:
        if line["representation_id"] and line["char_start"] <= anchor.char_start and anchor.char_end <= line["char_end"]:
            return anchor.model_copy(update={
                "segment_id": line["segment_id"], "representation_id": line["representation_id"],
                "char_start": anchor.char_start - line["char_start"], "char_end": anchor.char_end - line["char_start"]})
    return anchor


def migrate_agent_note_anchors(db: Any) -> int:
    """Once per library, at open: every stored note's anchor is converted (`note_anchor`); a note whose case file
    names no folder is left as it is and logged. Marked done in `librarysettings`. Returns how many notes changed."""
    if db.execute_fetchone("SELECT 1 FROM librarysettings WHERE id = ?", [_DONE]) is not None:
        return 0
    changed = 0
    for note in db.query(AgentNote):
        try:
            anchor = note_anchor(db, note.source_anchor)
        except CaseFileNotFound as exc:
            logger.error("Agent note %s keeps its old anchor: %s", note.id, exc)
            continue
        if anchor != note.source_anchor:
            note.source_anchor = anchor
            db.save(note)
            changed += 1
    db.execute("INSERT INTO librarysettings (id, value, updated_at) VALUES (?, '1', now()) ON CONFLICT (id) DO NOTHING",
               [_DONE])
    return changed
