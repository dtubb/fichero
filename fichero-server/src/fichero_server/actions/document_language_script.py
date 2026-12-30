"""document.set_language_script (#8460): set the language and/or script of one or many documents, one audited,
undoable action for the whole selection. The route (`PATCH /api/documents/language-script`) and document creation
both write through `apply_language_script`."""

from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.core.timeutil import utc_now
from fichero_server.db import Database
from fichero_server.models import Document


class DocumentSetLanguageScriptParams(BaseModel):
    """Params for document.set_language_script (#8460): one or many documents, and at least one fact.

    Omitted facts are left as they are. ``language`` is recorded as a user assertion through the same
    resolver as ``document.set_language``; ``script`` is an ISO 15924 code, checked by the same refusal.
    """

    document_ids: list[str] = Field(default_factory=list, description="The documents to set, by id.")
    folder_id: str | None = Field(default=None, description="Set the documents directly inside this folder.")
    name_prefix: str | None = Field(
        default=None,
        description="Set the documents whose file name starts with this, case-sensitive. Scoped to folder_id when given.",
    )
    language: str | None = Field(default=None, description="The language they are written in, by name.")
    script: str | None = Field(default=None, description="The ISO 15924 script code they are written in, e.g. Latn.")

    @model_validator(mode="after")
    def _needs_a_selector(self) -> "DocumentSetLanguageScriptParams":
        if not self.document_ids and self.folder_id is None and self.name_prefix is None:
            raise ValueError("give document_ids, a folder_id, or a name_prefix to say which documents to set.")
        return self


class LanguageScriptFields(BaseModel):
    """The two optional facts a document's create request may carry (#8460)."""

    language: str | None = Field(default=None, min_length=1, description="The language they are written in, by name.")
    script: str | None = Field(default=None, description="The ISO 15924 script code they are written in, e.g. Latn.")

    def apply_to(self, doc: Document, db: Database) -> Document:
        apply_language_script(doc, language=self.language, script=self.script, db=db)
        return doc


def apply_language_script(doc: Document, *, language: str | None, script: str | None, db: Database | None = None) -> None:
    """Record a user's language and/or script on one document: the one writer the action and creation share.
    With ``db`` the script is checked as an ISO 15924 code first. A fact left None stays as it is."""
    from fichero_server.llm.language_policy import SOURCE_USER, STATUS_KNOWN, build_language_meta, set_user_language
    from fichero_server.models.source_declarations import assert_known_script

    if script is not None and db is not None:
        assert_known_script(db, script)

    if language is not None:
        set_user_language(doc, language)
    if script is not None:
        doc.script = script
        doc.script_meta = build_language_meta(status=STATUS_KNOWN, source=SOURCE_USER, basis="asserted by a user")


def _invert_restore_documents(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    """Each document's full prior snapshot is restored verbatim."""
    if not before or not before.get("documents"):
        return None
    return ("document.restore", {"documents": before["documents"]})


def _select(db: Database, params: DocumentSetLanguageScriptParams) -> list[Document]:
    if params.document_ids:
        docs = []
        for doc_id in params.document_ids:
            doc = db.get(Document, doc_id)
            if doc is None or doc.deleted_at:
                raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")
            docs.append(doc)
    elif params.folder_id is not None:
        docs = [d for d in db.query(Document, parent_id=params.folder_id) if not d.deleted_at]
    else:
        docs = [d for d in db.query(Document) if not d.deleted_at]
    if params.document_ids and params.folder_id is not None:
        docs = [d for d in docs if d.parent_id == params.folder_id]
    if params.name_prefix is not None:
        docs = [d for d in docs if (d.name or "").startswith(params.name_prefix)]
    return docs


@action(
    "document.set_language_script",
    DocumentSetLanguageScriptParams,
    domains=["document"],
    undoable=True,
    invert=_invert_restore_documents,
)
def _action_set_document_language_script(
    db: Database, params: DocumentSetLanguageScriptParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.models.source_declarations import assert_known_script

    if params.language is None and params.script is None:
        raise HTTPException(status_code=422, detail="give a language, a script, or both.")
    language = params.language.strip() if params.language is not None else None
    if params.language is not None and not language:
        raise HTTPException(status_code=422, detail="language must be a language name, not blank.")
    if params.script is not None:
        assert_known_script(db, params.script)

    docs = _select(db, params)
    befores = [doc.model_dump(mode="json") for doc in docs]
    for doc in docs:
        apply_language_script(doc, language=language, script=params.script)
        doc.updated_at = utc_now()
        db.save(doc)

    ids = [doc.id for doc in docs]
    spec = ChangeSpec(
        domains=["document"],
        target_ids=ids,
        before={"documents": befores},
        after={"documents": [doc.model_dump(mode="json") for doc in docs]},
        emit_type="document.updated",
        document_ids=ids,
    )
    return {"updated": len(ids), "document_ids": ids}, spec
