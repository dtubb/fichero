"""Knowledge-graph rendering routes."""

from __future__ import annotations

import logging
from fichero_server.core.timeutil import utc_now

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from fichero_server.api.library_header import require_library_path
from fichero_server.api.main import whole_library_reader_only, get_library_database, get_library_database_for_write, read_check
from fichero_server.api.auth import action_context
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.db import Database
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity
# NOTE: fichero_server.llm is imported inside the one handler that uses it (#3950).
# It pulls langchain_core (~600 modules) onto the engine startup path.
from fichero_server.knowledge.paragraph import (
    ParagraphRenderRequest,
    ParagraphRenderResponse,
    render_paragraph_claims,
)

logger = logging.getLogger(__name__)

# Passthrough wrappers, NOT deferred imports at the call sites (#3950).
#
# These names are part of this module's TEST SURFACE — tests patch
# `fichero_server.api.routes.kg.render.<name>`. Two things must both hold:
#   1. the name exists as a module attribute, or mock.patch raises
#      AttributeError ("module has no attribute ...");
#   2. the call site resolves it as a module GLOBAL, so the patch takes effect.
# A function-local import at the call site satisfies NEITHER: it removes the
# attribute AND binds a local that shadows any patch — letting a test pass
# while silently exercising the real implementation. A module-level __getattr__
# (PEP 562) fixes (1) but not (2), because LOAD_GLOBAL inside this module never
# consults it. The wrapper satisfies both and still keeps fichero_server.llm
# (langchain_core) off the engine startup path.


def chat(*args, **kwargs):
    """Passthrough to fichero_server.llm.chat; imports it on first call (#3950)."""
    from fichero_server.llm import chat as _impl  # noqa: PLC0415

    return _impl(*args, **kwargs)


router = APIRouter(dependencies=[Depends(whole_library_reader_only)], prefix="/kg/render", tags=["knowledge-graph"])

# Second router: LLM-driven entity operations under /kg/entities
bio_router = APIRouter(dependencies=[Depends(whole_library_reader_only)], prefix="/kg/entities", tags=["knowledge-graph"])


@router.post(
    "/paragraph",
    response_model=ParagraphRenderResponse,
    summary="Render a deterministic KG paragraph",
    description=(
        "Compose KnowledgeClaim rows into deterministic prose with "
        "bidirectional citation metadata. Consecutive claims sharing the "
        "same subject and verb are folded into one sentence, while the "
        "response preserves marker offsets and source provenance for each "
        "citation."
    ),
)
async def render_paragraph(
    request: ParagraphRenderRequest,
    db: Database = Depends(get_library_database),
    http: Request = None,
    library_path: str = Depends(require_library_path),
) -> ParagraphRenderResponse:
    """Render the supplied claims as a paragraph with citation metadata."""

    claims: list[KnowledgeClaim] = []
    for claim_id in request.claim_ids:
        claim = db.get(KnowledgeClaim, claim_id)
        if claim is None:
            raise HTTPException(status_code=404, detail=f"Claim not found: {claim_id}")
        claims.append(claim)

    # the claims' text and source ids go back: the caller must read the pages they rest on (#6320)
    sources = sorted({c.source_document_id for c in claims if c.source_document_id})
    if sources:
        await read_check(http, library_path, db, sources, deep=False)
    return render_paragraph_claims(claims, style=request.style)


# =============================================================================
# GET /api/kg/entities/{entity_id}/readable — the entry composer (#4832, #4838)
# =============================================================================


class ReadableDate(BaseModel):
    """A clause's date as said: its text, the level it is said at, the basis it was read on and the form written on the page."""

    text: str
    level: str
    basis: str | None = None
    as_written: str | None = None


class ReadablePlace(BaseModel):
    """A clause's place as said: its text, the name read, the basis it was read on and the entity that name opens, when known."""

    text: str
    label: str
    basis: str | None = None
    entity_id: str | None = None


class ReadableClause(BaseModel):
    """One unit of a sentence: the statements it says and where its text sits in the paragraph."""

    start: int
    end: int
    claim_ids: list[str]
    role: str
    revoiced: bool
    state: str
    doubt: str
    sources: int
    date: ReadableDate | None = None
    place: ReadablePlace | None = None


class ReadableSegment(BaseModel):
    """A span of the paragraph and where its characters come from: `claim:<id>:<field>`,
    `table:<language>:<word>` or `punctuation`."""

    start: int
    end: int
    origin: str
    claim_ids: list[str]


class ReadableSentence(BaseModel):
    """One clickable sentence of an entity's readable entry."""

    text: str
    start: int
    end: int
    language: str | None = None
    claim_ids: list[str]
    role: str
    revoiced: bool
    clauses: list[ReadableClause] = []
    segments: list[ReadableSegment] = []


class AlsoMentionedIn(BaseModel):
    """A statement that names the entity without being about it: listed, never narrated."""

    claim_id: str
    text: str
    document_id: str | None = None


class EntityReadableResponse(BaseModel):
    """One entity's readable entry: a paragraph plus its sentence breakdown."""

    entity_id: str
    paragraph: str
    sentences: list[ReadableSentence]
    also_mentioned_in: list[AlsoMentionedIn] = []


