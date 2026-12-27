"""PATCH /api/documents/language-script (#8460, `docs.set-language-script`): the route over the action
`document.set_language_script` (actions/document_language_script.py). Registered before `documents.router`
so `/language-script` is never read as a document id. A plain `def`: FastAPI runs it in its threadpool, off the loop."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from fichero_server.actions.document_language_script import DocumentLanguageScriptRequest, DocumentLanguageScriptResponse
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database_for_write
from fichero_server.db import Database

router = APIRouter()


@router.patch("/language-script", response_model=DocumentLanguageScriptResponse)
def set_language_script_documents(
    request: DocumentLanguageScriptRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> DocumentLanguageScriptResponse:
    """Set the language (BCP 47) and/or script (ISO 15924) of documents, by id, folder or name prefix."""
    result = registry.invoke(db, "document.set_language_script", request.model_dump(mode="json"), ctx)
    return DocumentLanguageScriptResponse.model_validate({**result.result, "audit_id": result.audit_id})
