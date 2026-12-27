"""The audited action behind the imported sign lists (`api/routes/document/sign_lists.py` is its HTTP surface; #5330)."""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.actions.provenance_kind import provenance_kind_from_ctx
from fichero_server.db import Database
from fichero_server.models.signs import CODE_POINT, SignList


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


class SignListUnimportParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    list_id: str = Field(min_length=1)


def _invert(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    return ("sign.list.unimport", {"list_id": after["list_id"]}) if after else None


@action("sign.list.import", SignListImportParams, domains=["sign"], undoable=True, invert=_invert, redo_via_own_invert=True)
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


@action("sign.list.unimport", SignListUnimportParams, domains=["sign"], undoable=False)
def _action_sign_list_unimport(db: Database, params: SignListUnimportParams, ctx: ActionContext):
    """Remove an imported sign list: the inverse of `sign.list.import`."""
    lst = db.get(SignList, params.list_id)
    if lst is None:
        raise HTTPException(status_code=404, detail="that sign list is not imported")
    db.delete(lst)
    spec = ChangeSpec(
        domains=["sign"], target_ids=[params.list_id], before=None,
        after={"list_id": params.list_id}, emit_type="sign.list.unimported",
    )
    return {"list_id": params.list_id}, spec
