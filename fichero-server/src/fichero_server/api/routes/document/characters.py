"""`GET /api/characters?document_id=` — the characters of a page's reading and the ones outside its declared script (#8597).

The Reader's Characters and Out of script views read this; so do the CLI and MCP, which is how recipes and the reader
bake-off flag out-of-script output. The declared script is the one the page's own facts state (page, folder, project),
never one detected from the letters: a detection would certify the wrong machine reading it is meant to catch (#8352).
The whole-reading verdict (`wrong_script`, `script_share`) is `script_guard`'s, the same function the page failure uses.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from fichero_server.api.main import get_library_database
from fichero_server.api.routes.document.source_settings import _text_of
from fichero_server.db import Database
from fichero_server.llm import character_inventory as inventory
from fichero_server.llm.language_policy import RESOLVED, resolve_script, stated_source
from fichero_server.llm.script_guard import check_script, script_share
from fichero_server.models import Document
from fichero_server.models.source_declarations import project_facts

router = APIRouter(prefix="/characters")


class CharacterRow(BaseModel):
    """One character: its code point, Unicode name, category and script, and how often the reading uses it."""

    code_point: str = Field(description="U+ and four or more hex digits")
    name: str
    category: str = Field(description="Unicode general category (Ll, Mn, Co, ...)")
    script: Optional[str] = Field(default=None, description="ISO 15924 code from Scripts.txt")
    count: int = Field(description="How often the reading uses it; 0 for a table character it never uses")
    used: bool


class CharacterFinding(BaseModel):
    """A character outside the declared script, or one of the other kinds of out-of-script character."""

    kind: str = Field(description="another_script, private_use, compatibility, combining_stack or control")
    code_point: str
    name: str
    category: str
    script: Optional[str] = None
    line: int = Field(description="1-based line of the reading")
    column: int = Field(description="1-based column on that line")


class CharactersResponse(BaseModel):
    document_id: str
    script: Optional[str] = Field(default=None, description="The declared ISO 15924 script; null when nothing states one")
    total_letters: int
    script_share: Optional[float] = Field(default=None, description="Share of the letters in the declared script; null when none is declared or too few letters")
    wrong_script: Optional[str] = Field(default=None, description="The whole-reading verdict's sentence when most letters are in another script; null otherwise")
    counts: dict[str, int] = Field(description="Findings per kind; the view's tab count")
    inventory: list[CharacterRow] = Field(description="Every character the reading uses")
    table: list[CharacterRow] = Field(description="The declared script's characters, from Scripts.txt, with counts; empty when no script is declared")
    findings: list[CharacterFinding]


def declared_script(db: Database, document: Document) -> str | None:
    """The script the page's own facts state, or None: a detection from the text is not a declaration (#8352)."""
    get_parent = lambda i: db.get(Document, i)  # noqa: E731
    found = resolve_script(document=document, project=project_facts(db),
                           source=stated_source(get_parent, document, "script"))
    return found.language if found.status == RESOLVED else None


def _characters_for(db: Database, document_id: str) -> CharactersResponse:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")
    text = _text_of(db, None, document) or ""
    declared = declared_script(db, document)
    result = inventory.characterise(text, declared)
    flag = check_script(text, declared) if declared else None
    return CharactersResponse(
        document_id=document.id,
        script=declared,
        total_letters=result.total_letters,
        script_share=script_share(text, declared),
        wrong_script=flag.reason if flag else None,
        counts=result.counts,
        inventory=[_row(row) for row in result.inventory],
        table=[_row(row) for row in result.table],
        findings=[
            CharacterFinding(kind=f.kind, code_point=f.char.cp, name=f.char.name, category=f.char.category,
                             script=f.char.script, line=f.line, column=f.column)
            for f in result.findings
        ],
    )


def _row(row: inventory.TableRow) -> CharacterRow:
    return CharacterRow(code_point=row.char.cp, name=row.char.name, category=row.char.category,
                        script=row.char.script, count=row.count, used=row.used)


@router.get("", response_model=CharactersResponse)
def get_characters(
    document_id: str = Query(..., description="The page or document whose reading to inspect"),
    db: Database = Depends(get_library_database),
) -> CharactersResponse:
    """`GET /api/characters?document_id=` — the reading's per-character inventory and its out-of-script findings,
    against the script its own facts declare. Read-only."""
    return _characters_for(db, document_id)
