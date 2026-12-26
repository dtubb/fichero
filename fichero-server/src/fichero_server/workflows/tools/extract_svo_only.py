"""Register step-3 SVO claim extraction for already-imported documents.

This workflow node mirrors the discrete step-1/step-2 stages:
select the already-imported page/file documents, recover the step-1
transcription artifacts plus the step-2 persisted entity rows, run only
the shared per-entity SVO claim extractor, and persist KnowledgeClaim
rows through the canonical KG write path.

It intentionally does NOT merge/deduplicate entities, create catalogue
artifacts, or run later KG graph stages. Those belong to follow-up
stages under #1757.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections import Counter, defaultdict
from typing import Any

from fichero_server.db import db_manager
from fichero_server.knowledge.date_context import year_in_dating_context, year_is_plausible
from fichero_server.knowledge.dedupe import normalize_name
from fichero_server.knowledge.spacy_svo import predicate_problem
from fichero_server.knowledge.svo_cleanup import (
    collapse_dated_claims,
    collapse_near_duplicate_claims,
)
from fichero_server.knowledge.svo_quality import (
    claim_rejection,
    fold,
    join_page,
    trim_predicate,
    ungrounded_span,
)
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity
from fichero_server.llm import (
    LLMConfig,
    ProviderQuotaError,
    chat_structured_with_fallback,
)
from fichero_server.llm.language_policy import (
    UNKNOWN,
    configured_policy,
    prompt_language,
    resolve_language,
    resolve_script,
)
from fichero_server.workflows.tools.statement_review import review_page, review_requested
from fichero_server.knowledge.relations import relation_of, relation_rejection, relation_vocabulary
from fichero_server.models import Document
from fichero_server.workflows.registry import register_tool
from fichero_server.workflows.tools.extract_all import (
    _EntityOnly,
    _annotate_pronoun_source,
    _build_entity_items_for_section,
    _build_page_claim_instructions,
    _date_is_on_the_page,
    _extract_page_claims,
)
from fichero_server.workflows.tools.extract_entities_only import (
    _ENTITY_TYPES,
    _ENTITY_TYPES_CONFIG,
    _records_for_documents,
    _requested_sections,
)
from fichero_server.workflows.tools.extractors import (
    _SECTION_SCHEMAS,
    _SECTIONS,
    _build_section_prompt,
    _write_kg_rows,
    page_date_note,
)
from fichero_server.workflows.tools.date_extract import volume_years_for
from fichero_server.workflows.tools.import_artifacts import _coerce_documents
from fichero_server.workflows.tools._together import ahead_of_run, extract_width
from fichero_server.workflows.tools.progress import emit_progress_event
from fichero_server.workflows.tools.sources import files_tool
from fichero_server.workflows.types import DataType, PortDef, State

logger = logging.getLogger(__name__)

_SECTION_BY_KEY = {
    section["schema_key"]: section
    for section in _SECTIONS
    # Entity-backed sections plus "dates": dates are claim-only
    # (entity_type None) and are extracted by the direct dates pass below,
    # not the per-entity loop.
    if section.get("schema_key") in _ENTITY_TYPES
    or section.get("schema_key") == "dates"
}
_SECTION_KEY_BY_ENTITY_TYPE = {
    entity_type: section_key for section_key, entity_type in _ENTITY_TYPES.items()
}


def _page_label(document: Document) -> str | None:
    metadata = dict(document.metadata or {})
    page_label = metadata.get("page_label")
    if page_label is None and metadata.get("page_number") is not None:
        page_label = str(metadata["page_number"])
    if page_label is None and document.sequence is not None:
        page_label = str(document.sequence)
    return str(page_label) if page_label not in (None, "") else None


def _entities_for_records(records: list[dict[str, Any]], db) -> dict[str, dict[str, list[_EntityOnly]]]:
    record_doc_ids = {str(record["doc_id"]) for record in records if record.get("doc_id")}
    entities_by_doc: dict[str, dict[str, list[_EntityOnly]]] = {
        doc_id: defaultdict(list) for doc_id in record_doc_ids
    }

    for entity in db.query(KnowledgeEntity):
        section_key = _SECTION_KEY_BY_ENTITY_TYPE.get(entity.entity_type)
        if section_key is None:
            continue
        for doc_id in set(entity.source_document_ids or []):
            if doc_id not in entities_by_doc:
                continue
            entities_by_doc[doc_id][section_key].append(
                _EntityOnly(
                    name=entity.canonical_name,
                    aliases=list(entity.aliases or []),
                    entity_type=section_key.rstrip("s"),
                )
            )

    for per_doc in entities_by_doc.values():
        for entities in per_doc.values():
            entities.sort(key=lambda entity: entity.name.casefold())

    return entities_by_doc


#: The provider a recipe's Find statements step runs as when its card is a spaCy pipeline (#5637): the parser's
#: triples, on this Mac and free, instead of a language model's answer.
SPACY_PROVIDER = "spacy"


def _spacy_page_claims(text: str, model: str) -> list[dict[str, Any]]:
    """The dependency parse's subject-verb-object triples on the page (#5637, `kg.statements.parser-tier`), in the
    shape a model's page claims take, each with its sentence as its words on the page. Proposals, never facts: they
    pass the same gates a model's do below and land unreviewed, for a person to accept or reject."""
    from fichero_server.knowledge.spacy_svo import filter_proposals, propose_triples

    language = (model or "es").split("_", 1)[0] or "es"
    kept, _rejected = filter_proposals(propose_triples(text, language=language), text)
    return [{"subject": t.subject, "verb": t.verb, "object": t.object, "source_text": t.sentence,
             "epistemic_status": "", "claim_type": "", "date": "", "place": ""} for t in kept]


