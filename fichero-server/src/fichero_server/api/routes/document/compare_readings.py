"""Scoring one reading of a page against another (#5389).

`transcription_accuracy.character_error_rate` (#3905) is the one CER in Fichero, with its definition
and normalisation policies. This route lets any surface reach it: a pass against a pass, a pass
against a run's transcription, either way round. Read-only.

Agreement is not accuracy: with no checked reference, the number says how far two readings differ,
not which is right. So the answer is labelled `agreement` unless the caller names who checked the
reference (`reference_checked_by`), and only then `cer`. A gold text with no attribution is an
anonymous opinion (the same rule `ReferenceTranscription` keeps).
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from fichero_server.api.main import get_library_database
from fichero_server.db import Database
from fichero_server.models import Artifact, Document
from fichero_server.workflows.run_comparison import RunComparisonError
from fichero_server.workflows.transcription_accuracy import (
    DEFAULT_POLICY_NAME,
    POLICIES,
    character_error_rate,
)

router = APIRouter(prefix="/documents")


class ReadingRef(BaseModel):
    """One reading of the page: a pass, or a saved result (artifact)."""

    pass_id: Optional[str] = None
    artifact_id: Optional[str] = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "ReadingRef":
        if bool(self.pass_id) == bool(self.artifact_id):
            raise ValueError("name exactly one of pass_id or artifact_id")
        return self


class CompareReadingsRequest(BaseModel):
    reference: ReadingRef
    hypothesis: ReadingRef
    policies: list[str] = Field(default_factory=lambda: [DEFAULT_POLICY_NAME],
                                description=f"normalisation policies: {', '.join(sorted(POLICIES))}")
    reference_checked_by: Optional[str] = Field(
        default=None, description="who checked the reference; without it the score is agreement, not CER")


class ReadingScore(BaseModel):
    policy: str
    policy_description: str
    distance: int
    reference_chars: int
    hypothesis_chars: int
    rate: float


class CompareReadingsResponse(BaseModel):
    measure: Literal["agreement", "cer"]
    reference_label: str
    hypothesis_label: str
    definition: str
    scores: list[ReadingScore]


def _reading(db: Database, document_id: str, ref: ReadingRef) -> tuple[str, str]:
    """(text, label) of one reading; 404 when it is not this page's."""
    if ref.pass_id:
        from fichero_server.api.routes.document.segment_readings import document_text
        from fichero_server.models import SegmentPass

        p = db.get(SegmentPass, ref.pass_id)
        if p is None or p.document_id != document_id:
            raise HTTPException(status_code=404, detail=f"pass {ref.pass_id} is not on this page")
        label = " / ".join(x for x in (p.name, p.provider, p.model) if x)
        return document_text(db, document_id, pass_id=p.id).text, f"pass: {label}"
    a = db.get(Artifact, ref.artifact_id)
    if a is None or a.document_id != document_id:
        raise HTTPException(status_code=404, detail=f"result {ref.artifact_id} is not on this page")
    return a.content or "", f"result: {' / '.join(x for x in (a.artifact_type, a.provider, a.model) if x)}"


@router.post("/{document_id}/readings/compare", response_model=CompareReadingsResponse)
async def compare_readings(
    document_id: str,
    request: CompareReadingsRequest,
    db: Database = Depends(get_library_database),
) -> CompareReadingsResponse:
    """How far one reading of this page is from another, by Fichero's CER definition, under each
    normalisation policy asked for. Labelled `agreement` unless `reference_checked_by` names who
    checked the reference. Refuses (422) rather than returning a number it cannot stand behind:
    an empty reference, an unknown policy, a text too long for an exact score."""
    if db.get(Document, document_id) is None:
        raise HTTPException(status_code=404, detail=f"document {document_id} not found")
    ref_text, ref_label = _reading(db, document_id, request.reference)
    hyp_text, hyp_label = _reading(db, document_id, request.hypothesis)
    try:
        scores = [character_error_rate(ref_text, hyp_text, policy=p) for p in request.policies]
    except RunComparisonError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    checked = bool(request.reference_checked_by and request.reference_checked_by.strip())
    if not checked:  # no reading is checked: the figure is the readers' agreement, 1 - d / L, never an error rate
        return CompareReadingsResponse(
            measure="agreement", reference_label=ref_label, hypothesis_label=hyp_label, definition=AGREEMENT_DEFINITION,
            scores=[ReadingScore(policy=x.policy, policy_description=x.policy_description, distance=x.distance,
                                 reference_chars=x.reference_chars, hypothesis_chars=x.hypothesis_chars,
                                 rate=1.0 - x.distance / max(x.reference_chars, x.hypothesis_chars, 1)) for x in scores])
    return CompareReadingsResponse(
        measure="cer" if checked else "agreement",
        reference_label=ref_label + (f" (checked by {request.reference_checked_by.strip()})" if checked else ""),
        hypothesis_label=hyp_label,
        definition=scores[0].definition,
        scores=[ReadingScore(policy=s.policy, policy_description=s.policy_description, distance=s.distance,
                             reference_chars=s.reference_chars, hypothesis_chars=s.hypothesis_chars, rate=s.cer)
                for s in scores],
    )


# =============================================================================
# Where the readers disagree (#5665): the same comparison, from two readings to N, line by line, word by word.
# `source.disagree.route`, `.normalised-first`, `.medoid-aligned`, `.agreement-not-accuracy` in
# docs/contributor_manual/specs/source/readings-and-apparatus.md.
# =============================================================================

#: The convention readers are compared at (`source.disagree.normalised-first`).
DISAGREEMENT_POLICY = "catmus-as-written"
#: What the agreement figure is (`source.disagree.agreement-is-character-similarity-defined-once-and-never-accuracy`): never accuracy.
AGREEMENT_DEFINITION = ("Agreement between the readers: 1 - d / L, where d is the edit distance between two readers' lines and L the longer of "
                        "the two, in characters. A line's is the mean over its readers; the page's weights each line by its length. "
                        "Case and punctuation count; u/v and i/j are one letter; abbreviations as written; diacritics compared as marks. "
                        "No reading is checked, so it is not accuracy.")
