"""Knowledge graph models for 0.0.2 Search + Semantic backend slices."""

from datetime import datetime
from fichero_server.core.timeutil import utc_now
# anchors.py imports nothing from the project, so this cannot cycle.
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.category_membership import CategoryMembership
from enum import Enum
from uuid import uuid4

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import Any, Literal


def _new_id() -> str:
    return uuid4().hex


# =============================================================================
# Source Reference Metadata
# =============================================================================


class ProvenanceInfo(BaseModel):
    """Tracks how source metadata was obtained."""

    source: str = Field(
        description="How this metadata was obtained: 'imported', 'manual', 'agent'"
    )
    agent_id: str | None = Field(default=None, description="Agent ID if source='agent'")
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    notes: str | None = None


class SourceMetadataProvenance(BaseModel):
    """Per-field provenance tracking for source metadata."""

    imported: ProvenanceInfo | None = None
    manual: ProvenanceInfo | None = None
    agent: ProvenanceInfo | None = None


DOI_PATTERN = re.compile(r"^10\.\d{4,}/[^\s]+$")
ISBN_13_PATTERN = re.compile(r"^\d{13}$")
ISBN_10_PATTERN = re.compile(r"^\d{9}[\dXx]$")
ISSN_PATTERN = re.compile(r"^\d{4}-\d{3}[\dXx]$")
HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")


def validate_annotation_bbox(value: list[float] | None) -> list[float] | None:
    if value is None:
        return value
    if len(value) != 4:
        raise ValueError(
            f"bbox must have exactly 4 elements [x, y, width, height], got {len(value)}"
        )
    for index, component in enumerate(value):
        if component != component or component in (float("inf"), float("-inf")):
            raise ValueError(f"bbox[{index}] must be finite, got {component}")
        if component < 0 or component > 1:
            raise ValueError(f"bbox[{index}] must be in [0, 1], got {component}")
    if value[2] <= 0:
        raise ValueError(f"bbox width must be > 0, got {value[2]}")
    if value[3] <= 0:
        raise ValueError(f"bbox height must be > 0, got {value[3]}")
    return value


def validate_annotation_color(value: str | None) -> str | None:
    if value is None:
        return value
    if not HEX_COLOR_PATTERN.match(value):
        raise ValueError(
            f"color must be a hex colour like #RRGGBB or #RRGGBBAA, got {value!r}"
        )
    return value


