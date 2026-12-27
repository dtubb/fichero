"""docs.set-language-script (#8460): the undoable action that sets a document's language (BCP 47) and script (ISO 15924).

The route is `api/routes/document/language_script.py`; the CLI command is `fichero_cli/commands/language_script.py`.
The stored values are the engine's own: the language's canonical name, the script's code, both a person's setting
(`source=user`), so re-detection does not overwrite them. Values are resolved before any write.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.core.timeutil import utc_now
from fichero_server.db import Database
from fichero_server.models import Document


class DocumentLanguageScriptRequest(BaseModel):
    """The documents to change, by id, folder or name prefix, and what to set."""

    model_config = ConfigDict(extra="forbid")

    document_ids: list[str] | None = Field(default=None, description="The documents to change, by id.")
    folder_id: str | None = Field(default=None, description="Every document inside this folder, at any depth.")
    name_prefix: str | None = Field(default=None, description="Every document whose name starts with this.")
    language: str | None = Field(default=None, description="The language, a BCP 47 tag (e.g. 'it') or a language name.")
    script: str | None = Field(default=None, description="The script, an ISO 15924 code (e.g. 'Latn') or a script name.")

    @model_validator(mode="after")
    def _selector_and_value(self) -> "DocumentLanguageScriptRequest":
        if not (self.document_ids or self.folder_id or self.name_prefix):
            raise ValueError("say which documents: document_ids, folder_id or name_prefix")
        if self.language is None and self.script is None:
            raise ValueError("say what to set: language, script or both")
        return self


class DocumentLanguageScriptResponse(BaseModel):
    updated: int
    document_ids: list[str]
    audit_id: str | None = Field(default=None, description="The audited action: undoing it puts each document's language and script back.")


def _row(db: Database, document_id: str) -> Document:
    doc = db.get(Document, document_id)
    if doc is None or doc.deleted_at is not None:
        raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")
    return doc


def _live_children(db: Database, parent_id: str | None) -> list[Document]:
    return [d for d in db.query_committed(Document, parent_id=parent_id) if d.deleted_at is None]


def _folder_ids(db: Database, root_id: str) -> list[str]:
    stack, found = [root_id], []
    while stack:
        current = stack.pop()
        found.append(current)
        stack.extend(child.id for child in _live_children(db, current))
    return found


def set_language_script_impl(
    db: Database, request: DocumentLanguageScriptRequest
) -> tuple[list[str], list[dict[str, Any]]]:
    """Set the values on the selection (the union of the ids, the folder's documents and the prefix matches, each once).

    Returns ``(updated_ids, before_snapshots)``."""
    from fichero_server.llm.language_policy import SOURCE_USER, STATUS_KNOWN, build_language_meta, set_user_language
    from fichero_server.recipes.names import language_name, resolve_language, resolve_script

    try:
        language = language_name(resolve_language(request.language.strip())) if request.language is not None else None
        script = resolve_script(request.script) if request.script is not None else None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    selected: dict[str, None] = {}
    for raw_id in request.document_ids or []:
        if str(raw_id).strip():
            selected[_row(db, str(raw_id).strip()).id] = None
    if request.folder_id:
        for document_id in _folder_ids(db, _row(db, request.folder_id).id):
            selected[document_id] = None
    if request.name_prefix:
        for doc in db.query_committed(Document):
            if doc.deleted_at is None and (doc.name or "").startswith(request.name_prefix):
                selected[doc.id] = None

    updated_ids: list[str] = []
    before_snapshots: list[dict[str, Any]] = []
    for document_id in selected:
        doc = _row(db, document_id)
        before_snapshots.append(doc.model_dump(mode="json"))
        if language is not None:
            set_user_language(doc, language)
        if script is not None:
            doc.script = script
            doc.script_meta = build_language_meta(status=STATUS_KNOWN, source=SOURCE_USER, basis="asserted by a user")
        doc.updated_at = utc_now()
        db.save(doc)
        updated_ids.append(doc.id)
    return updated_ids, before_snapshots


def _invert(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    if not before:
        return None
    return ("document.restore", {"documents": before.get("documents", [])})


@action("document.set_language_script", DocumentLanguageScriptRequest, domains=["document"], undoable=True, invert=_invert)
def _action_set_language_script(
    db: Database, params: DocumentLanguageScriptRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    updated_ids, before_snapshots = set_language_script_impl(db, params)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=updated_ids,
        before={"documents": before_snapshots},
        after={"document_ids": updated_ids},
        emit_type="document.updated" if updated_ids else None,
        document_ids=updated_ids,
    )
    return {"updated": len(updated_ids), "document_ids": updated_ids}, spec