#: A reading made from a line's own words, not a reader's reading of the line.
_DERIVED_TOOLS = frozenset({"line-from-its-words"})
#: The levels a reading as written may carry: unset (a reader that says nothing reads as written) or as written.
_AS_WRITTEN_LEVELS = frozenset({None, "", "as_written", "as-written"})


class DisagreementReader(BaseModel):
    id: str = Field(description="stable for the page: the reader and its run")
    label: str = Field(description="in words: the model, and which run when one model was sampled several times")


class DisagreementVariant(BaseModel):
    text: str = Field(description="an aligned word, normalised; \"\" where a reader gave nothing there")
    readers: list[str] = Field(description="the ids of the readers that gave it")


class DisagreementWord(BaseModel):
    text: str
    char_start: int = Field(description="index into the line's `text`")
    char_end: int
    bbox: Optional[list[float]] = Field(default=None, description=(
        "[x, y, width, height] in the page image's pixels when the reference reading places the word; else null"))
    agreement: float = Field(description="the share of the line's readers whose aligned word is exactly this (0-1)")
    variants: list[DisagreementVariant] = Field(description="every distinct aligned word, most readers first")


class ReaderSimilarity(BaseModel):
    reader: str
    distance: int = Field(description="Levenshtein distance between this reader's normalised line and the reference's")
    length: int = Field(description="the longer of the two lines, in normalised characters")
    agreement: float = Field(description="1 - distance / length (0-1); the reference itself is not listed")


class AbsentReader(BaseModel):
    reader: str = Field(description="the id of a compared reader with NO reading of this line")
    why: str = Field(description="in words, from the writer's record: read the page and not this line, read another pass's lines, left this line out, or no reading")


class AgainstCorrected(BaseModel):
    reader: str
    error_rate: float = Field(description="the character error rate of the reader's line against the corrected text, under the same convention")
    reference_chars: int


class OutOfRangeReading(BaseModel):
    """One reader's out-of-range characters on a line (#8598): the kinds `script_sanity` found in its reading."""

    reader: str
    kinds: list[str]


class DisagreementLine(BaseModel):
    segment_id: str
    reference_reader: str = Field(description="the medoid reading's reader id")
    text: str = Field(description="the reference reading, normalised")
    agreement: float = Field(description="character similarity between the readers: the mean over the readers other than the reference of 1 - d / L")
    similarity: list[ReaderSimilarity] = Field(default_factory=list, description="each other reader's figures: what the definition line shows")
    absent: list[AbsentReader] = Field(default_factory=list, description="every compared reader with no reading of this line, and why; not counted in `agreement`")
    against_corrected: list[AgainstCorrected] = Field(default_factory=list, description="where a person's correction of this line exists: each reader's error rate against it; empty otherwise")
    out_of_range: list[OutOfRangeReading] = Field(default_factory=list, description="each reader whose reading of this line has characters outside the document's allowed set (`script_sanity`), with the kinds")
    routed_to_review: bool = Field(default=False, description="the line goes to the reviewer with the disagreements: a reader wrote an out-of-range character in it")
    words: list[DisagreementWord]


class AgainstCorrectedPage(BaseModel):
    error_rate: float = Field(description="the length-weighted mean of the readers' error rates over the lines that have a corrected text")
    lines: int = Field(description="the lines that have a corrected text")
    of_lines: int = Field(description="the lines compared")


class NotCompared(BaseModel):
    """A line that was not compared, and why (fewer than two stored readings of it)."""

    segment_id: str
    why: str


class DisagreementResponse(BaseModel):
    """Where a page's readers disagree: agreement between readers, never accuracy (no reading is checked)."""

    page_id: str
    readers: list[DisagreementReader]
    not_compared: list[NotCompared] = Field(default_factory=list, description="the lines with fewer than two stored readings, with the reason")
    page_agreement: Optional[float] = Field(description="the length-weighted mean of the lines' agreement (each line weighted by its reference's normalised length); null with no lines")
    definition: str = Field(default="", description="what the agreement is, in words, for the app to print")
    against_corrected: Optional[AgainstCorrectedPage] = Field(default=None, description="a separate figure, only where a person's correction exists")
    normalised_as: str = Field(description="the convention the readings were compared at")
    image_width: Optional[int] = Field(default=None, description="pixel width of the image the bboxes are in")
    image_height: Optional[int] = Field(default=None, description="pixel height of the image the bboxes are in")
    lines: list[DisagreementLine]


def _align(ref: str, hyp: str) -> list[tuple[Optional[int], Optional[int]]]:
    """One least-cost character alignment of `hyp` to `ref` (Levenshtein, unit costs): each step is
    (ref index, hyp index), None for an insertion or a deletion. Lines are short: an exact table."""
    n, m = len(ref), len(hyp)
    cost = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        cost[i][0] = i
    for j in range(m + 1):
        cost[0][j] = j
    for i in range(1, n + 1):
        row, above = cost[i], cost[i - 1]
        for j in range(1, m + 1):
            row[j] = min(above[j - 1] + (ref[i - 1] != hyp[j - 1]), above[j] + 1, row[j - 1] + 1)
    steps: list[tuple[Optional[int], Optional[int]]] = []
    i, j = n, m
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            steps.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i and cost[i][j] == cost[i - 1][j] + 1:
            steps.append((i - 1, None))
            i -= 1
        else:
            steps.append((None, j - 1))
            j -= 1
    steps.reverse()
    return steps


def _words(text: str) -> list[tuple[int, int]]:
    import re

    return [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]


def aligned_words(ref: str, hyp: str, spans: list[tuple[int, int]]) -> list[str]:
    """The hypothesis's word against each reference word (`spans`), read off the character alignment: the
    hypothesis characters aligned to the word's characters, and those inserted inside it. "" where nothing
    aligned (the reader left the word out)."""
    word_of: list[Optional[int]] = [None] * len(ref)
    for index, (start, end) in enumerate(spans):
        for k in range(start, end):
            word_of[k] = index
    buckets: list[list[str]] = [[] for _ in spans]
    steps = _align(ref, hyp)
    last_ref: Optional[int] = None
    for position, (r, h) in enumerate(steps):
        if r is not None:
            last_ref = r
            if h is not None and word_of[r] is not None:
                buckets[word_of[r]].append(hyp[h])
            continue
        ch = hyp[h]
        before = word_of[last_ref] if last_ref is not None else None
        after = next((word_of[r2] for r2, _h in steps[position + 1:] if r2 is not None), None)
        if before is not None and before == after:
            buckets[before].append(ch)  # inside a word: a space here splits it, and it then differs
        elif not ch.isspace() and before is not None:
            buckets[before].append(ch)
        elif not ch.isspace() and after is not None:
            buckets[after].append(ch)
    return ["".join(b).strip() for b in buckets]


