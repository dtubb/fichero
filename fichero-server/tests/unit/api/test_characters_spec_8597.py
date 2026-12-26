"""The engine half of the Reader's Characters and Out of script views, to the #8597 spec.

WHY: a reading's out-of-script characters must be found with their kind, code point and line, and its per-character
counts must match the reading. The findings come from `character_inventory.characterise` and the route
`GET /api/characters`; these tests pin the two cases the issue names.
"""
from __future__ import annotations

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.routes.document.characters import _characters_for
from fichero_server.llm.character_inventory import KIND_ANOTHER_SCRIPT, KIND_PRIVATE_USE, characterise
from fichero_server.models import Document, DocType, FileType, Status

ALAPH, BETH = "ܐ", "ܒ"
PRIVATE_USE = ""


def _syriac_page(db, text: str) -> Document:
    doc = Document(name="syriac.jpg", doc_type=DocType.page, file_type=FileType.image,
                   path="/path/syriac.jpg", status=Status.completed, page_content=text)
    db.save(doc)
    registry.invoke(db, "source_setting.set",
                    {"level": "node", "target_id": doc.id, "key": "script", "value": "Syrc"},
                    ActionContext(actor="historian", is_bootstrap=True))
    return doc


def test_a_latin_letter_and_a_private_use_character_in_a_syriac_page_are_exactly_two_findings(db):
    """Spec: one Latin `a` on line 1 and one U+E000 on line 2 are the page's only findings, each with kind,
    code point and line."""
    page = _syriac_page(db, f"{ALAPH}{BETH}a\n{ALAPH}{PRIVATE_USE}")
    result = _characters_for(db, page.id)
    assert [(f.kind, f.code_point, f.line) for f in result.findings] == [
        (KIND_ANOTHER_SCRIPT, "U+0061", 1),
        (KIND_PRIVATE_USE, "U+E000", 2),
    ]
    assert result.counts == {KIND_ANOTHER_SCRIPT: 1, KIND_PRIVATE_USE: 1}


def test_the_inventory_counts_match_the_reading():
    """Spec: each character's count is how often the reading uses it; a table character never used counts 0."""
    result = characterise(f"{ALAPH}{BETH}{ALAPH}\n{ALAPH}", "Syrc")
    counts = {row.char.cp: row.count for row in result.inventory}
    assert counts == {"U+0710": 3, "U+0712": 1}
    assert result.total_letters == 4
    unused = next(row for row in result.table if row.char.cp == "U+0715")
    assert unused.count == 0 and unused.used is False
