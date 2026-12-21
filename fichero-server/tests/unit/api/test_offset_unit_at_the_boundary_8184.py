"""One offset unit at the API boundary, converted exactly once (#8184 items 4 and 5).

A person's selection and the Reader's DOM count UTF-16 code units; Python slices code points. A supplementary-plane
character (Linear B, Brahmi, Phoenician, rare CJK, emoji) is one code point and two UTF-16 units. Synthetic text only.
"""

from __future__ import annotations

import pytest

from fichero_server.api.routes.system.views import _claim_payload, annotation_groups
from fichero_server.core.utf16_offsets import codepoint_range_to_utf16_range
from fichero_server.models.knowledge import Annotation, AnnotationKind, KnowledgeClaim

# (name, a supplementary-plane character, the quoted word, text after it)
FAMILIES = [
    ("latin-linear-b", "\U00010000", "Petrus", "!"),
    ("latin-mufi", "\U0001F600", "ꝑdicta", ""),
    ("rtl", "\U00010900", "كتاب", "،"),
    ("no-space", "\U00020000", "東京", "東京"),
    ("abugida", "\U00011013", "कि", "की"),
]


def _utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


@pytest.mark.parametrize(("family", "astral", "word", "after"), FAMILIES, ids=[f[0] for f in FAMILIES])
def test_a_review_quotation_is_the_selected_text_after_a_supplementary_character(family, astral, word, after):
    content = f"{astral}{word}{after}"
    start = _utf16_len(astral)  # the selection as the app sends it: UTF-16
    end = start + _utf16_len(word)
    page = {"id": "p1", "number": 1, "label": "Page 1", "content": content, "has_content": True}
    ann = Annotation(document_id="p1", kind=AnnotationKind.highlight, char_start=start, char_end=end, color="#FFFF00")
    groups = annotation_groups([ann], [page])
    assert groups[0]["entries"][0]["anchored_text"] == word


@pytest.mark.parametrize(("family", "astral", "word", "after"), FAMILIES, ids=[f[0] for f in FAMILIES])
def test_a_claim_reaches_the_reader_as_utf16_offsets_that_select_its_quotation(family, astral, word, after):
    transcript = f"Page 1\n{astral}{word}{after}"
    cp_start = transcript.index(word)  # what the extractor stores: code points
    claim = KnowledgeClaim(
        text=word, source_document_id="d1", source_char_start=cp_start, source_char_end=cp_start + len(word)
    )
    [payload] = _claim_payload([claim], {}, transcript)
    units = transcript.encode("utf-16-le")
    selected = units[payload["source_char_start"] * 2 : payload["source_char_end"] * 2].decode("utf-16-le")
    assert selected == word  # what the Reader's JavaScript slice selects
    assert (payload["source_char_start"], payload["source_char_end"]) == codepoint_range_to_utf16_range(
        transcript, cp_start, cp_start + len(word)
    )


def test_a_claim_with_no_span_or_no_transcript_keeps_its_offsets_as_they_are():
    claim = KnowledgeClaim(text="x", source_document_id="d1", source_char_start=3, source_char_end=5)
    [with_none] = _claim_payload([claim], {}, None)
    assert (with_none["source_char_start"], with_none["source_char_end"]) == (3, 5)
    bare = KnowledgeClaim(text="x", source_document_id="d1")
    [no_span] = _claim_payload([bare], {}, "Page 1\nabc")
    assert (no_span["source_char_start"], no_span["source_char_end"]) == (None, None)


@pytest.mark.parametrize(("family", "astral", "word", "after"), FAMILIES, ids=[f[0] for f in FAMILIES])
def test_a_promoted_annotation_stores_the_claim_span_in_code_points(db, family, astral, word, after):
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.models import Document

    content = f"{astral}{word}{after}"
    doc = Document(name="doc.txt", page_content=content)
    db.save(doc)
    ctx = ActionContext(actor="dave", library_path="/lib/test.fichero")
    start = _utf16_len(astral)
    made = registry.invoke(
        db,
        "annotation.create",
        {"document_id": doc.id, "kind": "highlight", "text": word, "char_start": start, "char_end": start + _utf16_len(word)},
        ctx,
    )
    promoted = registry.invoke(db, "annotation.promote_to_claim", {"annotation_id": made.result["id"]}, ctx)
    claim = db.get(KnowledgeClaim, promoted.result["claim_id"])
    assert claim.source_excerpt == word
    assert content[claim.source_char_start : claim.source_char_end] == word