def medoid(texts: list[str]) -> int:
    """The index of the reading with the least summed edit distance to the others (the first, on a tie)."""
    from fichero_server.llm.multilingual import levenshtein_distance

    sums = [sum(levenshtein_distance(a, b) for b in texts) for a in texts]
    return sums.index(min(sums))


def line_disagreement(readings: list[tuple[str, str]]) -> Optional[dict]:
    """One line's disagreement from its readings, each (reader id, normalised text), in reader order: the medoid
    the reference, each word's agreement and variants. None for fewer than two readings or no words."""
    if len(readings) < 2:
        return None
    texts = [t for _r, t in readings]
    ref_index = medoid(texts)
    ref_reader, ref = readings[ref_index]
    spans = _words(ref)
    if not spans:
        return None
    per_reader = {reader: (aligned_words(ref, text, spans) if i != ref_index else [ref[s:e] for s, e in spans])
                  for i, (reader, text) in enumerate(readings)}
    words = []
    for k, (start, end) in enumerate(spans):
        word = ref[start:end]
        variants: dict[str, list[str]] = {}
        for reader, _text in readings:
            variants.setdefault(per_reader[reader][k], []).append(reader)
        ordered = sorted(variants.items(), key=lambda kv: -len(kv[1]))  # stable: the first given first on a tie
        words.append({"text": word, "char_start": start, "char_end": end,
                      "agreement": len(variants.get(word, [])) / len(readings),
                      "variants": [{"text": t, "readers": r} for t, r in ordered]})
    from fichero_server.llm.multilingual import levenshtein_distance

    similarity = []
    for i, (reader, text) in enumerate(readings):
        if i == ref_index:
            continue
        distance = levenshtein_distance(ref, text)
        length = max(len(ref), len(text))
        similarity.append({"reader": reader, "distance": distance, "length": length,
                           "agreement": 1.0 - distance / length if length else 1.0})
    return {"reference_reader": ref_reader, "text": ref, "words": words, "similarity": similarity,
            "agreement": sum(x["agreement"] for x in similarity) / len(similarity)}


def _reader_of(row, artifacts: dict) -> tuple[str, str]:
    """(model, run) a reading was made by: its page artifact's model, else what the row says; the run it was made
    under, else its artifact (one reading set per artifact)."""
    artifact = artifacts.get(row.derived_from_artifact_id) if row.derived_from_artifact_id else None
    model = (getattr(artifact, "model", None) or row.producer_model or getattr(artifact, "provider", None)
             or row.producer_tool or "a reader")
    run = row.producer_run_id or row.derived_from_artifact_id or row.id
    return str(model), str(run)


def _model_label(model: str) -> str:
    try:
        from fichero_server.llm.mlx_model_store import get_mlx_model_store

        store = get_mlx_model_store()
        model_id = store.canonical_id(model.removeprefix("omlx/"))
        if model_id is not None:
            return store.spec(model_id).display_name
    except Exception:  # noqa: BLE001 -- a name is never worth failing the comparison for
        pass
    return model


def _image_size(db: Database, document: Document) -> tuple[Optional[int], Optional[int]]:
    """The page image's pixel size: as the page records it, else read from its image file; (None, None) unknown."""
    metadata = document.metadata or {}
    w, h = metadata.get("width"), metadata.get("height")
    if isinstance(w, (int, float)) and isinstance(h, (int, float)) and w > 0 and h > 0:
        return int(w), int(h)
    if not document.path:
        return None, None
    from pathlib import Path

    path = Path(document.path)
    if not path.is_absolute():
        path = Path(db.path).parent / path
    try:
        from PIL import Image

        with Image.open(path) as image:
            return int(image.width), int(image.height)
    except Exception:  # noqa: BLE001 -- not an image, or not here: the size is unknown, never guessed
        return None, None


def _placed_words(by_segment: dict, words: list, count: int, width: Optional[int],
                  height: Optional[int]) -> Optional[list[list[float]]]:
    """Each reference word's box in pixels, where the reference reader read the line's word segments one for one
    (as many words read as the reference has); else None: a word the reading does not place has no box."""
    if not width or not height or not count:
        return None
    read = sorted((w for w in words if w.id in by_segment), key=lambda w: (w.bbox_y, w.bbox_x))
    if len(read) != count:
        return None
    return [[w.bbox_x * width, w.bbox_y * height, w.bbox_w * width, w.bbox_h * height] for w in read]


def _script_marked(row: Any, artifacts: dict[str, Any]) -> bool:
    """True when the artifact a reading came from carries the wrong_script mark (#8430)."""
    from fichero_server.llm.read_guard import read_flag_of  # on first use: off the app import (#7225)
    from fichero_server.llm.script_guard import WRONG_SCRIPT_MARK  # on first use: off the app import (#7225)
    artifact = artifacts.get(row.derived_from_artifact_id)
    flag = read_flag_of(artifact) if artifact is not None else None
    return flag is not None and flag.get("kind") == WRONG_SCRIPT_MARK


