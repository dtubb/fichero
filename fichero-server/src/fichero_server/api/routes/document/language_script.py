"""PATCH /api/documents/language-script (#8460): set the language and/or script of one or many documents."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from fichero_server.actions.document_language_script import DocumentSetLanguageScriptParams
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database_for_write
from fichero_server.db import Database

router = APIRouter()


@router.patch("/language-script")
async def set_documents_language_script(
    request: DocumentSetLanguageScriptParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    """Set the language and/or script of one or many documents, audited and undoable (#8460)."""
    from fichero_server.api.routes.document.documents import _run_document_write

    result = await _run_document_write(
        registry.invoke, db, "document.set_language_script", request.model_dump(mode="json", exclude_unset=True), ctx
    )
    return result.result
