"""Several attributed sign lists, imported from CSV (`decipher.list.several`, `decipher.list.import`; #5330).

Spec: `undeciphered-scripts.md`, "Sign lists". The project's own list is its declared signs
(`signs.py`); an imported list is a `SignList`, kept with its authority beside it.

Not built here: versioning a list, concordance claims, reading a text through a list.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.actions.sign_lists import SignListImportParams
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.api.routes.document.signs_answer import ActionAnswer
from fichero_server.db import Database
from fichero_server.models.signs import SignList

router = APIRouter(prefix="/lists")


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