def page_disagreement(db: Database, page_id: str) -> DisagreementResponse:
    """`GET /api/documents/{page_id}/disagreement`'s answer (`source.disagree.route`). LookupError: no such page."""
    from fichero_server.api.routes.document.segment_readings import is_unconverted_pass, ordered_lines, working_pass
    from fichero_server.models import ContentRepresentation
    from fichero_server.models.segments import Segment
    from fichero_server.workflows.transcription_accuracy import normalize

    document = db.get(Document, page_id)
    if document is None:
        raise LookupError(f"document {page_id} not found")
    policy = POLICIES[DISAGREEMENT_POLICY]
    width, height = _image_size(db, document)
    empty = DisagreementResponse(page_id=page_id, readers=[], page_agreement=None, normalised_as=policy.name,
                                 image_width=width, image_height=height, lines=[])
    answer = working_pass(db, page_id)
    if answer.pass_id is None or is_unconverted_pass(answer.pass_id):
        return empty
    lines = ordered_lines(db, answer.pass_id)
    line_ids = {line.id for line in lines}
    words_of: dict[str, list[Segment]] = {}
    for row in db.query(Segment, pass_id=answer.pass_id):
        if row.kind == "word" and row.deleted_at is None and row.parent_segment_id in line_ids:
            words_of.setdefault(row.parent_segment_id, []).append(row)
    # A person's reading is a correction, not a reader: it is not compared (it settles the disagreement).
    rows = [r for r in db.query(ContentRepresentation, document_id=page_id)
            if r.kind == "transcription" and r.level in _AS_WRITTEN_LEVELS and r.segment_id
            and r.producer_tool not in _DERIVED_TOOLS
            and getattr(r.provenance_kind, "value", r.provenance_kind) != "human"]
    every_row = list(db.query(ContentRepresentation, document_id=page_id))
    page_rows = [r for r in every_row if r.kind == "transcription" and not r.segment_id and r.level in _AS_WRITTEN_LEVELS
                 and r.producer_tool not in _DERIVED_TOOLS and getattr(r.provenance_kind, "value", r.provenance_kind) != "human"]
    artifact_ids = sorted({r.derived_from_artifact_id for r in [*rows, *page_rows] if r.derived_from_artifact_id})
    artifacts = {a.id: a for a in db.query_in(Artifact, "id", artifact_ids)} if artifact_ids else {}
    # A reading marked wrong_script (#8430) is shown for review; it is not one of the readers agreeing or differing.
    rows = [r for r in rows if not _script_marked(r, artifacts)]
    page_rows = [r for r in page_rows if not _script_marked(r, artifacts)]
    # Each reader (a model and its run) in the order first met, with its newest reading of each segment.
    readers: dict[tuple[str, str], str] = {}
    newest: dict[tuple[str, str], dict[str, Any]] = {}
    for row in sorted(rows, key=lambda r: (r.created_at, r.id)):
        key = _reader_of(row, artifacts)
        readers.setdefault(key, f"{key[0]}#{key[1]}")
        newest.setdefault(key, {})[row.segment_id] = row
    on_lines = [key for key in readers if line_ids & set(newest[key])]
    # Readers that read the page and no line of it (their text is tied to nothing): compared nowhere, but never missing from the list.
    page_only: dict[tuple[str, str], str] = {}
    for row in sorted(page_rows, key=lambda r: (r.created_at, r.id)):
        key = _reader_of(row, artifacts)
        if key not in readers:
            page_only.setdefault(key, f"{key[0]}#{key[1]}")
    # A person's correction of a line is the corrected text the readers are measured against (never one of the readers).
    corrected: dict[str, str] = {}
    for row in sorted(every_row, key=lambda r: (r.created_at, r.id)):
        if (row.kind == "transcription" and row.segment_id in line_ids and row.level in _AS_WRITTEN_LEVELS
                and getattr(row.provenance_kind, "value", row.provenance_kind) == "human" and (row.content or "").strip()):
            corrected[row.segment_id] = row.content
    runs_of: dict[str, list[str]] = {}
    every_key = [*on_lines, *page_only]
    for model, run in every_key:
        runs_of.setdefault(model, []).append(run)
    labels = {key: _model_label(key[0]) + (f", run {runs_of[key[0]].index(key[1]) + 1}"
                                           if len(runs_of[key[0]]) > 1 else "") for key in every_key}
    ids = {**readers, **page_only}
    listed = [DisagreementReader(id=ids[k], label=labels[k]) for k in every_key]
    if len(on_lines) < 2:
        return empty.model_copy(update={"readers": listed})
    from fichero_server.recipes import script_sanity as ss
    from fichero_server.recipes.script_sanity_step import scripts_for

    every_text = [row.content for key in on_lines for row in newest[key].values() if row.content]
    page_scripts = scripts_for(db, every_text)
    out_lines: list[DisagreementLine] = []
    not_compared: list[NotCompared] = []
    weighted: list[tuple[float, int]] = []
    error_weighted: list[tuple[float, int]] = []
    for line in lines:
        given = [(readers[key], normalize(newest[key][line.id].content, policy))
                 for key in on_lines if line.id in newest[key]]
        if len(given) < 2:
            not_compared.append(NotCompared(segment_id=line.id, why=(
                "one reading of this line: nothing to compare" if given else "no reading of this line: nothing to compare")))
            continue
        found = line_disagreement(given)
        if found is None:
            continue
        reason = str((line.metadata or {}).get("unread_reason") or "")
        absent = [AbsentReader(reader=ids[k], why=(
            "read the page, not tied to this line" if k in page_only else
            f"left this line out: {reason}" if reason else "no reading of this line"))
            for k in every_key if k not in on_lines or line.id not in newest[k]]
        against: list[AgainstCorrected] = []
        if line.id in corrected:
            for reader, text in given:
                try:
                    score = character_error_rate(corrected[line.id], text, policy=policy)
                except RunComparisonError:
                    continue  # an empty corrected text has no denominator: no figure, not a zero
                against.append(AgainstCorrected(reader=reader, error_rate=score.cer, reference_chars=score.reference_chars))
                error_weighted.append((score.cer, score.reference_chars))
        ref_key = next(k for k in on_lines if readers[k] == found["reference_reader"])
        placed = _placed_words(newest[ref_key], words_of.get(line.id) or [], len(found["words"]), width, height)
        words = [DisagreementWord(**w, bbox=placed[i] if placed else None) for i, w in enumerate(found["words"])]
        out_of_range = [OutOfRangeReading(reader=readers[key], kinds=sorted({f.kind for f in flags}))
                        for key in on_lines if line.id in newest[key]
                        if (flags := ss.check_line(newest[key][line.id].content or "", page_scripts))]
        weighted.append((found["agreement"], len(found["text"])))
        out_lines.append(DisagreementLine(
            segment_id=line.id, reference_reader=found["reference_reader"], text=found["text"], agreement=found["agreement"],
            similarity=[ReaderSimilarity(**x) for x in found["similarity"]], absent=absent, against_corrected=against,
            out_of_range=out_of_range, routed_to_review=bool(out_of_range), words=words))
    total = sum(w for _a, w in weighted)
    error_total = sum(w for _e, w in error_weighted)
    return DisagreementResponse(
        page_id=page_id, readers=listed, normalised_as=policy.name, image_width=width, image_height=height,
        not_compared=not_compared,
        page_agreement=(sum(a * w for a, w in weighted) / total) if total else None, definition=AGREEMENT_DEFINITION,
        against_corrected=(AgainstCorrectedPage(error_rate=sum(e * w for e, w in error_weighted) / error_total,
                                                lines=sum(1 for ln in out_lines if ln.against_corrected), of_lines=len(out_lines))
                           if error_total else None),
        lines=out_lines)


