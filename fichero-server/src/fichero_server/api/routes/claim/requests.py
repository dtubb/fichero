"""The request bodies of the claim create and patch routes (`claims.py`)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.knowledge import (
    ClaimCurationState,
    ConfidenceSource,
    ClaimType,
    EpistemicStatus,
    GeoPoint,
    PredictionMetadata,
    ProvenanceKind,
    ProvenanceLayer,
    QuotationKind,
    SourceGenre,
    SourceType,
)
from fichero_server.models.statement_translation import StatementTranslations


def _figure_and_source_together(confidence: float | None, source: ConfidenceSource | None) -> None:
    if confidence is not None and source is None:
        raise ValueError("confidence needs a confidence_source (measured, rule or prior)")
    if confidence is None and source is not None:
        raise ValueError("a confidence_source without a confidence is refused")


class ClaimCreateRequest(BaseModel):
    """Request to create a knowledge claim."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    source_document_id: str | None = None  # None for manually-asserted claims
    source_segment_id: str | None = Field(default=None, description=(
        "A client-supplied reference to an entry in a segmentation artifact's `data['segments']` list. NOT a `Segment` record id: this field predates the source model, has no engine producer, and conversion never writes to it (#4932). To point a claim at a segment, use the anchor's lasting segment id."
    ))
    source_page_label: str | None = None
    source_excerpt: str | None = None
    source_ref: str | None = None
    entity_ids: list[str] = Field(default_factory=list)
    curation_state: ClaimCurationState = ClaimCurationState.unreviewed
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    predicted_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    predicted_by: list[str] = Field(default_factory=list)
    prediction: PredictionMetadata | None = None
    language: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_by: str = "human"
    # Multi-source support
    source_type: SourceType = SourceType.document
    source_ids: list[str] = Field(default_factory=list)
    source_page_labels: list[str] = Field(default_factory=list)
    source_languages: list[str] = Field(default_factory=list)
    # Claim classification
    claim_type: ClaimType | None = None
    epistemic_status: EpistemicStatus | None = None
    # SVO triple (#984) — request-side optional; auto-canonicalised below
    subject_canonical: str | None = None
    subject_entity_id: str | None = None
    predicate_verb: str | None = None
    object_phrase: str | None = None
    # Attribution taxonomy (#1123) — request-side optional. If the
    # caller doesn't pass these, the create route's heuristic detection
    # mirrors `_entity_writer.save_claim` so manually-created and
    # extractor-created claims have the same attribution shape.
    speaker_name: str | None = None
    speaker_entity_id: str | None = None
    subject_of_inquiry_entity_id: str | None = None
    scribe_name: str | None = None
    scribe_entity_id: str | None = None
    editor_name: str | None = None
    editor_entity_id: str | None = None
    quotation_kind: QuotationKind | None = None
    provenance_layer: ProvenanceLayer = ProvenanceLayer.main_text
    source_language: str | None = None
    translation_chain: list[str] = Field(default_factory=list)
    translations: StatementTranslations = Field(default_factory=list)
    audience: str | None = None
    source_genre: SourceGenre | None = None
    claim_recorded_at: str | None = None
    claim_geo: GeoPoint | None = None
    confidence_source: ConfidenceSource | None = None
    provenance_kind: ProvenanceKind | None = Field(
        default=None,
        description=(
            "IGNORED (#4869). Who/what wrote this claim is a server-decided "
            "fact, never a client-supplied one -- kept on the wire only for "
            "compatibility; `create_claim_impl`'s real callers "
            "(`claim.create`, `enrich_import`) always set the effective "
            "value themselves before this model is used."
        ),
    )

    @model_validator(mode="after")
    def _a_figure_names_its_source(self):
        """A figure and its source are set together, on create and on patch (#6761)."""
        _figure_and_source_together(self.confidence, self.confidence_source)
        return self



class ClaimPatchRequest(BaseModel):
    """Request to patch/update a knowledge claim."""

    model_config = ConfigDict(extra="forbid")

    text: str | None = None
    source_document_id: str | None = None
    source_segment_id: str | None = Field(default=None, description=(
        "A client-supplied reference to an entry in a segmentation artifact's `data['segments']` list. NOT a `Segment` record id: this field predates the source model, has no engine producer, and conversion never writes to it (#4932). To point a claim at a segment, use the anchor's lasting segment id."
    ))
    source_page_label: str | None = None
    source_excerpt: str | None = None
    source_ref: str | None = None
    source_char_start: int | None = None
    source_char_end: int | None = None
    source_anchor: SourceAnchor | None = None
    entity_ids: list[str] | None = None
    curation_state: ClaimCurationState | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    predicted_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    predicted_by: list[str] | None = None
    prediction: PredictionMetadata | None = None
    language: str | None = None
    metadata: dict[str, Any] | None = None
    source_type: SourceType | None = None
    source_ids: list[str] | None = None
    source_page_labels: list[str] | None = None
    source_languages: list[str] | None = None
    claim_type: ClaimType | None = None
    epistemic_status: EpistemicStatus | None = None
    subject_canonical: str | None = None
    subject_entity_id: str | None = None
    predicate_verb: str | None = None
    predicate_canonical: str | None = None
    object_phrase: str | None = None
    svo_subject: str | None = None
    svo_verb: str | None = None
    svo_object: str | None = None
    time_start: str | None = None
    time_end: str | None = None
    time_precision: str | None = None
    speaker_name: str | None = None
    speaker_entity_id: str | None = None
    subject_of_inquiry_entity_id: str | None = None
    scribe_name: str | None = None
    scribe_entity_id: str | None = None
    editor_name: str | None = None
    editor_entity_id: str | None = None
    quotation_kind: QuotationKind | None = None
    provenance_layer: ProvenanceLayer | None = None
    source_language: str | None = None
    translation_chain: list[str] | None = None
    #: Each entry replaces the claim's entry for its target; other targets are kept.
    translations: StatementTranslations = None  # not nullable: an explicit null is a 422
    audience: str | None = None
    source_genre: SourceGenre | None = None
    claim_recorded_at: str | None = None
    claim_geo: GeoPoint | None = None
    confidence_source: ConfidenceSource | None = None

    @model_validator(mode="after")
    def _a_figure_names_its_source(self):
        """A figure and its source are set together, on create and on patch (#6761)."""
        _figure_and_source_together(self.confidence, self.confidence_source)
        return self