def _relation_note() -> str:
    """The closed relation vocabulary for the claims prompt: `relation` is one label from it; `verb` stays the page's words."""
    return ("For each claim set `relation` to exactly one of these labels: " + ", ".join(relation_vocabulary())
            + ". Keep `verb` as the page's own words, and never repeat the verb in `object`.")


def _source_language_note(language: str | None, script: str | None) -> str:
    """What the source model says the page is written in, for the claims prompt: the verbatim spans stay in it
    (`kg.statement.source-language`)."""
    if not language:
        return ""
    return (f"The page is written in {language}" + (f" (script: {script})" if script else "")
            + ". Write the verb and the object in that language and script, as the page has them; never in another language.")


def ground_date_items(date_items: list[dict], page_text: str | None, volume_years: list[int] | None = None) -> list[dict]:
    """The dates-pass rows whose date is WRITTEN on the page (#8456, `kg.dates.date-rows-grounded`): its year is among
    the page's four-digit numbers, or its words as written are on the page (a yearless heading whose year the volume
    note placed). A date only the prompt's note held is never kept. A year counts only in a dating context and within
    the volume's period: a folio or page number at the page's edge is no date (`kg.dates.page-numbers-are-not-dates`)."""
    if not (page_text or "").strip():
        return list(date_items)
    page = fold(page_text)
    kept = []
    for item in date_items:
        if not isinstance(item, dict):
            kept.append(item)
            continue
        written = fold(item.get("date") or "").strip()
        on_page = _date_is_on_the_page(item.get("date_normalized") or item.get("date") or "", page_text)
        years = re.findall(r"\d{4}", item.get("date_normalized") or "")
        if on_page and years:
            if any(year_in_dating_context(y, page_text) and year_is_plausible(int(y), volume_years or []) for y in years):
                kept.append(item)
        elif written and written in page:
            kept.append(item)
    return kept