@router.get("/{page_id}/disagreement", response_model=DisagreementResponse)
async def get_page_disagreement(page_id: str, db: Database = Depends(get_library_database)) -> DisagreementResponse:
    """Where this page's readers disagree, line by line and word by word (`source.disagree.route`, #5665). Every
    reading of a line (each reader, or each sampled run of one) is brought to the line as written (CATMuS); per
    line the medoid reading is the reference, each other reading is aligned to it character by character, and
    each word scores the share of readers that gave exactly it. Agreement, never accuracy. With fewer than two
    readings, 200 with `lines` empty and `page_agreement` null; an unknown page is 404. Read-only."""
    try:
        return page_disagreement(db, page_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# =============================================================================
# Compare readers (#5900): one answer for choosing between readers of the same lines. ONE builder
# (`compare_lines`) and ONE route; a page's own readings and a stage Try's candidates feed the same builder
# (`source.compare.readers-answer`, `source.compare.try-candidates-same-shape`).
# =============================================================================

#: The id of the reader that stands for what a person typed (a correction): one reader on the page, whoever typed it.
PERSON_READER = "person"


class CompareMeasure(BaseModel):
    """What a candidate measured on the person's pages, for the column head (`wide.compare.price-and-time-per-candidate`).
    Each figure is null where it was not measured, and `not_measured` then says why; nothing is guessed."""

    cer: Optional[float] = Field(default=None, description="character error rate on the checked lines of the sample")
    seconds: Optional[float] = Field(default=None, description="seconds the candidate took on the sample pages")
    cost_usd: Optional[float] = Field(default=None, description="its cost on the sample pages; 0 on this Mac")
    cost_basis: Optional[str] = Field(default=None, description="what the cost figure is: measured, an estimate or an upper bound")
    local: bool = Field(default=False, description="it runs on this Mac, free")
    not_measured: Optional[str] = Field(default=None, description="why a figure is missing, in words")
    seconds_per_page: Optional[float] = Field(default=None, description="the sample's seconds divided by its pages")
    pages_per_hour: Optional[float] = Field(default=None, description="pages an hour at the sample's rate")
    project_pages: Optional[int] = Field(default=None, description="the pages the whole project would run over")
    project_cost_usd: Optional[float] = Field(default=None, description="the sample's cost per page times the project's pages")
    project_hours: Optional[float] = Field(default=None, description="the project's pages at the sample's rate, in hours")
    project_basis: Optional[str] = Field(default=None, description="how the whole-project figures were worked out, in words")


class OutOfRangeRate(BaseModel):
    """A reader's out-of-range characters over its lines (#8598), from `script_sanity`: the share of its characters flagged,
    the flags by kind and the foreign scripts behind them."""

    rate: float
    counts: dict[str, int] = Field(default_factory=dict)
    by_script: dict[str, int] = Field(default_factory=dict)


class CompareReader(BaseModel):
    id: str
    label: str
    kind: Literal["reader", "person", "candidate"]
    out_of_range: Optional[OutOfRangeRate] = Field(default=None, description="the reader's out-of-range rate on this page's lines; null in a Try")
    measure: Optional[CompareMeasure] = Field(default=None, description="a Try candidate's figures; null for a page's own readers")


class CompareFrame(BaseModel):
    """The one image every candidate is drawn on: the page's current image (`media/current_image.py`), so A and B never
    differ by a crop or a turn (`wide.compare.same-page-same-crop`)."""

    read_from: Literal["original", "edited", "rendition"]
    image_width: Optional[int] = None
    image_height: Optional[int] = None
    followed: bool = Field(description="the lines' place on this image is known (`frame_bbox` is set); false: they are drawn on the photograph")
    note: str = Field(description="in words: which image this is, or why the photograph is used")


class CompareReading(BaseModel):
    reader_id: str
    text: str = Field(description="the reader's own text, AS WRITTEN: what a pick keeps")
    representation_id: Optional[str] = Field(default=None, description=(
        "the reading's id, what `reading.choose` takes; null in a Try (its pages are copies: there is no pick)"))


class CompareWord(BaseModel):
    text: str
    char_start: int
    char_end: int
    agreement: float
    variants: list[DisagreementVariant]


class CompareLine(BaseModel):
    segment_id: Optional[str] = Field(default=None, description="null in a Try (its lines are copies)")
    order: int
    bbox: Optional[list[float]] = Field(default=None, description="[x, y, width, height] in the page image's pixels")
    frame_bbox: Optional[list[float]] = Field(default=None, description=(
        "the same box carried onto the page's current image (`frame`), in its pixels; null when the frame cannot be followed"))
    picture: Optional[str] = Field(default=None, description=(
        "a storage reference to the line's cut (`GET /api/segments/{id}/picture`), never a local path"))
    readings: list[CompareReading]
    agreement: Optional[float] = Field(default=None, description="null with fewer than two readings or no words")
    differs: bool = Field(description="the readers' texts are not all the same once normalised; false with one reading")
    words: list[CompareWord]
    counting_reader_id: Optional[str] = Field(default=None, description="the reader whose reading counts now")
    picked_by_person: bool = Field(description="a person typed or chose the reading that counts")


class PageReaderScore(BaseModel):
    reader_id: str
    cer: float = Field(description="character error rate of the reader's page text against the imported page text")
    wer: Optional[float] = Field(default=None, description="word error rate, same texts")


class PageScore(BaseModel):
    """Readers scored against ground truth that is page text, not checked lines (#8594): the reading's lines joined in
    reading order against the imported transcription's text, both normalised (Unicode NFC, whitespace)."""

    level: Literal["page-level"] = "page-level"
    ground_truth_pass_id: str
    policy: str
    readers: list[PageReaderScore]


class CompareReadersResponse(BaseModel):
    """What several readers made of the same lines, for choosing between them. Agreement, never accuracy."""

    page_id: str
    readers: list[CompareReader]
    image_width: Optional[int] = None
    image_height: Optional[int] = None
    frame: Optional[CompareFrame] = Field(default=None, description="the image the boxes are drawn on (null: the page has no image here)")
    lines: list[CompareLine]
    page_score: Optional[PageScore] = Field(default=None, description=(
        "each reader scored against the page's imported page text, labelled page-level; null with no imported text"))


def page_level_score(db: Database, page_id: str, working_pass_id: str, raw: list[dict[str, Any]]) -> Optional[PageScore]:
    """Each reader's page text against the page text of the newest imported transcription pass (#8594), or None."""
    from fichero_server.api.routes.document.segment_readings import ordered_lines
    from fichero_server.models import ContentRepresentation
    from fichero_server.models.segments import SegmentPass, made_by_a_person
    from fichero_server.recipes.bakeoff import TRANSCRIPTION_FORMATS
    from fichero_server.workflows.transcription_accuracy import (
        DEFAULT_POLICY_NAME, character_error_rate, normalize, resolve_policy, word_error_rate)

    imported = [p for p in db.query(SegmentPass, document_id=page_id)
                if p.id != working_pass_id and p.import_format in TRANSCRIPTION_FORMATS and not made_by_a_person(p)
                and getattr(p, "deleted_at", None) is None]
    if not imported:
        return None
    chosen = max(imported, key=lambda p: p.created_at)
    lines = ordered_lines(db, chosen.id)
    ids = {line.id for line in lines}
    newest: dict[str, str] = {}
    for row in sorted(db.query(ContentRepresentation, document_id=page_id), key=lambda r: (r.created_at, r.id)):
        if (row.kind == "transcription" and row.segment_id in ids and row.retracted_at is None
                and row.level in _AS_WRITTEN_LEVELS):
            newest[row.segment_id] = row.content or ""
    truth = "\n".join(newest[line.id] for line in lines if line.id in newest)
    policy = resolve_policy(DEFAULT_POLICY_NAME)
    if not normalize(truth, policy):
        return None
    texts: dict[str, list[str]] = {}
    for line in raw:
        for reader, text, _rep in line["readings"]:
            texts.setdefault(reader, []).append(text)
    scored = []
    for reader, parts in texts.items():
        hypothesis = "\n".join(parts)
        wer = word_error_rate(truth, hypothesis, policy=policy)
        scored.append(PageReaderScore(reader_id=reader, cer=character_error_rate(truth, hypothesis, policy=policy).cer,
                                      wer=wer))
    return PageScore(ground_truth_pass_id=chosen.id, policy=policy.name, readers=scored) if scored else None


def frame_of(db: Database, document: Document, width: Optional[int], height: Optional[int]) -> tuple[Optional[CompareFrame], Any]:
    """The page's current image as the frame every candidate is drawn on, and a function that carries a pixel box of the
    photograph (`width` by `height`) onto it (None where the frame cannot be followed)."""
    from pathlib import Path

    from fichero_server.media.current_image import ORIGINAL, current_page_image, _size_of

    try:
        current = current_page_image(db, document)
    except Exception:  # noqa: BLE001 -- an unreadable image: no frame, said by its absence, never guessed
        current = None
    if current is None:
        return None, lambda box: None
    if current.frame_unknown:
        return (CompareFrame(read_from=current.kind, image_width=width, image_height=height, followed=False,
                             note="the edits' place on the page is not known: drawn on the photograph"),
                lambda box: None)
    try:
        size = _size_of(Path(current.path)) if current.kind != ORIGINAL else (float(width or 0) or None, float(height or 0) or None)
    except Exception:  # noqa: BLE001
        size = (None, None)
    frame = CompareFrame(read_from=current.kind, image_width=int(size[0]) if size[0] else None,
                         image_height=int(size[1]) if size[1] else None, followed=True, note=current.why)

    def carry(box: Optional[list[float]]) -> Optional[list[float]]:
        if box is None or not width or not height or not size[0] or not size[1]:
            return None
        if current.to_image is None:
            return [round(v, 2) for v in box]
        moved = current.to_image.carry_rect([box[0] / width, box[1] / height, box[2] / width, box[3] / height])
        return [round(moved[0] * size[0], 2), round(moved[1] * size[1], 2), round(moved[2] * size[0], 2), round(moved[3] * size[1], 2)]

    return frame, carry


def candidate_measure(column: dict[str, Any], *, sample_pages: int = 0, project_pages: int | None = None) -> CompareMeasure:
    """A Try column's figures for the head of its compare column: the error rate on the checked lines, the seconds, what it cost
    on the sample pages with its basis; a figure it does not have says why (`wide.compare.price-and-time-per-candidate`)."""
    cost = column.get("cost_usd") or {}
    value = cost.get("value")
    missing = [name for name, got in (("error rate", column.get("cer")), ("time", column.get("seconds"))) if got is None]
    why = column.get("why") or (f"not measured: {' and '.join(missing)} (no checked lines to compare with, or not run to the end)"
                                if missing else None)
    seconds = column.get("seconds")
    cost_usd = value if isinstance(value, (int, float)) else None
    scaled: dict[str, Any] = {}
    if seconds is not None and sample_pages > 0 and project_pages:
        per_page = seconds / sample_pages
        scaled = {"seconds_per_page": round(per_page, 2), "project_pages": project_pages,
                  "pages_per_hour": round(3600 / per_page, 1) if per_page > 0 else None,
                  "project_hours": round(per_page * project_pages / 3600, 2),
                  "project_basis": f"scaled from the {sample_pages} sample pages to the project's {project_pages}",
                  **({"project_cost_usd": round(cost_usd / sample_pages * project_pages, 2)} if cost_usd is not None else {})}
    return CompareMeasure(cer=column.get("cer"), seconds=seconds, cost_usd=cost_usd, cost_basis=cost.get("basis"),
                          local=bool(column.get("local")), not_measured=why, **scaled)


def compare_lines(raw: list[dict[str, Any]]) -> list[CompareLine]:
    """THE builder. Each `raw` line: `order`, `segment_id`, `bbox`, `picture`, `readings` [(reader id, text as written,
    representation id or None)], `counting_reader_id`, `picked_by_person`. Agreement and words are worked out on the
    normalised text (`source.disagree.normalised-first`); what is shown and what a pick keeps is as written."""
    from fichero_server.workflows.transcription_accuracy import normalize

    policy = POLICIES[DISAGREEMENT_POLICY]
    out: list[CompareLine] = []
    for line in raw:
        readings = line["readings"]
        normalised = [(reader, normalize(text, policy)) for reader, text, _rep in readings]
        found = line_disagreement(normalised)
        differs = len(readings) >= 2 and len({text for _reader, text in normalised}) > 1
        out.append(CompareLine(
            segment_id=line.get("segment_id"), order=line["order"], bbox=line.get("bbox"), picture=line.get("picture"),
            readings=[CompareReading(reader_id=r, text=t, representation_id=rep) for r, t, rep in readings],
            agreement=found["agreement"] if found else None, differs=differs,
            words=[CompareWord(**{k: w[k] for k in ("text", "char_start", "char_end", "agreement")},
                               variants=[DisagreementVariant(**v) for v in w["variants"]]) for w in (found or {}).get("words", [])],
            counting_reader_id=line.get("counting_reader_id"), picked_by_person=bool(line.get("picked_by_person"))))
    return out


def _narrow(raw: list[dict[str, Any]], readers: list[CompareReader], only: set[str] | None,
            only_differing: bool) -> tuple[list[dict[str, Any]], list[CompareReader]]:
    """`?readers=` keeps the named readers (agreement is then among them); lines left with no reading are dropped."""
    if only:
        readers = [r for r in readers if r.id in only]
        raw = [{**line, "readings": [x for x in line["readings"] if x[0] in only]} for line in raw]
        raw = [line for line in raw if line["readings"]]
    return raw, readers


def page_compare(db: Database, page_id: str, *, only: set[str] | None = None,
                 only_differing: bool = False) -> CompareReadersResponse:
    """A page's readers compared (`source.compare.readers-answer`). LookupError: no such page."""
    from fichero_server.api.routes.document.segment_readings import (
        counting_readings, is_unconverted_pass, ordered_lines, working_pass)
    from fichero_server.models import ContentRepresentation
    from fichero_server.models.readings import ReadingChoice
    from fichero_server.workflows.transcription_accuracy import normalize  # noqa: F401 -- builder imports it too

    document = db.get(Document, page_id)
    if document is None:
        raise LookupError(f"document {page_id} not found")
    width, height = _image_size(db, document)
    answer = working_pass(db, page_id)
    frame, carry = frame_of(db, document, width, height)
    empty = CompareReadersResponse(page_id=page_id, readers=[], image_width=width, image_height=height, frame=frame, lines=[])
    if answer.pass_id is None or is_unconverted_pass(answer.pass_id):
        return empty
    lines = ordered_lines(db, answer.pass_id)
    line_ids = {line.id for line in lines}
    rows = [r for r in db.query(ContentRepresentation, document_id=page_id)
            if r.kind == "transcription" and r.level in _AS_WRITTEN_LEVELS and r.segment_id in line_ids
            and r.producer_tool not in _DERIVED_TOOLS and getattr(r, "retracted_at", None) is None]
    human = lambda r: getattr(r.provenance_kind, "value", r.provenance_kind) == "human"  # noqa: E731
    artifact_ids = sorted({r.derived_from_artifact_id for r in rows if r.derived_from_artifact_id})
    artifacts = {a.id: a for a in db.query_in(Artifact, "id", artifact_ids)} if artifact_ids else {}
    # Each row's reader: a model and its run (the ids /disagreement uses), or "person" for what a person typed.
    reader_of: dict[str, str] = {}
    labels: dict[str, str] = {}
    keyed: dict[tuple[str, str], str] = {}
    for row in sorted(rows, key=lambda r: (r.created_at, r.id)):
        if human(row):
            reader_of[row.id] = PERSON_READER
            labels[PERSON_READER] = "Typed by a person"
        else:
            model, run = _reader_of(row, artifacts)
            reader_of[row.id] = keyed.setdefault((model, run), f"{model}#{run}")
            labels.setdefault(reader_of[row.id], model)
    runs_of: dict[str, list[str]] = {}
    for model, run in keyed:
        runs_of.setdefault(model, []).append(run)
    for (model, run), reader_id in keyed.items():
        labels[reader_id] = _model_label(model) + (f", run {runs_of[model].index(run) + 1}" if len(runs_of[model]) > 1 else "")
    order: list[str] = []
    for row in sorted(rows, key=lambda r: (r.created_at, r.id)):
        if reader_of[row.id] not in order:
            order.append(reader_of[row.id])
    readers = [CompareReader(id=r, label=labels[r], kind="person" if r == PERSON_READER else "reader") for r in order]
    counted = counting_readings(db, lines)
    chosen = {c.representation_id for c in db.query_in(ReadingChoice, "segment_id", list(line_ids))
              if c.superseded_at is None} if line_ids else set()
    by_segment: dict[str, dict[str, ContentRepresentation]] = {}
    for row in sorted(rows, key=lambda r: (r.created_at, r.id)):
        by_segment.setdefault(row.segment_id, {})[reader_of[row.id]] = row  # the reader's newest reading of the line
    raw: list[dict[str, Any]] = []
    for index, line in enumerate(lines):
        newest = dict(by_segment.get(line.id, {}))
        count = counted.get(line.id)
        counting_reader = None
        if count is not None and count.id in reader_of:
            counting_reader = reader_of[count.id]
            counting_row = next((r for r in rows if r.id == count.id), None)
            if counting_row is not None:
                newest[counting_reader] = counting_row  # the reading that counts is the one shown for its reader
        if not newest:
            continue
        raw.append({
            "order": index, "segment_id": line.id, "picture": f"/api/segments/{line.id}/picture",
            "bbox": [line.bbox_x * width, line.bbox_y * height, line.bbox_w * width, line.bbox_h * height]
            if width and height else None,
            "readings": [(rid, newest[rid].content, newest[rid].id) for rid in order if rid in newest],
            "counting_reader_id": counting_reader,
            "picked_by_person": bool(count is not None and (count.id in chosen or (
                getattr(count.provenance_kind, "value", count.provenance_kind) == "human")))})
    raw, readers = _narrow(raw, readers, only, only_differing)
    _attach_out_of_range(db, readers, raw)
    built = compare_lines(raw)
    if only_differing:
        built = [line for line in built if line.differs]
    for line in built:
        line.frame_bbox = carry(line.bbox)
    return CompareReadersResponse(page_id=page_id, readers=readers, image_width=width, image_height=height, frame=frame, lines=built,
                                  page_score=page_level_score(db, page_id, answer.pass_id, raw))


def _attach_out_of_range(db: Database, readers: list[CompareReader], raw: list[dict[str, Any]]) -> None:
    """Each reader's out-of-range rate over the lines it read (#8598): `script_sanity` is the one check."""
    from fichero_server.recipes import script_sanity as ss
    from fichero_server.recipes.script_sanity_step import scripts_for

    texts: dict[str, list[str]] = {r.id: [] for r in readers}
    for line in raw:
        for reader_id, text, _rid in line["readings"]:
            if reader_id in texts:
                texts[reader_id].append(text or "")
    scripts = scripts_for(db, [t for ts in texts.values() for t in ts])
    for reader in readers:
        pen = ss.penalty([ss.check_page(texts[reader.id], scripts)])
        reader.out_of_range = OutOfRangeRate(rate=pen.share, counts=pen.counts, by_script=pen.by_script)


def _overlap(a: list[float], b: list[float]) -> float:
    """The share of the smaller box that the two share (boxes [x, y, w, h])."""
    ix = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    smaller = min(a[2] * a[3], b[2] * b[3])
    return (ix * iy) / smaller if smaller > 0 else 0.0


def try_compare(db: Database, page_id: str, stage: str, *, only: set[str] | None = None,
                only_differing: bool = False) -> CompareReadersResponse:
    """A stage Try's candidates compared on one page (`source.compare.try-candidates-same-shape`): the SAME answer, from the
    Try's kept readings. A candidate's line is matched to another's by the box it covers (overlap of at least a half).
    No segment, no representation id, nothing picked: a Try's pages are copies. LookupError: no such Try or page."""
    from pathlib import Path

    from fichero_server.recipes import samples
    from fichero_server.recipes.project import read_project_setup

    result = samples.read_result(db, stage, read_project_setup(Path(db.path).parent)["recipe"])
    if result is None:
        raise LookupError(f"{stage} has no sample result")
    document = db.get(Document, page_id)
    if document is None:
        raise LookupError(f"document {page_id} not found")
    width, height = _image_size(db, document)
    frame, carry = frame_of(db, document, width, height)
    readers: list[CompareReader] = []
    groups: list[dict[str, Any]] = []   # one per matched line: {"box": [...], "readings": {reader: text}}
    # The count was kept when the try ended: counting the project here would walk it on every read.
    sample_pages, project_pages = len(result.get("pages") or []), result.get("project_pages")
    for column in result.get("candidates") or []:
        page = next((p for p in column.get("per_page") or [] if p.get("id") == page_id), None)
        if page is None:
            continue
        reader = CompareReader(id=str(column["card"]), label=str(column.get("name") or column["card"]), kind="candidate",
                               measure=candidate_measure(column, sample_pages=sample_pages, project_pages=project_pages))
        placed = [r for r in page.get("readings") or [] if r.get("kind") == "transcription" and r.get("bbox") and r.get("text")]
        if not placed:
            continue
        readers.append(reader)
        for item in placed:
            hit = next((g for g in groups if reader.id not in g["readings"] and _overlap(g["box"], item["bbox"]) >= 0.5), None)
            if hit is None:
                hit = {"box": item["bbox"], "readings": {}}
                groups.append(hit)
            hit["readings"][reader.id] = item["text"]
    groups.sort(key=lambda g: (g["box"][1], g["box"][0]))
    raw = [{"order": i, "segment_id": None, "picture": None,
            "bbox": [g["box"][0] * width, g["box"][1] * height, g["box"][2] * width, g["box"][3] * height]
            if width and height else None,
            "readings": [(r.id, g["readings"][r.id], None) for r in readers if r.id in g["readings"]],
            "counting_reader_id": None, "picked_by_person": False} for i, g in enumerate(groups)]
    raw, readers = _narrow(raw, readers, only, only_differing)
    built = compare_lines(raw)
    if only_differing:
        built = [line for line in built if line.differs]
    for line in built:
        line.frame_bbox = carry(line.bbox)
    return CompareReadersResponse(page_id=page_id, readers=readers, image_width=width, image_height=height, frame=frame, lines=built)


@router.get("/{page_id}/compare-readers", response_model=CompareReadersResponse)
def get_compare_readers(page_id: str, readers: Optional[str] = None, only_differing: bool = False,
                        try_stage: Optional[str] = None,
                        db: Database = Depends(get_library_database)) -> CompareReadersResponse:
    """What this page's readers made of the same lines, for choosing between them (`source.compare.readers-answer`, #5900).
    Read-only. Per line: every reader's own text AS WRITTEN with the `representation_id` a pick sends to
    `POST /api/segments/{id}/readings/choice`, whether the readers differ, the words that differ, the line's picture, the
    reader whose reading counts now and whether a person made it. A line one reader read is listed with its one reading.
    `?readers=a,b` narrows to those readers (ids from the answer); `?only_differing=true` leaves out the lines where they
    agree; `?try_stage=read` answers the SAME shape from that stage's Try candidates instead of the page's own readings
    (`source.compare.try-candidates-same-shape`: no segment ids, nothing to pick). Agreement, never accuracy. An unknown
    page, or a stage with no Try, is 404."""
    only = {r for r in (readers or "").split(",") if r} or None
    try:
        if try_stage:
            return try_compare(db, page_id, try_stage, only=only, only_differing=only_differing)
        return page_compare(db, page_id, only=only, only_differing=only_differing)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