class SourceMetadata(BaseModel):
    """Structured citation and archival metadata for knowledge sources.

    Covers: documents, articles, books, web pages, datasets, archives.
    Supports DOI, ISBN, ISSN, arXiv, URL, and archive identifiers.
    """

    model_config = ConfigDict(extra="allow")

    # --- Core citation ---
    title: str | None = None
    authors: list[str] = Field(default_factory=list)
    bibtex: str | None = Field(
        default=None,
        description="Canonical BibTeX record string for this source",
    )
    date: str | None = Field(
        default=None,
        description="Publication date in any common format (ISO 8601 preferred)",
    )
    publisher: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None

    # --- Identifiers ---
    doi: str | None = Field(default=None, description="Digital Object Identifier")
    isbn_13: str | None = Field(default=None, description="ISBN-13")
    isbn_10: str | None = Field(default=None, description="ISBN-10")
    issn: str | None = Field(
        default=None, description="International Standard Serial Number"
    )
    arxiv_id: str | None = Field(default=None, description="arXiv identifier")
    url: str | None = None
    url_accessed: str | None = Field(
        default=None, description="Date URL was accessed/archived (ISO 8601)"
    )

    # --- Archive identifiers ---
    archive_name: str | None = Field(
        default=None,
        description="Archive that holds the source (e.g., 'Internet Archive')",
    )
    archive_identifier: str | None = Field(
        default=None, description="Identifier within the archive"
    )
    wwb_legacy_id: str | None = Field(
        default=None, description="Weber Wentzel Bize legacy archive ID"
    )

    # --- Rights & access ---
    rights: str | None = Field(
        default=None, description="License or copyright statement"
    )
    access_restrictions: str | None = Field(
        default=None,
        description="Access restrictions: 'public', 'restricted', 'closed'",
    )

    # --- IIIF ---
    iiif_manifest: str | None = Field(
        default=None, description="IIIF manifest URL for image collections"
    )

    # --- Language ---
    language: str | None = Field(
        default=None,
        description="Primary language code (ISO 639-1, e.g., 'en', 'fr')",
    )

    # --- Metadata provenance ---
    provenance: SourceMetadataProvenance = Field(
        default_factory=SourceMetadataProvenance,
        description="Tracks how metadata fields were obtained",
    )

    # =========================================================================
    # Validators
    # =========================================================================

    @field_validator("doi")
    @classmethod
    def validate_doi(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not DOI_PATTERN.match(v):
            raise ValueError(f"Invalid DOI format: {v!r}. Expected '10.XXXX/...'")
        return v

    @field_validator("isbn_13")
    @classmethod
    def validate_isbn13(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.replace("-", "").strip()
        if not ISBN_13_PATTERN.match(v):
            raise ValueError(f"Invalid ISBN-13: {v!r}. Expected 13 digits.")
        # Checksum
        digits = [int(c) for c in v]
        checksum = sum((i % 2 * 2 + 1) * d for i, d in enumerate(digits)) % 10
        if checksum != 0:
            raise ValueError(f"Invalid ISBN-13 checksum: {v!r}")
        return v

    @field_validator("isbn_10")
    @classmethod
    def validate_isbn10(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.replace("-", "").strip().upper()
        if not ISBN_10_PATTERN.match(v):
            raise ValueError(f"Invalid ISBN-10: {v!r}. Expected 10 digits or 9+X.")
        # Checksum
        digits = [int(c) if c.isdigit() else 10 for c in v[:-1]]
        checksum = sum((10 - i) * d for i, d in enumerate(digits))
        last = 10 if v[-1] == "X" else int(v[-1])
        checksum += last
        if checksum % 11 != 0:
            raise ValueError(f"Invalid ISBN-10 checksum: {v!r}")
        return v

    @field_validator("issn")
    @classmethod
    def validate_issn(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.replace("-", "").strip().upper()
        if not re.match(r"^\d{7}[\dXx]$", v):
            raise ValueError(
                f"Invalid ISSN: {v!r}. Expected 8 digits with optional trailing X."
            )
        # Checksum: mod 11
        digits = [int(c) for c in v[:7]]
        checksum = sum((8 - i) * d for i, d in enumerate(digits)) % 11
        check = (11 - checksum) % 11
        expected = str(check) if check < 10 else "X"
        if v[-1] != expected:
            raise ValueError(f"Invalid ISSN checksum: {v!r}. Expected '{expected}'.")
        return v

    @field_validator("arxiv_id")
    @classmethod
    def validate_arxiv(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        # arXiv IDs: nnnn.nxxxx or arXiv:nnnn.nxxxx
        if v.startswith("arXiv:"):
            v = v[6:]
        if not re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", v):
            raise ValueError(f"Invalid arXiv ID: {v!r}. Expected 'YYYY.XXXXX' format.")
        return v

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v.startswith(("http://", "https://")):
            raise ValueError(
                f"Invalid URL: {v!r}. Must start with http:// or https://."
            )
        return v

    @field_validator("authors")
    @classmethod
    def validate_authors(cls, v: list[str]) -> list[str]:
        return [a.strip() for a in v if a.strip()]

    @field_validator("access_restrictions")
    @classmethod
    def validate_access_restrictions(cls, v: str | None) -> str | None:
        if v is None:
            return None
        allowed = {"public", "restricted", "closed"}
        if v.lower() not in allowed:
            raise ValueError(
                f"Invalid access_restrictions: {v!r}. Expected one of: {allowed}"
            )
        return v.lower()

    def to_citation(self) -> str:
        """Render a plain-text citation from this metadata."""
        parts = []
        if self.authors:
            authors_str = "; ".join(self.authors[:3])
            if len(self.authors) > 3:
                authors_str += " et al."
            parts.append(authors_str)
        if self.date:
            parts.append(f"({self.date})")
        if self.title:
            parts.append(f'"{self.title}"')
        if self.journal:
            parts.append(f"*Journal of {self.journal}*")
        if self.publisher:
            parts.append(self.publisher)
        if self.doi:
            parts.append(f"https://doi.org/{self.doi}")
        return ". ".join(parts) if parts else ""


# =============================================================================
# Entity Type
# =============================================================================


class EntityType(str, Enum):
    person = "person"
    location = "location"
    organization = "organization"
    event = "event"
    concept = "concept"
    citation = "citation"
    other = "other"


class SourceType(str, Enum):
    document = "document"
    claim = "claim"
    multiple = "multiple"
    synthesis = "synthesis"


class ClaimType(str, Enum):
    fact = "fact"
    analysis = "analysis"
    interpretation = "interpretation"
    argument = "argument"
    historiography = "historiography"
    theory = "theory"


class EpistemicStatus(str, Enum):
    tentative = "tentative"
    confirmed = "confirmed"
    rejected = "rejected"


class ProvenanceKind(str, Enum):
    """Who or what wrote a claim (#4869) -- a closed vocabulary, set by the
    SERVER at the point of writing, never accepted from a client on any
    route or action. Deliberately does NOT split `workflow` by model
    (LLM vs spaCy): `provider`/`model` already say which, and a reader
    wanting that detail reads those, not this field.

    `agent` is NOT a first-class principal today (#4869 open question):
    it identifies the SURFACE an action came through (the MCP tool
    routes), not a verified property of the authenticated account. A real
    agent-principal type is the actual fix; this is the smallest honest
    signal available until that exists.
    """

    human = "human"
    agent = "agent"
    workflow = "workflow"
    external_import = "external_import"
    unknown = "unknown"


class ClaimCurationState(str, Enum):
    unreviewed = "unreviewed"
    shortlisted = "shortlisted"
    curated = "curated"
    rejected = "rejected"


class EntityCurationState(str, Enum):
    unreviewed = "unreviewed"
    verified = "verified"
    rejected = "rejected"
    merged = "merged"


class EntityResolutionRuleType(str, Enum):
    suppress = "suppress"
    merge_into = "merge_into"
    reclassify = "reclassify"
    alias = "alias"


class ClaimSuppressionRuleAction(str, Enum):
    disable = "disable"
    demote = "demote"
    prune = "prune"


class ClaimRelationType(str, Enum):
    """Typed relationship kinds for KnowledgeClaimLink (#1123 Phase B).

    Originally four kinds (supports / contradicts / refines / duplicate_of).
    #1123 extends with five new dimensions plus ``related_to`` (the generic
    fallback used by ``kg_predictions._record_predictions`` when a model
    surfaces a relation outside the curated set):

    - ``corroborates`` — independent evidence agreeing with the source
      claim. Distinct from ``supports`` (which just reinforces with
      additional evidence drawn from the same line of reasoning).
    - ``derives_from`` — claim B is inferred from / built on claim A;
      removing A invalidates B. Stronger than ``cites``.
    - ``cites`` — B references A as a source. Bibliographic / citation
      graph use.
    - ``follows`` — temporal sequence (A then B). Doesn't imply
      causation; ``caused_by`` is the explicit causal claim.
    - ``caused_by`` — A is the cause of B. Strong claim; reviewers
      should treat with corroboration.
    - ``related_to`` — generic fallback when the typed kinds don't
      fit. Closes the latent crash in
      ``kg_predictions.py:269`` where the relation_map fallback
      referenced this value before it existed.

    Note: ``contests`` was considered as a synonym for ``contradicts``
    but excluded — same semantic, different word, doesn't earn a
    separate enum slot. Writers should keep using ``contradicts``.
    """

    supports = "supports"
    contradicts = "contradicts"
    refines = "refines"
    duplicate_of = "duplicate_of"
    # --- #1123 Phase B additions ---
    corroborates = "corroborates"
    derives_from = "derives_from"
    cites = "cites"
    follows = "follows"
    caused_by = "caused_by"
    related_to = "related_to"


# --- #1123 attribution-taxonomy enums (Phase A) ---
# Three orthogonal axes of "how does this claim's text relate to its source":
# QuotationKind = how literal (warrant strength),
# ProvenanceLayer = where on the page (marginalia ≠ main text),
# SourceGenre = what kind of document genre per passage (a 19c collection
# may reprint an 18c royal decree — the genre is per-passage, not per-doc).


class QuotationKind(str, Enum):
    """How literally a claim reproduces its source text.

    Picks up the warrant strength: a verbatim quotation supports a stronger
    epistemic status than an inferred one. Defaults to ``paraphrase`` —
    that's the realistic default for an LLM extractor that summarised the
    source rather than copying it verbatim.
    """

    verbatim = "verbatim"
    paraphrase = "paraphrase"
    indirect = "indirect"
    inference = "inference"
    free_indirect = "free_indirect"


class ProvenanceLayer(str, Enum):
    """Where on a page the claim's source text lives.

    Marginalia and interlinear annotations were added by later readers and
    carry different evidentiary weight than the main text. ``main_text``
    is the default; PDF-bbox heuristics (top/bottom margin offsets) flip
    to ``marginalia`` or ``footnote``.
    """

    main_text = "main_text"
    marginalia = "marginalia"
    footnote = "footnote"
    annotation_later = "annotation_later"
    scribal_correction = "scribal_correction"
    interlinear = "interlinear"


class SourceGenre(str, Enum):
    """Genre of the source passage that produced this claim.

    Per-passage, not per-document — a 19th-century compiled collection may
    reprint an 18th-century royal decree alongside private letters; each
    excerpt carries its own genre. Classified per-doc at ingest, stamped
    onto every claim from that doc as a default; overridable per-claim.
    """

    petition = "petition"
    testimony = "testimony"
    royal_decree = "royal_decree"
    private_letter = "private_letter"
    receipt = "receipt"
    inventory = "inventory"
    deed = "deed"
    minutes = "minutes"
    report = "report"
    article = "article"
    book = "book"
    note = "note"
    other = "other"


class GeoPoint(BaseModel):
    """Lat/lon for the spatial scope a claim refers to.

    Distinct from entity locations (a claim about Pedro travelling from
    Popayán to Quito has a different geo scope than Pedro's birthplace).
    Optional precision_m lets the renderer draw a confidence radius
    instead of a point pin when locations are imprecise.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    precision_m: float | None = Field(
        default=None,
        description="Radius of locational uncertainty in metres (None = exact).",
    )
    place_name: str | None = None
    #: Declared, not converted (maps D5, `source.geo.crs-declared-on-existing`): every lat/lon this
    #: record has ever held is WGS 84 -- the geocoders and the map speak nothing else -- so a row an
    #: older build wrote reads back saying so. A coordinate in any other CRS is refused here; it goes
    #: through the world-point path, which records the CRS it arrived in (`models.geo`).
    crs: Literal["EPSG:4326"] = "EPSG:4326"


class EvidenceBasis(str, Enum):
    """How an evidential dimension was established."""

    asserted = "asserted"
    source_anchored = "source_anchored"
    inferred = "inferred"


class PlaceGeometryType(str, Enum):
    point = "point"
    region = "region"
    path = "path"
    set = "set"
    unknown = "unknown"


class AttributionRole(str, Enum):
    asserter = "asserter"
    reporter = "reporter"
    recorder = "recorder"
    editor = "editor"
    translator = "translator"
    extractor = "extractor"
    source_document = "source_document"


class Modality(str, Enum):
    """How a statement stands to the source (#7937): one value, never mixed into `epistemic_status`."""

    stated = "stated"
    reported = "reported"
    hearsay = "hearsay"
    conditional = "conditional"
    intended = "intended"
    obliged = "obliged"


class Polarity(str, Enum):
    """`denied` is what the source says did not happen; it is not a rejection of the statement."""

    affirmed = "affirmed"
    denied = "denied"


class DateCalendar(str, Enum):
    gregorian = "gregorian"
    julian = "julian"
    hijri = "hijri"
    french_republican = "french_republican"
    regnal = "regnal"
    feast = "feast"
    other = "other"
    unknown = "unknown"


class ReviewVerdict(str, Enum):
    keep = "keep"
    fix = "fix"
    reject = "reject"
    none = "none"


#: The general roles a project's open list starts from (#7937). A role the list lacks is kept in `role_as_written`.
SEED_EVENT_ROLES: tuple[str, ...] = (
    "agent", "object", "recipient", "from", "beneficiary", "before", "witness", "appraiser", "instrument", "place",
)


class EvidenceSpan(BaseModel):
    """The words of the page one part of a statement rests on; the reading is held beside it, never in its place."""

    part: str = Field(description="subject, verb, object, a role key, date, speaker, status, polarity or amount")
    reading_id: str = Field(description="id of the stored text the offsets are in")
    reading_level: str = Field(description="level of that text (e.g. page, line, transcription)")
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    text: str = Field(description="the slice itself, never edited after it is read")
    matched_by: Literal["exact", "tolerance"] = "exact"
    derived_by: str | None = Field(default=None, description="the rule, model or person that made the reading")

    @model_validator(mode="after")
    def _offsets_ordered(self) -> "EvidenceSpan":
        if self.char_end < self.char_start:
            raise ValueError("a span ends before it starts")
        return self


class AmountPart(BaseModel):
    number: float
    unit_id: str


class Amount(BaseModel):
    """What a source pays or counts: parts of one unit system, the words as written, and the total in the smallest unit."""

    parts: list[AmountPart] = Field(default_factory=list)
    as_written: str = ""
    total_smallest_unit: float | None = None


class EvidentialDateRange(BaseModel):
    """Temporal evidence for a claim/entity, including basis and confidence."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    start: str | None = None
    end: str | None = None
    open_start: bool = False
    open_end: bool = False
    circa: bool = False
    precision: str | None = None
    label: str | None = None
    #: How the source numbers its years before 1 AD (maps D6/D7): "historical" has no year 0
    #: (-330 is 330 BC -- Pleiades), "astronomical" has one (-329 is 330 BC -- ISO 8601, Wikidata).
    #: The years are kept as the source wrote them; only comparison converts (`knowledge.places`).
    numbering: Literal["historical", "astronomical"] | None = None
    basis: EvidenceBasis
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    source_document_id: str | None = None
    source_page_label: str | None = None
    source_field: str | None = None
    source_excerpt: str | None = None
    source_char_start: int | None = None
    source_char_end: int | None = None
    rationale: str | None = None
    created_by: str = "extractor"


class RelativePlace(BaseModel):
    """A place described relative to another -- "21 leguas de Quito", "96 leguas al N de Santa Fe"
    (maps D10, `source.geo.relative-place`). Stored as the source says it: the anchor, the relation,
    the distance AS WRITTEN with its number and unit, and a certainty. Never a point: it resolves on
    read to an AREA of uncertainty through the unit's conversion (`knowledge.units`)."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    #: The place it is relative to (an entity whose geometry is the anchor).
    anchor_entity_id: str
    #: The relation as written ("de", "al N de").
    relation_as_written: str | None = None
    #: A compass bearing FROM the anchor, in degrees (N = 0, E = 90), when the source gives a direction;
    #: None: a distance in any direction.
    bearing_deg: float | None = Field(default=None, ge=0.0, lt=360.0)
    #: How wide the direction is, either side: an eight-point word ("N") is ±22.5°.
    bearing_halfwidth_deg: float = Field(default=22.5, gt=0.0, le=180.0)
    #: The distance exactly as written ("21 leguas"), never rewritten.
    distance_as_written: str = Field(min_length=1)
    distance_value: float = Field(gt=0.0)
    #: A key of `knowledge.units.UNITS` ("legua").
    unit: str
    #: Scholarly certainty, 0-1 (`source.sure.three-kinds`), or None when not said.
    certainty: float | None = Field(default=None, ge=0.0, le=1.0)


class EvidentialPlace(BaseModel):
    """Spatial evidence for a claim/entity, from points through named sets."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    label: str
    geometry_type: PlaceGeometryType = PlaceGeometryType.unknown
    places: list[str] = Field(default_factory=list)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    precision_m: float | None = None
    # GEOGRAPHIC extent — a lat/lon bounding box, NOT an image region. Renamed
    # from `bbox` on 2026-08-20: six other models use `bbox`/`source_bbox` for
    # a rectangle on a page image, and this one sitting among them meant a
    # reader (or a grep-driven refactor) could fold a map extent into the
    # image-anchor type. The name now says which kind it is.
    geo_bbox: list[float] | None = None
    geojson: dict | None = None
    #: When this geometry held (maps D7, `source.geo.geometry-over-time`): a span, or a point in time
    #: (start == end). None: undated -- listed apart, never taken as valid at a given date.
    when: EvidentialDateRange | None = None
    #: A place described relative to another (maps D10): no coordinates of its own; resolves on read.
    relative: RelativePlace | None = None
    #: Declared, not converted (maps D5, `source.geo.crs-declared-on-existing`): every lat/lon this
    #: record has ever held is WGS 84 -- the geocoders and the map speak nothing else -- so a row an
    #: older build wrote reads back saying so. A coordinate in any other CRS is refused here; it goes
    #: through the world-point path, which records the CRS it arrived in (`models.geo`).
    crs: Literal["EPSG:4326"] = "EPSG:4326"
    basis: EvidenceBasis
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    source_document_id: str | None = None
    source_page_label: str | None = None
    source_field: str | None = None
    source_excerpt: str | None = None
    #: A geometry ADOPTED from a map (maps D8, `source.geo.boundary-from-map`): the boundary segment
    #: it was worked out from and the georeferencing pass (so, the transformation) that placed it.
    adopted_from_segment_id: str | None = Field(default=None, description=(
        "The boundary Segment (a real `Segment` record id) whose worked-out world shape this "
        "geometry was adopted from (`entity.adopt_boundary`). NOT the claims' legacy "
        "`source_segment_id`, which names an entry in a segmentation artifact."))
    adopted_from_pass_id: str | None = Field(default=None, description=(
        "The georeferencing SegmentPass whose transformation placed the adopted shape."))
    rationale: str | None = None
    created_by: str = "extractor"

    @model_validator(mode="before")
    @classmethod
    def _adopted_from_earlier_names(cls, data):
        """The two fields were first written (maps D8, 68100f206) as `source_segment_id` and
        `source_pass_id` -- the first a name the claims' legacy artifact field already uses for
        something else. A place stored under those names reads back under the new ones."""
        if isinstance(data, dict) and ("source_segment_id" in data or "source_pass_id" in data):
            data = dict(data)
            for old, new in (("source_segment_id", "adopted_from_segment_id"), ("source_pass_id", "adopted_from_pass_id")):
                if old in data:
                    value = data.pop(old)
                    data.setdefault(new, value)
        return data


class AttributionStep(BaseModel):
    """One actor in a claim attribution chain."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    role: AttributionRole
    name: str | None = None
    entity_id: str | None = None
    document_id: str | None = None
    label: str | None = None
    basis: EvidenceBasis = EvidenceBasis.asserted
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    source_excerpt: str | None = None
    source_char_start: int | None = Field(default=None, ge=0)
    source_char_end: int | None = Field(default=None, ge=0)
    source_field: str | None = None
    order: int = 0


class SourceSupport(BaseModel):
    """Per-source evidence supporting a canonical claim/entity."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    source_document_id: str
    source_page_label: str | None = None
    source_excerpt: str | None = None
    source_char_start: int | None = None
    source_char_end: int | None = None
    #: WHERE on the page this evidence sits, as the shared anchor
    #: (2026-08-22). Was a bare `source_bbox` naming no frame and no
    #: coordinate space. `source_char_start`/`source_char_end` above stay for
    #: now — they are the #913 substrate read directly in several places, and
    #: folding them into the anchor is the next retirement, not this one.
    source_anchor: SourceAnchor | None = None
    support_basis: EvidenceBasis = EvidenceBasis.asserted
    support_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    date_values: list[EvidentialDateRange] = Field(default_factory=list)
    place_values: list[EvidentialPlace] = Field(default_factory=list)
    attribution_chain: list[AttributionStep] = Field(default_factory=list)


class ProvenanceStep(BaseModel):
    """One step in a document's chain of custody.

    Example sequence for a colonial bill of sale:
        filed 1699 (Popayán) → copied 1933 (compiled into archive series)
        → scanned 2019 → accessed 2026 (researcher).

    Each step records who did what, when, where. Empty actor/date is fine
    when the step is implicit or unknown.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    action: str = Field(
        description="What happened: 'filed', 'copied', 'scanned', 'accessed', etc.",
    )
    actor: str | None = Field(
        default=None,
        description="Who performed the action (person / institution / agent).",
    )
    date: str | None = Field(
        default=None, description="ISO 8601 — date or partial date.",
    )
    location: str | None = None
    notes: str | None = None


class ImageProvenance(BaseModel):
    """For digitised images: who/when/how the digital surrogate was captured.

    Separate from document-level provenance because the same physical
    document can have multiple captures (initial scan + reshoot for
    damaged page); image_provenance describes THIS particular digital
    artifact, not the document's broader chain of custody.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    photographer: str | None = None
    capture_date: str | None = Field(
        default=None, description="ISO 8601 — when the digital image was captured.",
    )
    equipment: str | None = Field(
        default=None,
        description="Camera / scanner make + model.",
    )
    condition_notes: str | None = Field(
        default=None,
        description="Notable damage, fading, or capture limitations.",
    )


class BookStructureNode(BaseModel):
    """Hierarchical book structure anchored to a source document's pages.

    A node represents a chapter / section / subsection range over the flat
    page list for a parent PDF. The rows are intentionally parallel to the
    page tree: pages stay where they are, and structure nodes reference
    ``start_sequence`` / ``end_sequence`` instead of re-parenting page rows.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    source_document_id: str = Field(
        description="Parent PDF / book document this structure was derived from."
    )
    title: str = Field(description="Heading text from the outline / TOC.")
    level: int = Field(
        ge=1,
        description="Outline depth, where 1=chapter, 2=section, 3=subsection.",
    )
    kind: str = Field(
        default="section",
        description="Human-readable structural kind (chapter/section/subsection).",
    )
    start_sequence: int = Field(
        ge=1,
        description="1-based page sequence where this node begins.",
    )
    end_sequence: int | None = Field(
        default=None,
        ge=1,
        description="1-based page sequence where this node ends, inclusive.",
    )
    parent_structure_id: str | None = Field(
        default=None,
        description="Parent structure node in the hierarchy (null at root).",
    )
    basis: str = Field(
        default="toc",
        description="Provenance basis: 'toc', 'heuristic', or 'llm'.",
    )
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source_page_label: str | None = None
    source_excerpt: str | None = None
    source_char_start: int | None = None
    source_char_end: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_by: str = "extractor"


class InclusionScopeType(str, Enum):
    library = "library"
    folder = "folder"
    document = "document"


class PredictionEntity(BaseModel):
    text: str
    type: str  # person, location, organization, date, etc.
    start: int
    end: int


class PredictionUncertaintySpan(BaseModel):
    start: int
    end: int
    reason: str


class PredictionLink(BaseModel):
    target_claim_id: str
    link_type: str  # next_logical, supports, contradicts, refines


class PredictionMetadata(BaseModel):
    confidence: float
    model: str
    entities: list[PredictionEntity] = Field(default_factory=list)
    uncertainty_spans: list[PredictionUncertaintySpan] = Field(default_factory=list)
    predicted_links: list[PredictionLink] | None = None


def derived_aliases(aliases: list[str] | None, names: list, canonical_name: str) -> list[str]:
    """`KnowledgeEntity.aliases` as its validator derives it: the older plain aliases, then every name's text and
    romanized form. `names` are EntityName or their stored dicts, so a names-only read (`Database.query_fields`) derives
    the same list without hydrating the entity (#6236, reviewer b22)."""
    seen = dict.fromkeys(aliases or [])
    for name in names or []:
        forms = (name.get("text"), name.get("romanized")) if isinstance(name, dict) else (name.text, name.romanized)
        for form in forms:
            if form and form != canonical_name:
                seen.setdefault(form, None)
    return list(seen)


class EntityName(BaseModel):
    """One name of an entity, as a source attests it (maps D6, `source.geo.names-over-time`): the
    form in its own script, its language and script, when it was used, and who says so. The
    entity's `aliases` is DERIVED from these (plus older plain aliases): one answer to "what is it
    called", read the old way or the new."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    #: As attested, in its own script ("Λουκοτοκία").
    text: str = Field(min_length=1)
    #: A romanized form, when the source gives one ("Loutokotia").
    romanized: str | None = None
    #: BCP 47, as the source gives it -- never guessed from the script (#5176).
    language: str | None = None
    #: ISO 15924: the source's, else the text's own letters (`script_of_text`).
    script: str | None = None
    when: EvidentialDateRange | None = None
    #: The record attesting it: a URI or a document id.
    source: str | None = None
    provenance_kind: ProvenanceKind = ProvenanceKind.unknown
    created_by: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class KnowledgeEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    parent_id: str | None = None
    canonical_name: str
    entity_type: EntityType = EntityType.other
    aliases: list[str] = Field(default_factory=list)
    description: str | None = None
    language: str | None = None
    metadata: dict = Field(default_factory=dict)
    #: Dated, sourced names (maps D6). `aliases` reads them too (below).
    names: list[EntityName] = Field(default_factory=list)
    date_values: list[EvidentialDateRange] = Field(default_factory=list)
    place_values: list[EvidentialPlace] = Field(default_factory=list)
    attribution_chain: list[AttributionStep] = Field(default_factory=list)
    source_supports: list[SourceSupport] = Field(default_factory=list)
    source_document_ids: list[str] = Field(
        default_factory=list,
        description="Document/page ids this entity was extracted from (per-page scope; parent aggregates via descendants). #1562",
    )
    curation_state: EntityCurationState = EntityCurationState.unreviewed
    corroboration_count: int = 0
    merged_into_id: str | None = None
    kinds: list[str] = Field(default_factory=list)
    source_word: str | None = None
    memberships: list[CategoryMembership] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _aliases_read_the_names(self) -> "KnowledgeEntity":
        """`aliases` is DERIVED (ruled 2026-09-28): the older plain aliases, then every name's text
        and romanized form -- so each reader of `aliases` (search, matching, dedupe, the inspector)
        sees the names, and "what is it called" has one answer. A name's metadata lives only in
        `names`; `aliases` never holds anything a name does not, except the older plain ones."""
        self.aliases = derived_aliases(self.aliases, self.names, self.canonical_name)
        return self

    def add_attribution(self, entry: dict) -> bool:
        """Add who put this entity in the graph to `attribution_chain` (`kg.entity.says-who-made-it`): an
        `extractor` entry for a model run (provider, model, `run_id`, `at`), an `editor` entry for a person.
        Only ever added: an entry already there for the same role, name, model and run is kept as it is, and
        nothing is replaced (a new page it found this on is only noted on it). True when the entity changed."""
        key = (entry.get("role"), entry.get("name"), entry.get("label"), entry.get("run_id"))
        for step in self.attribution_chain:
            if (getattr(step.role, "value", step.role), step.name, step.label, getattr(step, "run_id", None)) == key:
                # One step per (who, run), not per page (#6127): the pages it found this on ride in `document_ids`.
                page = entry.get("document_id")
                pages = [step.document_id, *(getattr(step, "document_ids", None) or [])]
                if page is None or page in pages:
                    return False
                step.document_ids = [*pages[1:], page]
                return True
        self.attribution_chain = [*self.attribution_chain,
                                  AttributionStep.model_validate({**entry, "order": len(self.attribution_chain)})]
        return True

    def drop_names(self, texts) -> None:
        """Take names whose text is one of `texts` off the entity -- with their aliases (a split or an
        unmerge moves a name away; leaving it in `names` would put it straight back into `aliases`)."""
        gone = set(texts)
        dropped = {form for n in self.names if n.text in gone for form in (n.text, n.romanized) if form}
        self.names = [n for n in self.names if n.text not in gone]
        self.aliases = [a for a in self.aliases if a not in gone and a not in dropped]


class AuthoritySnapshot(BaseModel):
    """A locally cached external-authority record; never a live lookup result."""

    id: str = Field(default_factory=_new_id)
    authority: str
    authority_id: str
    label: str
    aliases: list[str] = Field(default_factory=list)
    type: str | None = None
    description: str | None = None
    source_url: str
    fetched_at: datetime = Field(default_factory=utc_now)


class LibrarySetting(BaseModel):
    """A setting scoped to one library database, never the app registry."""

    id: str
    value: str
    updated_at: datetime = Field(default_factory=utc_now)


class EntityResolutionRule(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    rule_type: EntityResolutionRuleType
    match_canonical_name: str
    match_entity_type: EntityType | None = None
    target_canonical_name: str | None = None
    target_entity_type: EntityType | None = None
    reason: str
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ClaimSuppressionRule(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    action: ClaimSuppressionRuleAction
    match_predicate_verb: str | None = None
    match_subject_name: str | None = None
    match_object_phrase: str | None = None
    # #5074: scope a rule to ONE source document. None = the whole library (every rule that
    # existed before this field). A rule written by DELETING a claim is scoped to that claim's
    # document: deleting "Ana signed a deed" from page 1 must not suppress the same triple where
    # page 2 really says it.
    match_source_document_id: str | None = None
    suppress_is_a_copulas: bool = False
    reason: str
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class EntityMergeOperationType(str, Enum):
    merge = "merge"
    split = "split"
    undo_merge = "undo_merge"
    undo_split = "undo_split"
    authority_link = "authority_link"


class EntityMergeAudit(BaseModel):
    """Immutable audit record for entity merge/split operations."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    operation_type: EntityMergeOperationType
    source_entity_ids: list[str]  # entities absorbed (merge) or split apart (split)
    target_entity_id: str  # canonical entity involved
    alias_changes: dict = Field(
        default_factory=dict,
        description="Keys: 'added', 'removed', 'moved_to', 'restored_from'",
    )
    reversal_id: str | None = None  # set to the audit ID that reverses this operation
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)


class ClaimMergeOperationType(str, Enum):
    merge = "merge"
    unmerge = "unmerge"


class ClaimMergeAudit(BaseModel):
    """Immutable audit record for claim merge / unmerge operations."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    operation_type: ClaimMergeOperationType
    source_claim_ids: list[str]
    target_claim_id: str
    merge_details: dict = Field(
        default_factory=dict,
        description=(
            "Opaque audit payload capturing claim/link snapshots and "
            "merge-side provenance changes so unmerge can restore state."
        ),
    )
    reversal_id: str | None = None
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)


class ClassificationDimension(str, Enum):
    """Which classification axis a registry value belongs to (#915).

    ``node_class`` (#1570) is the Tinderbox-style prototype/class axis for
    workspace curated items; values key off ``ClassificationValue.key``.
    """

    epistemic_status = "epistemic_status"
    claim_type = "claim_type"
    entity_type = "entity_type"
    document_prototype = "document_prototype"
    node_class = "node_class"
    thing_category = "thing_category"
    person_category = "person_category"


class ClassificationValue(BaseModel):
    """User-extensible classification taxonomy entry (#915).

    Replaces the hardcoded EpistemicStatus / ClaimType / EntityType
    enums for runtime registry: users add new buckets via
    /api/classifications without code changes. Built-in values are
    seeded on first run and protected from deletion.

    Example custom values a historiographer might add:
    - dimension=epistemic_status, key="contested", label="Contested"
    - dimension=claim_type, key="ethnographic", label="Ethnographic"
    - dimension=entity_type, key="plant_species", label="Plant species"
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    dimension: ClassificationDimension
    key: str = Field(
        description="Machine-readable identifier; lowercase, used in queries.",
    )
    label: str = Field(description="Human-readable display string.")
    description: str | None = None
    parent_key: str | None = Field(
        default=None,
        description="Optional hierarchy: 'binding' parent of 'constitutional'.",
    )
    attributes: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Prototype definition attributes (node-model P1, #2591). For "
            "dimension=document_prototype these are inheritable defaults a node "
            "of this prototype carries; resolved via node_prototypes.py, where a "
            "child prototype's attributes override its parent_key chain. Other "
            "dimensions leave this empty."
        ),
    )
    color: str | None = Field(
        default=None, description="Hex tint for badge rendering, e.g. '#FF8800'."
    )
    icon: str | None = Field(default=None, description="SF Symbol name for inspector chips.")
    is_builtin: bool = Field(
        default=False,
        description="Built-in values (tentative/confirmed/...) cannot be deleted.",
    )
    sort_order: int = 0
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class LibraryEntityType(BaseModel):
    """Per-library entity type customization (#874).

    Links a library to the entity_type ClassificationValue keys it allows.
    Enables each library to define its own extraction taxonomy without
    code changes. The extraction layer reads this table at runtime to
    validate and filter entity types.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    library_id: str = Field(description="Reference to the Library.")
    entity_type_key: str = Field(
        description="Machine-readable entity type key from ClassificationValue."
    )
    enabled: bool = Field(
        default=True,
        description="Whether this type is active for extraction in this library.",
    )
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class DocumentCitation(BaseModel):
    """One document citing another (#906).

    Captures both the structural fact (A cites B) and the textual
    evidence (where in A the citation appears). Confidence reflects
    how certain the detector is that ``target_document_id`` is the
    right resolution — needed when matching a bibliography string
    to an in-library document by fuzzy title + author.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    source_document_id: str   # the citing document
    target_document_id: str | None = Field(
        default=None,
        description="The cited document if resolved in the library, else None.",
    )
    target_citation_text: str = Field(
        description="The citation as it appears in the source (the raw string).",
    )
    page_label: str | None = None
    char_start: int | None = None
    char_end: int | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    detector: str = Field(
        default="manual",
        description="Which detector emitted this citation: manual / regex / llm / bibtex_import",
    )
    metadata: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class ReferenceKind(str, Enum):
    """Standard BibTeX entry types for first-class references."""

    article = "article"
    book = "book"
    booklet = "booklet"
    inbook = "inbook"
    incollection = "incollection"
    inproceedings = "inproceedings"
    manual = "manual"
    mastersthesis = "mastersthesis"
    misc = "misc"
    phdthesis = "phdthesis"
    proceedings = "proceedings"
    techreport = "techreport"
    unpublished = "unpublished"


class ReferenceStatus(str, Enum):
    """Lifecycle for a bibliographic reference."""

    to_find = "to_find"
    searching = "searching"
    found_external = "found_external"
    unavailable = "unavailable"
    verified = "verified"
    duplicate = "duplicate"
    ignore = "ignore"


class ReferenceVerificationSource(str, Enum):
    """Where a verification signal came from."""

    crossref = "crossref"
    openalex = "openalex"
    openlibrary = "openlibrary"
    manual = "manual"


class ReferenceCitationLocation(str, Enum):
    """Where a reference was observed in a document."""

    body = "body"
    footnote = "footnote"
    bibliography = "bibliography"
    note = "note"
    metadata = "metadata"
    unknown = "unknown"


def _reference_entry_type(kind: ReferenceKind) -> str:
    """Map a reference kind to a BibTeX entry type."""

    return kind.value


def _render_reference_bibtex(reference: "Reference") -> str:
    """Render canonical BibTeX for a reference row."""
    from fichero_server.bibliography.importers import write_bibtex

    metadata = dict(reference.metadata or {})
    metadata.setdefault("bibtex_entry_type", _reference_entry_type(reference.kind))
    metadata.setdefault("bibtex_cite_key", reference.id)
    return write_bibtex(
        [
            {
                "authors": reference.authors,
                "title": reference.title,
                "year": reference.year,
                "journal_or_book": reference.journal_or_book,
                "publisher": reference.publisher,
                "doi": reference.doi,
                "isbn": reference.isbn,
                "pages": reference.pages,
                "language": reference.language,
                "notes": reference.notes,
                "kind": reference.kind.value,
                "metadata": metadata,
            }
        ]
    )


def _parse_reference_bibtex(text: str) -> dict[str, Any]:
    """Parse a single-entry BibTeX string into Reference fields."""
    from fichero_server.bibliography.importers import read_bibtex

    entries = read_bibtex(text)
    if not entries:
        return {}
    parsed = entries[0]
    metadata = dict(parsed.get("metadata") or {})
    entry_type = str(metadata.get("bibtex_entry_type") or "misc")
    year_value = parsed.get("date")
    year = int(year_value) if isinstance(year_value, str) and year_value.isdigit() else None
    kind = next(
        (member for member in ReferenceKind if member.value == entry_type),
        ReferenceKind.misc,
    )
    extras = dict(metadata.get("bibtex_fields") or {}) if isinstance(metadata.get("bibtex_fields"), dict) else {}
    for key in ("url", "volume", "issue", "issn"):
        value = parsed.get(key)
        if value not in (None, ""):
            extras.setdefault(key, value)
    if extras:
        metadata["bibtex_fields"] = extras
    journal_or_book = parsed.get("journal") or extras.get("booktitle")
    out: dict[str, Any] = {
        "kind": kind,
        "authors": parsed.get("authors", []),
        "title": parsed.get("title", ""),
        "year": year,
        "journal_or_book": journal_or_book,
        "publisher": parsed.get("publisher"),
        "doi": parsed.get("doi"),
        "isbn": parsed.get("isbn_13") or parsed.get("isbn_10"),
        "pages": parsed.get("pages"),
        "language": parsed.get("language"),
        "notes": parsed.get("notes", ""),
        "metadata": metadata,
    }
    return {k: v for k, v in out.items() if v is not None}


class Reference(BaseModel):
    """A first-class bibliographic reference (#1103).

    References live independently of documents. They can be extracted
    from a document, verified externally, annotated by the user, or
    later realized as a backing library document.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    bibtex: str = Field(
        default="",
        description="Canonical BibTeX record string for this reference.",
    )
    authors: list[str] = Field(default_factory=list)
    title: str = ""
    year: int | None = None
    kind: ReferenceKind = ReferenceKind.misc
    journal_or_book: str | None = None
    publisher: str | None = None
    doi: str | None = None
    isbn: str | None = None
    pages: str | None = None
    language: str | None = None
    verification_score: float | None = Field(default=None, ge=0.0, le=1.0)
    verification_source: ReferenceVerificationSource | None = None
    verified_at: datetime | None = None
    realized_as_document_id: str | None = None
    notes: str = ""
    tags: list[str] = Field(default_factory=list)
    status: ReferenceStatus = ReferenceStatus.to_find
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _synchronise_bibtex(self):
        """Keep bibtex and the denormalized fields aligned."""

        if self.bibtex.strip():
            parsed = _parse_reference_bibtex(self.bibtex)
            for key, value in parsed.items():
                if key == "metadata":
                    current = self.metadata if isinstance(self.metadata, dict) else {}
                    merged = {**parsed["metadata"], **current}
                    self.metadata = merged
                    continue
                current = getattr(self, key, None)
                if key == "kind":
                    if current == ReferenceKind.misc and value != ReferenceKind.misc:
                        setattr(self, key, value)
                    continue
                if current in (None, "", [], {}):
                    setattr(self, key, value)

        self.bibtex = _render_reference_bibtex(self)
        return self


class ReferenceProvenance(BaseModel):
    """One occurrence of a reference in a document (#1103)."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    reference_id: str
    document_id: str
    page: str | None = None
    span_start: int | None = None
    span_end: int | None = None
    citation_location: ReferenceCitationLocation = ReferenceCitationLocation.unknown
    created_at: datetime = Field(default_factory=utc_now)


class ProjectStatus(str, Enum):
    """Lifecycle of a research workspace (#918)."""

    active = "active"
    archived = "archived"
    shipped = "shipped"


class Project(BaseModel):
    """A research workspace — named container for sources + analysis (#918).

    Groups documents, entities, claims, notes, and interpretations
    under a single project context (a thesis chapter, a JLAR review,
    a conference talk). Inclusion is via ProjectInclusion rows so
    the same KG row can sit in multiple projects.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    name: str
    description: str | None = None
    color: str | None = None
    icon: str | None = None  # SF Symbol name for the sidebar
    status: ProjectStatus = ProjectStatus.active
    members: list[str] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ProjectInclusion(BaseModel):
    """One KG row's membership in a project (#918)."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    project_id: str
    target_id: str
    target_type: str = Field(
        description="'document' | 'entity' | 'claim' | 'note' | 'interpretation' | 'annotation'"
    )
    role: str | None = Field(
        default=None,
        description="Optional role label: 'primary source' | 'argument' | 'draft' | ...",
    )
    notes: str | None = None
    added_by: str = "human"
    added_at: datetime = Field(default_factory=utc_now)


class NoteKind(str, Enum):
    """Zettelkasten note kinds (#917)."""

    zettel = "zettel"          # atomic idea, one note per concept
    reference = "reference"    # literature note — summary of a source
    hub = "hub"                # structure note — index over related zettels
    inbox = "inbox"            # quick capture, not yet processed
    fleeting = "fleeting"      # transient thought, may or may not become a zettel
    permanent = "permanent"    # the elaborated, well-formed idea


class Note(BaseModel):
    """A Zettelkasten-style atomic user note (#917).

    Notes are user-authored prose units that link to each other,
    to entities, to claims, and to documents — forming a personal
    knowledge graph independent of the source corpus's KG.

    Distinct from Annotation: annotations are anchored to a specific
    document region (a highlight on page 14). Notes are floating —
    they can reference any number of documents/claims/entities but
    don't sit on a document themselves.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    title: str | None = None
    body: str = ""  # rich-text markdown
    kind: NoteKind = NoteKind.zettel
    tags: list[str] = Field(default_factory=list)

    # Cross-links to other KG nodes. Each list holds ids of the
    # appropriate type; bidirectional resolution is via NoteLink for
    # note↔note edges (other targets are unidirectional from the note).
    linked_note_ids: list[str] = Field(default_factory=list)
    linked_entity_ids: list[str] = Field(default_factory=list)
    linked_claim_ids: list[str] = Field(default_factory=list)
    linked_document_ids: list[str] = Field(default_factory=list)
    page_id: str | None = None
    folder_id: str | None = None
    linked_structure_node_id: str | None = None

    # Luhmann-style numeric address (optional). "1.4a.2" denotes
    # zettel #2 under branch 1.4a. Free-form so users can adopt other
    # conventions.
    address: str | None = None
    parent_address: str | None = None

    author_type: str = "user"  # "user" | "ai"
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Milestone(BaseModel):
    """User-authored milestone content that can be filed into the node tree."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    title: str
    description: str = ""
    parent_id: str
    status: str = "planned"
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class NoteLink(BaseModel):
    """Bidirectional link between two Notes — the Zettelkasten edge (#917).

    Stored separately from Note.linked_note_ids so both sides can
    query the relation efficiently and the link itself can carry
    metadata (type, annotation).
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    source_note_id: str
    target_note_id: str
    link_type: str = "free"     # follows | references | contradicts | supports | free
    annotation: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class AnnotationKind(str, Enum):
    """User annotation kinds (#914).

    Each kind has slightly different rendering + payload conventions:
    - highlight: coloured tint over a span; ``color`` + ``rating`` carry weight
    - note: margin/sticky note; ``text`` is the body
    - rating: 1-5 importance flag; ``rating`` carries weight
    - bookmark: navigation marker; ``text`` optional label
    - comment: threaded discussion (future); ``text`` is the body
    """

    highlight = "highlight"
    note = "note"
    rating = "rating"
    bookmark = "bookmark"
    comment = "comment"
    # Markup kinds (Daniel, 2026-08-30): the annotation bar's line tool and
    # the highlight split-button's underline/strikethrough modes persist as
    # their own kinds — a strikethrough is a judgement, not a tint.
    line = "line"
    underline = "underline"
    strikethrough = "strikethrough"


class MarkTarget(BaseModel):
    """One segment a mark is attached to, and optionally the stretch of its reading it covers
    (Q6, ruled 2026-09-27: a mark applies to the SELECTION). Character offsets are into the
    segment's counting reading, end exclusive."""

    segment_id: str
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _range_in_order(self) -> "MarkTarget":
        if (self.char_start is None) != (self.char_end is None):
            raise ValueError("a character range names both its start and its end")
        if self.char_start is not None and self.char_end is not None and self.char_end < self.char_start:
            raise ValueError("a character range ends after it starts")
        return self


class Annotation(BaseModel):
    """User-authored annotation on a document, text span, or image region (#914).

    Anchored to a Document via document_id, optionally further refined
    by char_start/char_end (text spans, reuses #913's offsets) and/or
    bbox (image / PDF rectangles). Workflows can consume annotations
    as AI input (see #914 comment on workflow-input extension) so a
    bbox over 10% of a 100MB image becomes the cropped input that
    Apple Intelligence actually sees.

    Distinct from KnowledgeClaim — annotations are user-authored
    surface marks, claims are knowledge-graph propositions. A
    highlight can be promoted to a claim via
    POST /api/annotations/{id}/promote-to-claim.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    document_id: str | None = None
    page_id: str | None = None
    folder_id: str | None = None
    page_index: int | None = None  # 0-indexed page number (integer)
    page_label: str | None = None  # human-readable label e.g. "Page 14"
    # Sub-page anchors (reuse #913 substrate).
    char_start: int | None = None
    char_end: int | None = None
    # WHERE this annotation points, as the shared anchor (2026-08-22).
    #
    # This was a bare `bbox: list[float]` whose description said "fractions of
    # source dimensions" — and "source" was never defined. That is the exact
    # defect this whole program exists to remove: four numbers that never name
    # the pixel frame they are fractions OF. A highlight drawn on an enhanced,
    # deskewed rendition was stored indistinguishably from one drawn on the
    # archival original, so it could be redrawn over the wrong pixels and
    # nothing in the record could tell.
    #
    # `SourceAnchor` carries `rendition_id`, so a user's highlight can finally
    # say which frame it was drawn on — the same guarantee the OCR boxes got.
    # It also brings `granularity`, `polygon` for regions a rectangle cannot
    # express, and `refines` for a span WITHIN a region, which is what the W3C
    # export needs to emit `refinedBy` instead of a flat "any of these" list.
    #
    # `char_start`/`char_end` above stay for now: they are the #913 substrate
    # that predates anchors and are read directly in several places. The anchor
    # can carry them too; unifying that is the next retirement, not this one.
    anchor: SourceAnchor | None = Field(
        default=None,
        description=(
            "Where this annotation points: the region and/or span, naming the "
            "rendition its coordinates belong to."
        ),
    )
    # How this annotation is anchored to its source — lets the reader render the
    # right control (text highlight vs image box vs a paragraph checkmark) and
    # lets workflows pick the right crop mode (#2256). Free-form string rather
    # than an enum so the additive UI vocabulary can grow without a model bump;
    # expected values today: "char_range", "bbox", "paragraph", "ink".
    anchor_kind: str | None = None
    # WHAT the mark is attached to, when it was made on a SELECTION (Q6, ruled 2026-09-27): the
    # selected segments, each with the stretch of its reading it covers. Empty for a mark attached
    # to an area drawn over the page (its `anchor` alone). The segments are the mark's identity;
    # the anchor is where it is drawn, and is derived from them when none is given.
    targets: list[MarkTarget] = Field(default_factory=list)
    # 0-indexed paragraph within the page, set when anchor_kind == "paragraph"
    # (paragraph checkmarks). Resolved against page_content paragraph offsets.
    paragraph_index: int | None = None
    ink_payload: str | None = None
    ocr_text: str | None = None
    ocr_provider: str | None = None
    ocr_model: str | None = None
    ocr_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    ocr_recorded_at: datetime | None = None

    kind: AnnotationKind
    text: str | None = None  # note body / comment text / bookmark label
    rating: int | None = Field(default=None, ge=1, le=5)
    color: str | None = Field(
        default=None,
        description="Hex colour for highlight tint, e.g. '#FFFF00'",
    )
    tags: list[str] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)

    # Cross-links — promote annotations into the KG.
    linked_claim_ids: list[str] = Field(default_factory=list)
    linked_entity_ids: list[str] = Field(default_factory=list)
    linked_note_ids: list[str] = Field(default_factory=list)  # see Note model

    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    # The bbox validator is gone with the field: `SourceAnchor` validates its
    # own rect by construction, so the rule is now enforced everywhere an
    # anchor exists rather than on this one model — which was the original
    # complaint (the invariant was written down and applied to 1 of 6 fields).

    @field_validator("color")
    @classmethod
    def validate_color(cls, value: str | None) -> str | None:
        return validate_annotation_color(value)


class PendingMatchState(str, Enum):
    """Lifecycle state of an EntityMatchCandidate."""
    pending = "pending"
    accepted = "accepted"  # human merged
    rejected = "rejected"  # human said "definitely different" — labelled negative
    #: The system took the pair away (one of its entities was taken back with its run): not a decision about the
    #: pair, so never a training label (`kg.entity.says-who-made-it`).
    withdrawn = "withdrawn"


class PendingMatchMethod(str, Enum):
    """Which detector flagged this candidate pair."""
    embedding_cosine = "embedding_cosine"
    splink = "splink"
    manual = "manual"
    graph_context = "graph_context"
    #: The same name written differently (`kg.entity.variant-spellings-proposed`).
    name_variant = "name_variant"
    #: A model run's name that only looks like an existing one (`kg.entity.models-propose-merges`).
    similar_name = "similar_name"
    #: The variant check's same-name and alias-collision pairs (`kg.entity.variant-spellings-proposed`).
    duplicate_name = "duplicate_name"
    #: An entity carried into this project by a transfer, matched by authority id or by name (#5657,
    #: `transfer.entities.match-is-proposed`): proposed, never merged by the transfer.
    transfer = "transfer"


class EntityMatchCandidate(BaseModel):
    """A pair of entities the system suspects might be the same, waiting
    on a human review-gate decision (#899 Phase D / #377).

    Created by ``upsert_entity`` when a fuzzy match falls in the
    review band (cosine 0.75-0.92 today). The reviewer accepts
    (merges survivor + candidate) or rejects (labelled negative,
    feeds splink/PyKEEN training).

    Decisions live on this row; the actual merge writes an
    ``EntityMergeAudit`` for the reversible history. Splitting
    review state from merge state lets us re-suggest the same pair
    if a user later edits one of the entities significantly.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    survivor_entity_id: str = Field(
        description="The entity that survives on accept — typically the older / more-claimed one."
    )
    candidate_entity_id: str = Field(
        description="The entity that absorbs into the survivor on accept."
    )
    score: float = Field(
        ge=0.0, le=1.0,
        description="Calibrated probability or cosine similarity in [0, 1].",
    )
    method: PendingMatchMethod = PendingMatchMethod.embedding_cosine
    state: PendingMatchState = PendingMatchState.pending
    reason: str | None = Field(
        default=None,
        description=(
            "Optional human-readable explanation of why the pair was "
            "flagged — useful when reviewing later. Examples: 'name "
            "token-set similarity 0.82', 'embedded description "
            "cosine 0.88'."
        ),
    )
    decided_by: str | None = None
    decided_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)


class MutationOperationType(str, Enum):
    create = "create"
    update = "update"
    delete = "delete"
    restore = "restore"


class MutationLog(BaseModel):
    """General-purpose mutation log for auditable entity/claim changes.

    Tracks before/after snapshots so any mutation can be reversed.
    Supports both individual undo and grouped AI-run rollback.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    entity_type: str = Field(
        description="Type of entity mutated: 'KnowledgeClaim', 'KnowledgeEntity', etc."
    )
    entity_id: str = Field(description="ID of the mutated entity")
    operation: MutationOperationType
    before_state: dict | None = Field(
        default=None,
        description="Full entity state before mutation (null for creates)",
    )
    after_state: dict | None = Field(
        default=None,
        description="Full entity state after mutation (null for deletes)",
    )
    changed_fields: list[str] | None = Field(
        default=None,
        description="Which fields were modified (for updates)",
    )
    run_id: str | None = Field(
        default=None,
        description="AI run ID if this mutation was part of an agent batch",
    )
    agent_id: str | None = Field(default=None)
    created_by: str = "human"
    reversal_id: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class KnowledgeClaim(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    text: str
    # --- single-source (backwards-compatible) ---
    # Optional: manually-asserted claims have no source document (create_claim_impl
    # already handles source_document_id=None). #2019.
    source_document_id: str | None = None
    #: Described in the contract on purpose (#4932): the older meaning is an entry in a
    #: segmentation artifact, and a client author reading the API had no warning against
    #: writing a Segment id here — which would merge two meanings in one published column
    #: in real research libraries.
    source_segment_id: str | None = Field(default=None, description=(
        "A client-supplied reference to an entry in a segmentation artifact's `data['segments']` list. NOT a `Segment` record id: this field predates the source model, has no engine producer, and conversion never writes to it (#4932). To point a claim at a segment, use the anchor's lasting segment id."
    ))
    source_page_label: str | None = None
    source_excerpt: str | None = None
    source_ref: str | None = None
    # --- sub-page anchor (#913) — character offset + optional bbox ---
    # Lets the inspector navigate to the exact span instead of just
    # the page. Populated by the catalogue extractor when source_text
    # can be located in page_content; nullable for legacy claims and
    # claims where the substring search fails.
    source_char_start: int | None = None
    source_char_end: int | None = None
    # --- Toulmin argument structure (#907) — populated only for ---
    # --- claim_type in {analysis, argument, interpretation, theory} ---
    # Fact claims stay flat (just text + SVO). Analytic claims gain the
    # six Toulmin slots: grounds (evidence), warrant (rule linking
    # grounds → claim), backing (support for warrant), qualifier
    # (presumably / usually), rebuttal (known counter).
    # All nullable so existing claims and fact claims survive.
    grounds: str | None = Field(
        default=None,
        description="Evidence: 'the heirs filed in 1933'.",
    )
    warrant: str | None = Field(
        default=None,
        description="Rule connecting grounds → claim.",
    )
    backing: str | None = Field(
        default=None,
        description="Support for the warrant — why the rule holds.",
    )
    qualifier: str | None = Field(
        default=None,
        description="'presumably' / 'usually' / 'in most cases'.",
    )
    rebuttal: str | None = Field(
        default=None,
        description="Known exception / counter-evidence.",
    )
    # --- temporal scope (#904) — when did this claim's content happen? ---
    # Distinct from created_at (when the claim was extracted). Lets the
    # inspector / SPARQL surface answer "what happened in 1933?"
    time_start: str | None = Field(
        default=None,
        description=(
            "Start of the time period the claim refers to, ISO 8601 "
            "(year / month / day). 'X became alcalde in 1933' → 1933-01-01."
        ),
    )
    time_end: str | None = Field(
        default=None,
        description=(
            "End of the time period — equal to time_start for "
            "instant events, later for ranges. 'X served from 1933 "
            "to 1937' → time_end=1937-12-31."
        ),
    )
    time_precision: str | None = Field(
        default=None,
        description="'year' | 'month' | 'day' | 'range' | 'decade' | 'century' | 'unknown'",
    )
    date_values: list[EvidentialDateRange] = Field(
        default_factory=list,
        description=(
            "Structured temporal evidence ranges. Each value records "
            "basis/assertion type, confidence, and source anchoring."
        ),
    )
    source_anchor: SourceAnchor | None = Field(
        default=None,
        description=(
            "Where this claim's evidence sits on the page, naming the "
            "coordinate space and the rendition it belongs to."
        ),
    )
    evidence_anchors: list[SourceAnchor] = Field(default_factory=list, description=(  # #7939
        "The statement's evidence as an ordered list of anchors, one per line: its components' anchors and the span "
        "holding the whole clause, by the lines' reading order and then by start. Empty when the words are on no tied line."))
    component_anchors: dict[str, list[SourceAnchor]] = Field(default_factory=dict, description=(
        "Each component's anchors (`subject`, `verb`, `object`), one per line it runs over, in reading order. "
        "A component whose words are not found once inside the clause has no entry."))
    # Was `source_bbox` (PDF pixels, unnamed); `SourceAnchor.space` states it, so PyMuPDF records `space=pixel`.
    # --- multi-source ---
    source_type: SourceType = SourceType.document
    source_ids: list[str] = Field(default_factory=list)  # additional source doc IDs
    source_page_labels: list[str] = Field(default_factory=list)  # pages per source
    source_languages: list[str] = Field(default_factory=list)  # languages per source
    # --- claim classification ---
    claim_type: ClaimType | None = None
    epistemic_status: EpistemicStatus | None = None
    # --- SVO triple (#984) — promoted to top-level fields from
    # metadata so OpenAPI codegen, DuckDB queries, and Pydantic
    # validation all see them as first-class.  The extractor (see
    # extractors.py:1375-1456) populates these alongside the legacy
    # metadata["subject"/"verb"/"object"] keys for one release of
    # backwards compat.  All nullable so legacy claims survive.
    subject_canonical: str | None = Field(
        default=None,
        description=(
            "Canonical name of the subject entity in this claim's S-V-O triple. "
            "For entity-bearing claims this matches the entity's canonical_name "
            "and (when present) subject_entity_id resolves to the entity row. "
            "For date-style claims the subject is the normalised date string."
        ),
    )
    subject_entity_id: str | None = Field(
        default=None,
        description=(
            "Resolved KnowledgeEntity.id when the subject canonical name "
            "matches a known entity. Lets the graph view do an O(1) lookup "
            "instead of name matching at render time."
        ),
    )
    object_entity_id: str | None = Field(
        default=None,
        description=(
            "KnowledgeEntity.id of the object, set when the statement is written "
            "and the object's text is a known name. Null when the object is a "
            "literal or no name matched."
        ),
    )
    predicate_verb: str | None = Field(
        default=None,
        description=(
            "Verb / verb phrase of the SVO triple. Examples: 'served as', "
            "'wrote', 'is located in'. Composed with object_phrase to form "
            "the human-readable claim text."
        ),
    )
    object_phrase: str | None = Field(
        default=None,
        description=(
            "Object phrase of the SVO triple — the rest of the predicate "
            "after the verb. Example: 'the alcalde of Popayán'."
        ),
    )
    # --- SVO-style claim text fields (#730) ---
    # NOT aliases of subject_canonical/predicate_verb/object_phrase, despite
    # what this block used to claim (corrected #4172). These are the
    # NORMALISED/KEY forms; the fields above are the DISPLAY forms. The verb
    # diverges in particular, so a language or rendering fix that touches one
    # pair and not the other will silently half-apply.
    svo_subject: str | None = Field(
        default=None,
        description=(
            "Subject of the SVO triple, as the normalized entity name. Usually "
            "equal to subject_canonical, but written independently by each "
            "extractor — do not assume they agree."
        ),
    )
    svo_verb: str | None = Field(
        default=None,
        description=(
            "SLUG form of the verb — NOT the display verb in predicate_verb. "
            "Most writers store slug_verb(verb) ('entered into' -> "
            "'entered-into'); the citation-stance path stores "
            "canonical_verb(...) instead, which uses underscores ('served_as') "
            "and is None for verbs outside the ~45-verb controlled vocabulary. "
            "So this field holds one of several slug shapes and is a matching "
            "key, never display text. Deduplication tolerates the difference: "
            "the normalizer folds both '-' and '_' to spaces, so all three "
            "forms compare equal (verified #4172)."
        ),
    )
    svo_object: str | None = Field(
        default=None,
        description=(
            "Object of the SVO triple. Complements svo_subject and svo_verb to form "
            "complete structured triples. Populated from extract_all output."
        ),
    )
    # --- English display normalizations (#4494 follow-up) ---
    # A DISPLAY layer only. The verbatim, source-language predicate_verb /
    # object_phrase / text stay the ground truth every gate checks against
    # (svo_quality.claim_rejection requires them on the page; the fuzzy anchor
    # depends on it), so these NEVER participate in grounding, anchoring, or
    # dedup. They exist so a graph/claims/inspector surface can render the
    # statement in English on a non-English corpus. Equal to the verbatim form
    # when the source is already English; null when no English form is
    # available, and the surface then falls back to the verbatim triple.
    predicate_verb_en: str | None = Field(
        default=None,
        description=(
            "English display form of predicate_verb — a faithful translation of "
            "the verbatim source-language verb. Display only; never used for "
            "grounding, provenance, or dedup."
        ),
    )
    object_phrase_en: str | None = Field(
        default=None,
        description="English display form of object_phrase. Display only — see predicate_verb_en.",
    )
    claim_text_en: str | None = Field(
        default=None,
        description=(
            "English display form of `text`, composed from the subject and the "
            "English predicate. Display only; `text` stays the source-language "
            "ground truth."
        ),
    )
    # --- provenance & confidence ---
    entity_ids: list[str] = Field(default_factory=list)
    curation_state: ClaimCurationState = ClaimCurationState.unreviewed
    merged_into_id: str | None = Field(
        default=None,
        description=(
            "Canonical claim this row was merged into. Null for live claims; "
            "set on absorbed duplicates so provenance survives unmerge."
        ),
    )
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    # --- prediction (PyKEEN) ---
    predicted_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    predicted_by: list[str] = Field(default_factory=list)
    prediction: PredictionMetadata | None = None
    # --- provenance: which LLM (+ optional post-processor) produced this ---
    # (#1113) — populated by the extractor write path with the LLM
    # provider/model that proposed the item, plus a "+heuristic-svo"
    # suffix on `model` when our local SVO splitter filled in fields
    # the LLM didn't return. Honest about hybrid pipelines so users
    # can audit per-model claim quality at the inspector layer.
    # Both nullable so legacy claims and human-authored claims survive.
    provider: str | None = Field(
        default=None,
        description=(
            "LLM provider that proposed this claim (e.g. 'openai', "
            "'anthropic', 'apple'). None for human-authored claims and "
            "legacy rows written before #1113."
        ),
    )
    model: str | None = Field(
        default=None,
        description=(
            "Model that produced this claim, optionally suffixed with "
            "'+heuristic-svo' when local SVO synthesis filled in verb/"
            "object the LLM didn't return. Examples: 'gpt-4o-mini', "
            "'apple-intelligence+heuristic-svo'."
        ),
    )
    # --- metadata ---
    language: str | None = None
    metadata: dict = Field(default_factory=dict)
    source_metadata: SourceMetadata | None = Field(
        default=None,
        description="Structured citation and archival metadata for the primary source",
    )
    # =====================================================================
    # #1123 attribution taxonomy — Phase A (claim-level)
    # =====================================================================
    # All nullable / default-safe so legacy claims survive. Populated by
    # the extractor (Phase D); defaults encode "we don't know" rather than
    # a guess. Honest absence > guessed presence.
    #
    # --- speaker / authorship layer ---
    # Claim provenance ≠ document author. A trial record may quote ten
    # witnesses; each witness's statements need their own speaker. The
    # scribe / editor split surfaces bias that a flat author field hides:
    # Maria petitions, the scribe writes (and may insert language), the
    # 19c editor selects + orders the passage into a collection.
    speaker_name: str | None = Field(
        default=None,
        description=(
            "Free-text speaker label as it appears in the source — "
            "'the witness Pedro', 'the petitioner Maria'. May not match "
            "any known entity (use speaker_entity_id when it does)."
        ),
    )
    speaker_entity_id: str | None = Field(
        default=None,
        description=(
            "Resolved KnowledgeEntity.id when speaker_name matches a "
            "known entity — lets the inspector navigate by speaker."
        ),
    )
    subject_of_inquiry_entity_id: str | None = Field(
        default=None,
        description=(
            "When the claim is testimony ABOUT a third party (Pedro "
            "testified about Maria), this names that third party. "
            "Distinct from subject_entity_id (the SVO subject = Pedro)."
        ),
    )
    scribe_name: str | None = Field(
        default=None,
        description=(
            "Who physically wrote the source text. The scribe is often "
            "different from the speaker (Maria petitions; the scribe "
            "writes); their hand may inflect bias or formula."
        ),
    )
    scribe_entity_id: str | None = Field(default=None)
    editor_name: str | None = Field(
        default=None,
        description=(
            "Editor of the curated collection / edition this claim was "
            "extracted from. For uncurated raw documents this is null."
        ),
    )
    editor_entity_id: str | None = Field(default=None)

    # --- quotation / interpretive layer ---
    quotation_kind: QuotationKind | None = Field(
        default=None,
        description=(
            "How literally the claim reproduces the source — verbatim "
            "vs paraphrase changes the warrant strength."
        ),
    )
    provenance_layer: ProvenanceLayer = Field(
        default=ProvenanceLayer.main_text,
        description=(
            "Where on the page the source text lives. Defaults to "
            "main_text; PDF-bbox margin heuristics promote to marginalia "
            "/ footnote / interlinear."
        ),
    )
    source_language: str | None = Field(
        default=None,
        description=(
            "Original language of THIS claim's source text (ISO 639-1). "
            "May differ from the document's primary language when a doc "
            "contains multilingual passages — a 17c Spanish record may "
            "embed a Latin formula. Mirrors `language` for back-compat; "
            "the extractor writes both."
        ),
    )
    translation_chain: list[str] = Field(
        default_factory=list,
        description=(
            "Translation history as 'lang:source' tags, e.g. "
            "['es:original', 'en:apple-translate', 'en:human-edit']. "
            "Empty list means the text is in its original language."
        ),
    )
    audience: str | None = Field(
        default=None,
        description=(
            "Whom the claim was addressed to — 'the Cabildo of Popayán', "
            "'the Audiencia'. Extracted from 'to the X' / 'addressed to "
            "Y' patterns in the source."
        ),
    )
    source_genre: SourceGenre | None = Field(
        default=None,
        description=(
            "Genre of the source passage. Per-passage (not per-doc) — "
            "a 19c compiled collection may reprint petitions alongside "
            "royal decrees and private letters."
        ),
    )

    # --- temporal / spatial scope (extending existing time_*) ---
    claim_recorded_at: str | None = Field(
        default=None,
        description=(
            "When THIS claim's text was recorded, ISO 8601. Distinct "
            "from time_start (when the events happened) and from the "
            "document's date — a 1933 archive copy may reproduce an "
            "1820 letter, so the letter's claim has time_start=1820 "
            "but claim_recorded_at=1820 (the letter's date), while a "
            "scribal annotation on the same page might have "
            "claim_recorded_at=1965."
        ),
    )
    claim_geo: GeoPoint | None = Field(
        default=None,
        description=(
            "Spatial scope of the claim — distinct from entity "
            "locations. 'Pedro left Popayán for Quito' has claim_geo "
            "pinned to the journey path's midpoint, not Pedro's "
            "birthplace."
        ),
    )
    claim_location: str | None = Field(
        default=None,
        description=(
            "Free-text location where this claim's events occurred or are "
            "spatially scoped to. Complements claim_geo for human-readable "
            "place names when exact coordinates are unavailable."
        ),
    )
    place_values: list[EvidentialPlace] = Field(
        default_factory=list,
        description=(
            "Structured spatial evidence values. Supports named sets, "
            "regions, paths, and points with basis/confidence."
        ),
    )
    temporal_context: str | None = Field(
        default=None,
        description=(
            "Contextual notes about the temporal scope beyond the "
            "time_start/time_end range. Example: 'during the rainy season' "
            "or 'following the 1933 decree'. Captures imprecise temporal "
            "modifiers that don't fit ISO 8601."
        ),
    )
    claim_speaker: str | None = Field(
        default=None,
        description=(
            "The speaker or source voice of the claim within the source text. "
            "Distinct from speaker_name (which may be a witness in testimony); "
            "claim_speaker is the direct voice articulating the claim. Example: "
            "'the petitioner' or 'the scribe's annotation'."
        ),
    )

    # --- quality / confidence layer ---
    confidence_source: str | None = Field(
        default=None,
        description=(
            "What produced the `confidence` value: 'measured', 'rule' or 'prior' "
            "(`knowledge._common.CONFIDENCE_SOURCES`), absent when nothing "
            "measured it. A stored row whose source is not one of those reads "
            "as unmeasured (`knowledge._common.stated_confidence`)."
        ),
    )
    attribution_chain: list[AttributionStep] = Field(
        default_factory=list,
        description=(
            "Ordered attribution chain: speaker/asserter, reporter, "
            "recorder/source document, editor, translator, extractor."
        ),
    )
    # --- the statement's shape (#7937): evidence and reading, roles in an event, modality, denial, the date as written ---
    event_id: str | None = Field(
        default=None, description="Joins the statements of one act with more than two participants; None for a plain triple.")
    role: str | None = Field(default=None, description="The project's role key (SEED_EVENT_ROLES, an open list).")
    role_as_written: str | None = Field(
        default=None, description="The role in the source's words; kept alone, with no `role`, when the list lacks it.")
    listed_as_property: bool = Field(
        default=False, description="A person a source lists among goods: never the thing of a transaction or summed with goods.")
    modality: Modality = Modality.stated
    polarity: Polarity = Polarity.affirmed
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    date_as_written: str | None = None
    calendar: DateCalendar | None = None
    status_as_written: list[EvidenceSpan] = Field(default_factory=list)
    amount: Amount | None = None
    proposed_by: str | None = None
    reviewed_by: str | None = None
    review_verdict: ReviewVerdict | None = None
    review_reason: str | None = None
    evidence_changed: bool = Field(
        default=False,
        description="A span's reading was replaced and the words were not found again: the statement waits for a person (#7972).",
    )
    source_supports: list[SourceSupport] = Field(
        default_factory=list,
        description=(
            "Per-source evidential support for this canonical claim, "
            "including source-anchored date/place values."
        ),
    )
    corroboration_count: int = Field(
        default=1,
        description="Number of distinct source documents supporting this claim.",
    )
    mention_count: int = Field(
        default=1,
        description="Number of extracted mentions collapsed into this claim.",
    )
    weighted_corroboration_count: float = Field(
        default=1.0,
        description=(
            "Authority-weighted support count for this claim. "
            "Primary sources contribute 1.0, secondary 0.6, tertiary 0.3."
        ),
    )
    corroborating_source_ids: list[str] = Field(default_factory=list)
    evidential_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    evidential_confidence_source: str | None = Field(
        default=None,
        description="Why the evidential confidence was assigned.",
    )

    # --- predicate canonical vocabulary ---
    # `predicate_verb` is free-text (good for display). `predicate_canonical`
    # is a normalised slug from `kg/_common.py::CANONICAL_VERBS` (added in
    # Phase C). Queries / aggregation use canonical; rendering uses verb.
    predicate_canonical: str | None = Field(
        default=None,
        description=(
            "Normalised predicate from kg/_common.py::CANONICAL_VERBS "
            "(~40-50 verbs across ontological / spatial / temporal / "
            "speech / role / kinship / property / causal / quantitative "
            "categories). Used for queries + SPARQL parity; "
            "predicate_verb is kept free-text for display."
        ),
    )

    # #4869: was "human" -- a default a caller never had to override, so
    # every machine writer that forgot to set `created_by` (both extraction
    # paths did) got a free, false claim of human authorship. "unknown" is
    # honest about a value nobody actually asserted; a legacy row's
    # DISPLAYED provenance is decided by `resolve_claim_provenance_kind`
    # (knowledge/_common.py), never by trusting this default at read time.
    created_by: str = "unknown"
    # #4869 (kg.claim.provenance-kind-is-server-stated): who/what wrote this
    # claim, a closed vocabulary set by the SERVER at write time -- never
    # accepted from a client on any route or action (see
    # `resolve_claim_provenance_kind` for how a legacy row with no value
    # here gets one derived at read time, and where that derivation is
    # applied). Nullable so existing rows need no backfill: `None` means
    # "written before this field existed", not "unknown" the enum value --
    # the two are deliberately distinct so a legacy row is never silently
    # misread as having asserted `unknown` itself.
    provenance_kind: ProvenanceKind | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


    @model_validator(mode="after")
    def _a_person_listed_as_property_has_a_role(self) -> "KnowledgeClaim":
        """The flag is on a role, so there must be one; the chain and the sums read it (`statement_shape.goods_only`)."""
        if self.listed_as_property and not (self.role or self.role_as_written):
            raise ValueError("listed_as_property is a flag on a role: the statement has none")
        return self


class StatementRevision(BaseModel):
    """One change to a statement: the whole earlier shape, who or what changed it, the verdict and the reason (#7972)."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(default_factory=_new_id)
    claim_id: str
    revision_of: str | None = Field(default=None, description="the revision of this statement before this one")
    kind: Literal["extraction", "review", "edit", "merge", "re-extraction", "revert", "reanchor"] = "edit"
    before: dict = Field(description="the statement as it was before the change, whole")
    changed_by: str | None = Field(default=None, description="the person, or the model; none when nobody recorded it")
    changed_by_kind: Literal["model", "person", "process"] | None = None
    model: str | None = None
    prompt_version: str | None = None
    verdict: str | None = None
    reason_code: str | None = None
    reason_text: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class KnowledgeClaimLink(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    claim_id: str
    related_claim_id: str
    relation_type: ClaimRelationType
    link_quality: float = 0.5
    evidence: str | None = None
    metadata: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)

class LibraryItemType(str, Enum):
    """Node kinds that can participate in a general library link."""

    document = "document"
    note = "note"
    entity = "entity"
    claim = "claim"


class LibraryItemLink(BaseModel):
    """General node-to-node link between any two library items.

    Reuses the typed :class:`ClaimRelationType` vocabulary from
    :class:`KnowledgeClaimLink` so KG relations and library links share one
    relation ontology. This is the backend slice of #2590; the canvas-specific
    :class:`SpatialConnection` is intentionally not used here.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    source_id: str
    source_type: LibraryItemType
    target_id: str
    target_type: LibraryItemType
    relation_type: ClaimRelationType
    link_quality: float = 0.5
    evidence: str | None = None
    metadata: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime | None = None


class KnowledgeGraphInclusion(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    scope_type: InclusionScopeType
    target_id: str
    included: bool = True
    reason: str | None = None
    updated_by: str = "human"
    updated_at: datetime = Field(default_factory=utc_now)


class PredictionModelType(str, Enum):
    transe = "transe"
    rotate = "rotate"
    complex = "complex"
    hermite = "hermite"


class PredictionReviewState(str, Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    deferred = "deferred"


class KnowledgePredictionReview(BaseModel):
    """Persisted, library-scoped human review of one predicted edge."""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    run_id: str | None = None
    source_entity_id: str
    relation: str
    target_entity_id: str
    score: float
    rank: int | None = None
    model_id: str | None = None
    model_config_snapshot: dict = Field(default_factory=dict)
    state: PredictionReviewState = PredictionReviewState.pending
    decision_note: str | None = None
    resulting_claim_id: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)


class KnowledgePredictionRun(BaseModel):
    """Stores a PyKEEN model training run and its output predictions.

    Separate from individual claim predictions (which are stored in claim.prediction).
    This tracks which model was trained, on what data, and the resulting predictions.
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    model_type: PredictionModelType
    pykeen_config: dict = Field(default_factory=dict)  # PyKEEN config dict
    trained_at: datetime = Field(default_factory=utc_now)
    # Training set info
    num_entities: int = 0
    num_claims: int = 0
    num_relation_types: int = 0
    # Evaluation metrics
    mrr: float | None = None
    hits_at_10: float | None = None
    hits_at_5: float | None = None
    hits_at_1: float | None = None
    # Model artifact path (if saved to disk)
    model_path: str | None = None
    # Status
    status: str = "trained"  # trained, failed, archived
    metadata: dict = Field(default_factory=dict)


__all__ = [name for name in globals() if not name.startswith("__")]