def _attach_date_subjects(
    date_items: list[dict], entity_by_norm: dict[str, tuple[str, _EntityOnly]],
) -> tuple[list[dict], list[dict]]:
    """A date row that states something (a verb or object) has no subject: a date is when, not who. Its statement
    goes to the one person or organisation named in its words, as a page claim carrying the date; with none, or
    more than one, it stays a dated row for the timeline, never guessed onto someone. -> (rows kept, claims)"""
    kept: list[dict] = []
    claims: list[dict] = []
    for item in date_items:
        if not (item.get("verb") or item.get("object")):
            kept.append(item)
            continue
        said = fold(item.get("source_text") or "")
        names = {e.name for sec, e in entity_by_norm.values()
                 if sec in ("people", "organizations") and re.search(rf"(?<!\w){re.escape(fold(e.name))}(?!\w)", said)}
        if len(names) == 1:
            claims.append({**{k: item.get(k, "") for k in ("verb", "object", "source_text", "epistemic_status", "claim_type")},
                           "subject": names.pop(), "date": item.get("date_normalized") or "", "place": ""})
        else:
            kept.append(item)  # no one actor to give it to: it stays a dated row, the timeline's (#1470)
    return kept, claims


@register_tool(
    name="extract_svo_only",
    display_name="Extract SVO Claims",
    description="Extract and persist SVO KnowledgeClaim rows only from existing entities and transcription artifacts",
    category="llm",
    icon="arrow.triangle.branch",
    color="orange",
    uses_llm=True,
    supports_batch=False,
    input_ports=[
        PortDef(
            id="documents",
            name="Documents",
            port_type="input",
            data_type=DataType.JSON,
            required=False,
            description="Selected document metadata, typically from Files.documents",
        ),
        PortDef(
            id="barrier",
            name="Barrier (sync)",
            port_type="input",
            data_type=DataType.ANY,
            required=False,
            description="Optional dependency-only input used by chained presets.",
        ),
    ],
    output_ports=[
        PortDef(
            id="summary",
            name="Summary",
            port_type="output",
            data_type=DataType.JSON,
            description="Created/reused claim counts",
        ),
        PortDef(
            id="count",
            name="Count",
            port_type="output",
            data_type=DataType.NUMBER,
            description="Number of selected atomic documents processed",
        ),
    ],
    sort_order=37,
    config_schema={
        **_ENTITY_TYPES_CONFIG,
        "document_context": {
            "type": "string",
            "title": "Document Context",
            "description": (
                "Corpus framing the text cannot supply, e.g. 'The personal "
                "diary of an American engineer abroad.' "
                "First-person statements are attributed to the author named "
                "here. Blank = derived from each document's author metadata "
                "when present."
            ),
            "default": "",
        }
    },
)
async def extract_svo_only(
    inputs: dict[str, Any],
    state: State,
    llm_config: LLMConfig,
) -> dict[str, Any]:
    """Run the shared Stage-2 SVO extractor and persist claim rows only."""
    library_path = state.get("library_path", "")
    if not library_path:
        return {
            "summary": {
                "documents_processed": 0,
                "entities_processed": 0,
                "claims_extracted": 0,
                "claims_created": 0,
                "claims_reused": 0,
            },
            "count": 0,
        }

    db = db_manager.get_database(library_path)
    raw_documents = list(inputs.get("documents") or [])
    if not raw_documents:
        fallback = await files_tool(
            inputs={},
            state=state,
            llm_config=LLMConfig(provider="", model=""),
        )
        raw_documents = list(fallback.get("documents") or [])

    documents = _coerce_documents(raw_documents, db, library_path)
    records = _records_for_documents(documents, db)
    for record in records:  # statements are read across line breaks, a hyphenated break rejoined
        record["joined"] = join_page(record["text"])
        record["text"] = record["joined"].text
    if not records:
        return {
            "summary": {
                "documents_processed": 0,
                "entities_processed": 0,
                "claims_extracted": 0,
                "claims_created": 0,
                "claims_reused": 0,
            },
            "count": 0,
        }

    entities_by_doc = _entities_for_records(records, db)
    selected_doc_ids = {record["doc_id"] for record in records}
    claims_before = sum(
        1
        for claim in db.query(KnowledgeClaim)
        if claim.source_document_id in selected_doc_ids
    )

    # #2092. This used to be `_build_per_entity_claim_instructions(
    # inputs.get("output_language", "auto"))` — the raw config value, never
    # resolved, so the default put the literal word "auto" into the prompt
    # ("Write in auto.") and the library's language policy had no effect on SVO
    # extraction at all. Resolved PER DOCUMENT now, which is what makes
    # "language of the document" mean something on a mixed corpus.
    requested_sections = _requested_sections(inputs.get("entity_types"))
    policy = configured_policy()
    # Overrides the main per-entity claim instruction only (same
    # override-or-default contract as the sibling extraction tools); the
    # separate dates-only pass below keeps its own section template — a free
    # prompt there would have to also honor the structured DiaryEntry-style
    # schema and the deterministic date-parsing this tool does downstream,
    # which is not the "one instruction" this override is for.
    prompt_override = str(inputs.get("prompt") or "").strip() or None
    languages_used: dict[str, int] = defaultdict(int)
    from fichero_server.models.source_declarations import project_facts

    project_language = project_facts(db).language

    progress_callback = inputs.get("__progress_callback")
    max_in_flight = extract_width(llm_config)  # the step's cloud width for a hosted model, 3 for one served here
    extraction_sem = asyncio.Semaphore(max_in_flight)

    entities_processed = 0
    claims_extracted = 0
    parser = (getattr(llm_config, "provider", "") or "").lower() == SPACY_PROVIDER
    left_out: list[dict[str, str]] = []
    dropped_subjects: list[dict[str, str]] = []  # a statement whose subject is not a page entity: said, never silent

    async def start(item: tuple[int, dict[str, Any]]) -> dict[str, Any]:
        """Everything this page asks a model, started together and awaited together: its dates and its claims
        (`runtime.cloud-extractors.pages-together`, #5955). The loop below writes what comes back, in page order."""
        index, record = item
        doc_id = record["doc_id"]
        doc_name = record.get("doc_name") or doc_id or f"document-{index + 1}"
        page_entities = entities_by_doc.get(doc_id) or {}
        if parser:
            # The parser's statements are read off the text: not off a reading too uncertain to read (#5694's bar).
            from fichero_server.recipes.runner import reading_too_uncertain

            if reading_too_uncertain(db, doc_id):
                return {"uncertain": True}

        resolution = resolve_language(
            requested=inputs.get("output_language"),
            document=documents[record["index"]],
            text=record["text"] or "",
            policy=policy,
            project_language=project_language,  # the project's, unless the page is clearly another (#5708)
        )
        languages_used[resolution.language or UNKNOWN] += 1
        instruction_key = prompt_language(resolution)
        # Corpus framing (user, 2026-08-20): the node's `document_context`
        # config, else the document's own author metadata — so a diary's "I"
        # resolves to its diarist instead of a nearby name.
        document = documents[record["index"]]
        doc_meta = dict(getattr(document, "metadata", None) or {})
        document_context = (
            str(inputs.get("document_context") or "").strip()
            or (f"Written by {doc_meta['author']}." if doc_meta.get("author") else "")
        )
        # WHO the page's first person is (#4671). A diary's "otorgamos"/"I"
        # legitimately belongs to its diarist, so the grammar check must not
        # reject a first-person verb when the subject IS that person — only
        # when a nearby name has been stamped onto someone else's "we".
        speaker = str(doc_meta.get("author") or "").strip()

        # Dates are claim-only (entity_type None — no canonical entity row),
        # so the per-entity loop below can never yield a date claim. Extract
        # them directly per record, the way extract_all's combined pass did,
        # so the timeline probe contract (#1470: time_start/time_end/
        # date_values on date claims) survives the Catalogue chain (2026-09-03).
        async def ask_dates() -> list[dict]:
            dates_section = _SECTION_BY_KEY["dates"]
            # The page's own date and its volume's years (#5514 K9): without
            # them a yearless heading left the model echoing "YYYY".
            volume_years = volume_years_for(db, document)
            date_note = page_date_note(document, volume_years)
            dates_system = _build_section_prompt(dates_section, instruction_key)
            if date_note:
                dates_system = f"{dates_system}\n\n{date_note}"
            try:
                async with extraction_sem:
                    dates_result = await chat_structured_with_fallback(
                        prompt=record["text"],
                        schema=_SECTION_SCHEMAS["dates"],
                        config=llm_config,
                        system=dates_system,
                        include_schema_in_prompt=False,
                        permissive_guardrails=True,
                    )
                return ground_date_items(
                    [item.model_dump() for item in (getattr(dates_result, "items", None) or [])],
                    record["text"], volume_years,
                )
            except ProviderQuotaError:
                raise
            except Exception as exc:
                # Mirror the per-entity soft-fail semantics: one bad call
                # loses one record's dates, not the whole stage.
                logger.warning(
                    "extract_svo_only: date extraction failed for %s: %s",
                    doc_name,
                    exc,
                )
                return []

        async def nothing() -> None:
            return None

        async def resolved(value: Any) -> Any:
            return value

        asks_dates = (
            _SECTION_BY_KEY.get("dates") is not None
            and not parser  # the parser finds no dates of its own: a model's dates pass only
            and "dates" in requested_sections
            and (record["text"] or "").strip()
        )

        # Page-at-a-time SVO (was: one _extract_claims_for_entity call per
        # entity, which copied each sentence's predicate onto EVERY nearby entity
        # — a cross-product of duplicates with wrong subjects, e.g. a place or an
        # owner cast as the agent of a person's verb). One pass now; the model
        # picks the single correct AGENT for each fact, and we route it to that
        # entity. Distinct facts, one subject each → cross-product + dups gone at
        # the source.
        entity_by_norm: dict[str, tuple[str, _EntityOnly]] = {}
        for section_key, entities in page_entities.items():
            if section_key not in requested_sections or _SECTION_BY_KEY.get(section_key) is None:
                continue
            for entity in entities:
                entity_by_norm.setdefault(normalize_name(entity.name), (section_key, entity))

        claims_call = nothing()
        if entity_by_norm and (record["text"] or "").strip():
            page_instructions = prompt_override or _build_page_claim_instructions(
                instruction_key,
                {
                    section_key: entities
                    for section_key, entities in page_entities.items()
                    if section_key in requested_sections
                },
                " ".join(filter(None, [document_context, _relation_note(), _source_language_note(
                    resolution.language if resolution.is_known else None,
                    resolve_script(document=document, text=record["text"] or "").language)])) or None,
            )
            if parser:
                # On a worker thread: the parse waits for the spaCy turn (`runtime.spacy.never-blocks`).
                claims_call = resolved(await asyncio.to_thread(
                    _spacy_page_claims, record["text"], getattr(llm_config, "model", "") or ""))
            else:
                claims_call = _extract_page_claims(record["text"], llm_config, page_instructions, extraction_sem)
        date_items, page_claims = await asyncio.gather(ask_dates() if asks_dates else nothing(), claims_call)
        return {"speaker": speaker, "entity_by_norm": entity_by_norm, "date_items": date_items or [],
                "page_claims": page_claims}

    async for (index, record), pre in ahead_of_run(enumerate(records), start, max_in_flight):
        doc_id = record["doc_id"]
        doc_name = record.get("doc_name") or doc_id or f"document-{index + 1}"
        if pre.get("uncertain"):
            left_out.append({"page_id": doc_id, "page": doc_name,
                             "why": "its reading is too uncertain to find statements in"})
            continue
        speaker, entity_by_norm = pre["speaker"], pre["entity_by_norm"]

        await emit_progress_event(
            progress_callback,
            "file_start",
            "",
            f"Extract SVO {doc_name}",
            index + 1,
            len(records),
            message=f"Extracting step-3 SVO claims for {doc_name}",
        )

        date_items, date_claims = _attach_date_subjects(pre["date_items"], entity_by_norm)
        if date_claims:
            pre["page_claims"] = [*(pre["page_claims"] or []), *date_claims]
        dates_section = _SECTION_BY_KEY.get("dates")
        if date_items:
            # Date claims skip the per-entity loop (entity_type None), so
            # they never met the near-dup collapse the entity path runs. A
            # model repeating "1830 | firmó la escritura" left both rows.
            # Collapse within each date so a repeat of one date's statement
            # folds while two different dates stay distinct.
            date_before = len(date_items)
            date_items = collapse_dated_claims(date_items)
            if len(date_items) != date_before:
                logger.info(
                    "SVO date cleanup for %s: %d in → %d kept "
                    "(%d near-dup collapsed)",
                    doc_name,
                    date_before,
                    len(date_items),
                    date_before - len(date_items),
                )
            claims_extracted += len(date_items)
            _write_kg_rows(
                db,
                dates_section,
                date_items,
                doc_id,
                page_label=_page_label(documents[record["index"]]),
                source_excerpt=record["text"][:500] if record["text"] else None,
                provider=getattr(llm_config, "provider", None),
                model=getattr(llm_config, "model", None),
                grounding_text=record["text"],
                joined=record["joined"],
                run_id=state.get("task_id"), recipe_id=state.get("workflow_id"),
            )


        if pre["page_claims"] is not None:
            page_claims = pre["page_claims"]
            claims_by_entity: dict[str, list[dict]] = defaultdict(list)
            for page_claim in page_claims:
                hit = entity_by_norm.get(normalize_name(page_claim.get("subject", "")))
                if hit is None:
                    # Subject is not one of the page's entities: a hallucinated or cross-product subject. The row
                    # is not written, and the drop is recorded with its reason and counted per page.
                    dropped_subjects.append({"document_id": doc_id, "page": _page_label(documents[record["index"]]) or "",
                                             "subject": str(page_claim.get("subject", "")),
                                             "reason": "subject is not one of the page's entities"})
                    continue
                _section_key, entity = hit
                # A verb that is a copied span, an object that repeats it, or a relation outside the vocabulary is
                # not a statement (`kg.statement.relation-and-object-are-not-span-fragments`): recorded, never welded
                # into the object.
                relation = relation_of(page_claim.get("verb", ""), page_claim.get("relation"))
                if parser:
                    why = None
                else:
                    why = relation_rejection(page_claim.get("verb", ""), page_claim.get("object", "")) or (
                        None if relation else "relation is not in the vocabulary — a text fragment, not a relation")
                if why:
                    dropped_subjects.append({"document_id": doc_id, "page": _page_label(documents[record["index"]]) or "",
                                             "subject": entity.name, "reason": why})
                    continue
                verb, obj = trim_predicate(
                    page_claim.get("verb", ""), page_claim.get("object", "")
                )
                # Same per-claim gate the per-entity path used: grounded against
                # the page text, then the deterministic grammar gate.
                if (why := claim_rejection(entity.name, verb, obj, record["text"])) is not None:
                    # A verb or object not on the page (a translation into another language, above all) is not
                    # stored as the statement; it is recorded with the reason, per page.
                    dropped_subjects.append({"document_id": doc_id, "page": _page_label(documents[record["index"]]) or "",
                                             "subject": entity.name, "reason": str(why)})
                    continue
                if await asyncio.to_thread(predicate_problem, entity.name, verb, record["text"], speaker=speaker):
                    continue
                # Scope is claim-only and MUST be grounded: an inferred date or
                # place is a guess wearing a fact's clothes (the timeline plots
                # it, the map pins it). Keep the claim, drop an ungrounded scope.
                # date_normalized is what makes an event a timeline row (#4667).
                place = (page_claim.get("place") or "").strip()
                if place and ungrounded_span(place, record["text"]):
                    place = ""
                date = (page_claim.get("date") or "").strip()
                if date and not (_date_is_on_the_page(date, record["text"]) and all(
                        year_in_dating_context(y, record["text"]) for y in re.findall(r"\d{4}", date))):
                    date = ""
                claims_by_entity[entity.name].append(
                    {
                        "name": entity.name,
                        "verb": verb,
                        "object": obj,
                        "relation": relation or "",
                        "verb_en": (page_claim.get("verb_en") or "").strip(),
                        "object_en": (page_claim.get("object_en") or "").strip(),
                        "source_text": _annotate_pronoun_source(
                            page_claim.get("source_text", ""), entity.name
                        ),
                        "epistemic_status": page_claim.get("epistemic_status", ""),
                        "claim_type": page_claim.get("claim_type", ""),
                        "date_normalized": date,
                        "claim_location": place,
                    }
                )

            if review_requested(inputs) and claims_by_entity:
                # A second model judges the page's statements in one call; a rejection is recorded, never silent.
                claims_by_entity, rejected = await review_page(
                    db, doc_id, record["text"], claims_by_entity, llm_config, extraction_sem)
                dropped_subjects.extend({"document_id": doc_id, "page": _page_label(documents[record["index"]]) or "", **r}
                                        for r in rejected)

            for _norm_key, (section_key, entity) in entity_by_norm.items():
                claim_list = claims_by_entity.get(entity.name)
                if not claim_list:
                    continue
                entities_processed += 1
                # Belt-and-suspenders near-dup collapse per subject (the page
                # pass shouldn't repeat, but a model still can).
                claim_list = collapse_near_duplicate_claims(entity.name, claim_list)
                claims_extracted += len(claim_list)
                items = _build_entity_items_for_section(entity, section_key, claim_list)
                if not items:
                    continue
                _write_kg_rows(
                    db,
                    _SECTION_BY_KEY[section_key],
                    items,
                    doc_id,
                    page_label=_page_label(documents[record["index"]]),
                    source_excerpt=record["text"][:500] if record["text"] else None,
                    provider=getattr(llm_config, "provider", None),
                    model=getattr(llm_config, "model", None),
                    grounding_text=record["text"],
                    joined=record["joined"],
                    run_id=state.get("task_id"), recipe_id=state.get("workflow_id"),
                )

        await emit_progress_event(
            progress_callback,
            "file_complete",
            "",
            f"Extract SVO {doc_name}",
            index + 1,
            len(records),
            message=f"Extracted step-3 SVO claims for {doc_name}",
        )

    claims_after = sum(
        1
        for claim in db.query(KnowledgeClaim)
        if claim.source_document_id in selected_doc_ids
    )
    claims_created = max(0, claims_after - claims_before)
    summary = {
        "documents_processed": len(records),
        "entities_processed": entities_processed,
        "claims_extracted": claims_extracted,
        "claims_created": claims_created,
        "claims_reused": max(0, claims_extracted - claims_created),
        # Which language each document was actually extracted in, including how
        # many resolved to `unknown`. Reported rather than swallowed: a run that
        # silently processed 40 Spanish pages as English is indistinguishable
        # from a good run unless the run says what it did (#2092).
        "languages_used": dict(languages_used),
    }
    if left_out:
        summary["left_out"] = left_out
    if dropped_subjects:
        summary["dropped_subjects"] = dropped_subjects
        summary["dropped_subjects_per_page"] = dict(Counter(f"{d['document_id']}:{d['page']}" for d in dropped_subjects))
        logger.warning("extract_svo_only: dropped %d statement(s) whose subject is not a page entity", len(dropped_subjects))
    return {"summary": summary, "count": len(records)}
