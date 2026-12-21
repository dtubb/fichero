"""
Analyze Tool (Custom Vision)

Generic vision tool with user-defined prompt.
Inherits from vision_base.py - the flexible catch-all for any vision task.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import Any

from fichero_server.models.readings import canonical_reading_kind_and_level, canonical_reading_level
from fichero_server.workflows.types import State
from fichero_server.workflows.registry import register_tool
from fichero_server.workflows.tools.llm_base import BASE_OUTPUT_PORTS, merge_config_schema
from fichero_server.workflows.tools.vision_base import (
    VISION_INPUT_PORTS,
    VISION_CONFIG_SCHEMA,
    VisionToolConfig,
    process_vision,
)
from fichero_server.llm import LLMConfig

logger = logging.getLogger(__name__)


# =============================================================================
# Tool-Specific Configuration
# =============================================================================

TOOL_CONFIG = VisionToolConfig(
    artifact_type="analysis",
    update_page_content=False,
    trigger_embedding=False,
    supports_apple_vision=False,
    metadata_field="analysis",
    # NEVER skip-if-done for analyze: its output is defined by the PROMPT,
    # but the skip-if-done seam matches on (document, artifact_type,
    # provider, model) only. With it on, any prior 'analysis' artifact
    # satisfied every other analyze preset on the same page — live on
    # 2026-09-03, Modernización and Translate to English (Historical)
    # "completed" in ~70ms returning the Regesto output verbatim, saving
    # nothing. The node cache still dedupes true re-runs (its key includes
    # the node config, prompt included).
    skip_if_artifact_exists=False,
)

# Analyze uses all BASE + VISION config (the prompt is required), plus the kind of reading a
# preset's answer IS (#5599): the historical presets translate, modernise and summarise, and an
# answer that is a translation is saved as one, not as an "analysis".
ANALYZE_CONFIG = {
    "reading_kind": {
        "type": "string",
        "description": (
            "The kind of reading the answer is (translation, regest, transcription...). Set, "
            "the answer is a reading of that kind on the page and its artifact carries that "
            "type; unset, it is an 'analysis' artifact."
        ),
        "x-hidden": True,
    },
    "reading_level": {
        "type": "string",
        "description": (
            "The level of a transcription the answer is (regularised, modernised...): a modernised "
            "text is a transcription at level modernised, beside the one as written."
        ),
        "x-hidden": True,
    },
    "target_language": {
        "type": "string",
        "description": "The language tag a translation is into; the artifact records it, so a translation into one language is never done for another.",
        "x-hidden": True,
    },
    "together": {
        "type": "array",
        "description": (
            "Every reading of one step as {key, prompt}: on a cloud model the page is read once and answers them all, "
            "and each run takes its own."
        ),
        "x-hidden": True,
    },
}


def tool_config_for(reading_kind: str | None, reading_level: str | None = None, target_language: str | None = None) -> VisionToolConfig:
    """The save config for one run: an answer that is a reading is filed as that reading's kind
    (artifact and reading), and no longer copied into `metadata["analysis"]`.

    A transcription at a level (`source.reading.normalized-text-is-a-level`) -- a modernised text, or a
    preset saved before 2026-10-10 that still names ``normalized_text`` -- is a reading of kind
    transcription at that level, and its artifact is typed by the LEVEL: never ``transcription``, which
    is the page reader's own output (the page's text, a pass), and this is not a reading of the page."""
    if not reading_kind:
        return TOOL_CONFIG
    kind, level = canonical_reading_kind_and_level(reading_kind, canonical_reading_level(reading_level))
    artifact_type = level if kind == "transcription" and level else reading_kind
    return replace(TOOL_CONFIG, artifact_type=artifact_type, reading_kind=kind, reading_level=level,
                   metadata_field=None, target_language=target_language)


# =============================================================================
# Tool Registration
# =============================================================================


@register_tool(
    name="analyze",
    display_name="Analyze",
    description="Custom vision analysis",
    category="vision",
    icon="sparkle.magnifyingglass",
    color="purple",
    uses_llm=True,
    supports_batch=True,
    supports_structured_output=True,
    # analyze answers a custom PROMPT, which recognition-only Apple Vision
    # ignores — without this flag the paleography presets (Regesto,
    # Modernización, Translate to English (Historical)) passed preflight on
    # factory defaults and failed mid-run instead (live, 2026-09-03).
    requires_generative_model=True,
    input_ports=VISION_INPUT_PORTS,
    output_ports=BASE_OUTPUT_PORTS,
    config_schema=merge_config_schema(VISION_CONFIG_SCHEMA, ANALYZE_CONFIG),
    default_prompt="Analyze this image and describe what you see.",
    sort_order=15,
)
async def analyze(
    inputs: dict[str, Any],
    state: State,
    llm_config: LLMConfig,
) -> dict[str, Any]:
    """Custom vision analysis with user-defined prompt."""

    # Get inputs
    files = inputs.get("files") or state.get("input_files", [])
    documents = inputs.get("documents", [])
    context = inputs.get("context")
    if not context and documents:
        # Same standalone seam as transcribe_review (2026-08-26): an analysis
        # preset run directly on a document (Regesto, Modernización,
        # Translate) reads the document's EXISTING reading as context (the one page-context builder, #5026)
        # instead of working from the image alone.
        from fichero_server.tool_context import with_page_context

        context = with_page_context(None, documents, files, state.get("library_path", ""))
    after = inputs.get("after")
    sources: dict[str, Any] = {}
    if after:
        # A hop of a chain reads the hop before it as it stands now, corrections included, and fails the page when there
        # is none (`processing.chain.a-hop-reads-the-hop-before`): never the page's own text in its place.
        context, sources = _predecessor_context(state.get("library_path", ""), documents, after)
    input_metadata = inputs.get("metadata")

    # Get prompt - required for analyze
    prompt = inputs.get("prompt", "Analyze this image and describe what you see.")

    if not prompt:
        return {
            "text": "",
            "value": None,
            "texts": [],
            "values": [],
            "results": [],
            "artifacts": [],
            "error": "No prompt provided",
        }

    # Process with shared logic - analyze uses all inherited config
    from fichero_server.llm import cloud_pages

    with cloud_pages.reading_together(inputs.get("together")):
        result = await process_vision(
            files=files,
            documents=documents,
            prompt=prompt,
            llm_config=llm_config,
            library_path=state.get("library_path", ""),
            task_id=state.get("task_id"),
            tool_config=tool_config_for(inputs.get("reading_kind"), inputs.get("reading_level"), inputs.get("target_language")),
            # Vision-specific
            vision_mode="llm",  # Analyze always uses LLM
            max_image_dimension=inputs.get("max_image_dimension", 2048),
            # All inherited from BASE_CONFIG
            temperature=inputs.get("temperature"),
            max_tokens=inputs.get("max_tokens"),
            output_format=inputs.get("output_format", "text"),
            output_options={
                "choices": inputs.get("choices"),
                "max_words": inputs.get("max_words"),
                "max_items": inputs.get("max_items"),
            },
            reference_values=inputs.get("reference_values"),
            match_mode=inputs.get("match_mode", "prefer"),
            context=context,
            input_metadata=input_metadata,
            save_to_db=inputs.get("save_to_db", True),
            save_to_file_flag=inputs.get("save_to_file", False),
            metadata_field=inputs.get("metadata_field"),
        )
    if sources or inputs.get("target_language"):
        _record_sources(state.get("library_path", ""), result.get("artifacts") or [], sources, inputs.get("target_language"))
    return result


def _predecessor_context(library_path: str, documents: list, kind: str) -> tuple[list[str], dict[str, Any]]:
    """(each page's context: the current reading of `kind`, {page: that reading's artifact}); a page without one fails the step."""
    from fichero_server.db import db_manager
    from fichero_server.recipes import chain

    db = db_manager.get_database(library_path)
    context: list[str] = []
    sources: dict[str, Any] = {}
    for doc in documents:
        doc_id = str(doc.get("id") if isinstance(doc, dict) else getattr(doc, "id", ""))
        found = chain.predecessor(db, doc_id, kind)
        if found is None:
            raise ValueError(f"page {doc_id} has no current {kind} reading to work from, so this step did not run on it")
        context.append(found.content)
        sources[doc_id] = found
    return context, sources


def _record_sources(library_path: str, artifact_ids: list[str], sources: dict[str, Any], language: str | None = None) -> None:
    from fichero_server.db import db_manager
    from fichero_server.models import Artifact
    from fichero_server.recipes import chain

    db = db_manager.get_database(library_path)
    for artifact_id in artifact_ids:
        made = db.get(Artifact, artifact_id)
        if made is not None and made.document_id in sources:
            chain.record_source(db, artifact_id, sources[made.document_id])
        if made is not None and language:
            chain.record_language(db, artifact_id, language)
