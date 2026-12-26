"""Several attributed sign lists, imported from CSV (`decipher.list.several`, `decipher.list.import`; #5330).

Spec: `undeciphered-scripts.md`, "Sign lists". The project's own list is its declared signs
(`signs.py`); an imported list is a `SignList`, kept with its authority beside it.

Not built here: versioning a list, concordance claims, reading a text through a list.
"""

from __future__ import annotations

import csv
import io
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.api.routes.document.signs_answer import ActionAnswer
from fichero_server.api.routes.document.segments import provenance_kind_from_ctx
from fichero_server.db import Database
from fichero_server.models.signs import CODE_POINT, SignList

router = APIRouter(prefix="/lists")


class SignListImportParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    authority: str = Field(min_length=1)
    csv: str = Field(min_length=1, max_length=2_000_000)


def _entries(text: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(text))
    if "number" not in (reader.fieldnames or []):
        raise HTTPException(status_code=422, detail="the CSV needs a header with a `number` column")
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row_no, row in enumerate(reader, start=2):  # the header is row 1
        number = (row.get("number") or "").strip()
        if not number:
            raise HTTPException(status_code=422, detail=f"row {row_no}: no number")
        if number in seen:
            raise HTTPException(status_code=422, detail=f"row {row_no}: number {number!r} is repeated")
        seen.add(number)
        code_point = (row.get("code_point") or "").strip().upper() or None
        if code_point is not None and not CODE_POINT.match(code_point):
            raise HTTPException(status_code=422, detail=f"row {row_no}: a code point is written U+XXXX, not {code_point!r}")
        entries.append({"number": number, "name": (row.get("name") or "").strip() or None, "code_point": code_point})
    if not entries:
        raise HTTPException(status_code=422, detail="the CSV has no rows")
    return entries


@action("sign.list.import", SignListImportParams, domains=["sign"], undoable=False)
def _action_sign_list_import(db: Database, params: SignListImportParams, ctx: ActionContext):
    """Import a published sign list from CSV, whole or not at all."""
    key = f"{params.authority.casefold()}\n{params.name.casefold()}"
    if db.query_fields(SignList, ["id"], key=key):
        raise HTTPException(status_code=409, detail=f"{params.authority!r} {params.name!r} is already imported")
    entries = _entries(params.csv)
    lst = SignList(
        name=params.name, authority=params.authority, key=key, entries=entries, entry_count=len(entries),
        provenance_kind=provenance_kind_from_ctx(ctx), created_by=ctx.actor or None,
    )
    db.save(lst)
    spec = ChangeSpec(
        domains=["sign"], target_ids=[lst.id], before=None,
        after={"list_id": lst.id, "entries": len(lst.entries)}, emit_type="sign.list.imported",
    )
    return {"list_id": lst.id, "entries": len(lst.entries)}, spec


class SignListSummary(BaseModel):
    id: str
    name: str
    authority: str
    entry_count: int
    source_format: str


class SignListsResponse(BaseModel):
    items: list[SignListSummary]
    total: int


@router.post("/import", response_model=ActionAnswer)
def import_sign_list(
    body: SignListImportParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ActionAnswer:
    result = registry.invoke(db, "sign.list.import", body.model_dump(), ctx)
    return ActionAnswer(ok=result.ok, result=result.result, audit_id=result.audit_id)


@router.get("", response_model=SignListsResponse)
def list_sign_lists(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_library_database),
) -> SignListsResponse:
    """The imported lists, without their entries (never read), by authority; one page."""
    rows = sorted(db.query_fields(SignList, ["id", "name", "authority", "entry_count", "source_format"]),
                  key=lambda s: (s.authority.casefold(), s.name.casefold()))
    return SignListsResponse(total=len(rows), items=[
        SignListSummary(id=s.id, name=s.name, authority=s.authority, entry_count=s.entry_count,
                        source_format=s.source_format) for s in rows[offset:offset + limit]
    ])


@router.get("/{list_id}", response_model=SignList)
def get_sign_list(list_id: str, db: Database = Depends(get_library_database)) -> SignList:
    lst = db.get(SignList, list_id)
    if lst is None:
        raise HTTPException(status_code=404, detail=f"Sign list not found: {list_id}")
    return lst