@bio_router.get(
    "/{entity_id}/readable",
    response_model=EntityReadableResponse,
    summary="Get the deterministic readable paragraph for a knowledge entity",
    description=(
        "Composes the entity's claims into one readable paragraph, sentence "
        "by sentence, straight from each claim's own stored subject, verb "
        "and object — never an LLM, never a translation. Each sentence "
        "carries the claim id(s) behind it and its character offsets into "
        "the paragraph, so a reader can click a sentence and jump to the "
        "claim (and, later, its highlighted source)."
    ),
)
async def get_entity_readable(
    entity_id: str,
    db: Database = Depends(get_library_database),
) -> EntityReadableResponse:
    """Read-only: the deterministic readable paragraph for one entity."""
    if db.get(KnowledgeEntity, entity_id) is None:
        raise HTTPException(status_code=404, detail=f"Entity not found: {entity_id}")

    # Imported here, not at module load: a broken knowledge/readable.py must cost this route, not the engine's
    # start (#4875, `engine.readable-py-import-is-a-startup-single-point-of-failure`).
    try:
        from fichero_server.knowledge.readable import render_entry_with_mentions
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"The readable paragraph is unavailable: fichero_server.knowledge.readable did not load ({exc}).",
        ) from exc

    sentences, mentions = render_entry_with_mentions(db, entity_id)
    paragraph = " ".join(s["text"] for s in sentences)
    return EntityReadableResponse(
        entity_id=entity_id,
        paragraph=paragraph,
        sentences=[ReadableSentence(**s) for s in sentences],
        also_mentioned_in=[AlsoMentionedIn(**m) for m in mentions],
    )


# =============================================================================
# POST /api/kg/entities/{entity_id}/bio — LLM biography generation (#1361)
# =============================================================================


class EntityBioResponse(BaseModel):
    entity_id: str
    biography: str


def _build_bio_prompt(entity: KnowledgeEntity, claims: list[KnowledgeClaim]) -> str:
    """Build the LLM prompt for biography generation.

    The entity's anchored mentions (the passage each one sits in and the page it is on) are the
    input, so an entity with mentions and no claims still has something to write from (#8375)."""
    lines: list[str] = [
        f"Write a concise biography paragraph (3–5 sentences) for the entity "
        f'"{entity.canonical_name}"',
    ]
    if entity.entity_type:
        lines.append(f"Entity type: {entity.entity_type.value}")
    if entity.aliases:
        lines.append(f"Also known as: {', '.join(entity.aliases)}")

    mentions = [s for s in entity.source_supports if s.source_excerpt]
    if mentions:
        lines.append("\nWhat the sources say of this entity (mentions and the passages around them):")
        for s in mentions[:40]:
            page = f" (page {s.source_page_label})" if s.source_page_label else ""
            lines.append(f'  - "{s.source_excerpt}"{page}')

    if claims:
        lines.append("\nKnown facts (SVO claims from source documents):")
        for c in claims[:40]:
            lines.append(f"  - {c.text}")
    elif not mentions:
        lines.append("\nNo specific claims are available in the knowledge graph yet.")

    lines.append(
        "\nWrite in third-person prose. Be factual and concise. "
        "Do not invent facts not supported by the sources above. "
        "Keep uncertainty as the sources state it."
    )
    if mentions:
        lines.append("After each sentence, give in brackets the page it rests on, e.g. [f. 12r].")
    return "\n".join(lines)


@bio_router.post(
    "/{entity_id}/bio",
    response_model=EntityBioResponse,
    summary="Generate LLM biography for a knowledge entity",
    description=(
        "Runs an LLM over the entity's SVO claims and writes the resulting "
        "prose back as entity.description. Re-generation is always allowed."
    ),
)
async def generate_entity_bio(
    entity_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> EntityBioResponse:
    """Generate a prose biography from SVO claims and persist as entity.description."""
    entity = db.get(KnowledgeEntity, entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail=f"Entity not found: {entity_id}")

    from fichero_server.api.routes.entity.entities import _claims_referencing_entity_ids

    entity_claims = _claims_referencing_entity_ids(db, [entity_id])
    entity_claims.sort(key=lambda c: c.created_at)

    prompt = _build_bio_prompt(entity, entity_claims)

    from fichero_server.db.app import get_app_db  # noqa: PLC0415

    defaults = get_app_db().get_ai_defaults()
    # LLMConfig only — `chat` resolves to the module-level passthrough above,
    # which tests patch. A local import of it here would shadow that patch.
    from fichero_server.llm import LLMConfig, LocalModelUnavailableError  # noqa: PLC0415

    llm_config = LLMConfig(
        provider=defaults.get("default_text_provider") or "apple",
        model=defaults.get("default_text_model") or "apple-intelligence",
    )

    try:
        biography = await chat(prompt, llm_config, permissive_guardrails=True)
    except LocalModelUnavailableError as exc:
        # A model this Mac cannot serve is a refusal with its fix, not a server error (#8375).
        logger.info("Biography refused for entity %s: %s", entity_id, exc)
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("Biography LLM call failed for entity %s: %s", entity_id, exc)
        raise HTTPException(status_code=500, detail=f"LLM generation failed: {exc}") from exc

    if not isinstance(biography, str):
        biography = str(biography)

    metadata = dict(entity.metadata or {})
    ai_owned = bool(metadata.get("biography_provenance"))
    metadata["biography_provenance"] = {
        "provider": llm_config.provider,
        "model": llm_config.model,
        "generated_at": utc_now().isoformat(),
        "claim_ids": [claim.id for claim in entity_claims],
    }
    description = biography if entity.description is None or ai_owned else entity.description
    if description != biography:
        metadata["ai_biography"] = biography
    registry.invoke(
        db,
        "entity.update",
        {
            "entity_id": entity.id,
            "canonical_name": entity.canonical_name,
            "entity_type": entity.entity_type,
            "aliases": entity.aliases,
            "description": description,
            "language": entity.language,
            "metadata": metadata,
            "source_document_ids": entity.source_document_ids,
        },
        ctx,
    )

    return EntityBioResponse(entity_id=entity_id, biography=biography)
