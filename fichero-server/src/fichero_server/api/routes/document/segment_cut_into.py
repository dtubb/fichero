"""Cut into Words / Cut into Characters on a selection (`source.editor.cut-into-words-or-characters`, #7111).

One action over regions, lines and words. It makes nothing itself: it calls `segment.cut_words` and
`segment.cut_characters` (`segments.py`) and gives their results one undo and one Activity row.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.api.routes.document import segments
from fichero_server.models import Segment

CUT_INTO_KIND = "cut-into"


def register_job_kinds() -> None:
    from fichero_server.execution import jobs

    if CUT_INTO_KIND not in jobs.KINDS:
        # The action runs the row itself (`jobs.start_own_row`); nothing is left for a lane to run again.
        jobs.register_kind(CUT_INTO_KIND, None, model=None, lane="database", name="Cut into words or characters", names=_name)


def _name(db: Any, subject: str, detail: dict[str, Any]) -> str | None:
    lines = int(detail.get("lines") or 0)
    what = "characters" if detail.get("level") == "character" else "words"
    return f"Cut {lines:,} {'line' if lines == 1 else 'lines'} into {what}"


class SegmentCutIntoParams(BaseModel):
    """`source.editor.cut-into-words-or-characters`: Cut into Words or Characters on a selection."""

    model_config = ConfigDict(extra="forbid")

    segment_ids: list[str] = Field(description="The regions, lines or words selected. A region stands for its lines.")
    level: Literal["word", "character"] = Field(description="What to cut into: `word` or `character`.")
    expected_versions: dict[str, int] = Field(description="Each named segment's version as last read, {segment_id: version}; a changed one is refused.")


def _live_children(db: Any, parent_ids: list[str], kind: str) -> dict[str, list[Segment]]:
    """The live children of each parent that are of `kind`, in one query."""
    found: dict[str, list[Segment]] = {parent_id: [] for parent_id in parent_ids}
    for row in db.query_in(Segment, "parent_segment_id", parent_ids):
        if row.deleted_at is None and row.kind == kind:
            found[row.parent_segment_id].append(row)
    return found


def _lines_of(db: Any, regions: list[Segment]) -> dict[str, Segment]:
    """Every live line under the regions, through regions inside regions: one query for lines and one for inner
    regions at each depth."""
    lines: dict[str, Segment] = {}
    level = [region.id for region in regions]
    while level:
        for found in _live_children(db, level, "line").values():
            lines.update({line.id: line for line in found})
        level = [inner.id for found in _live_children(db, level, "region").values() for inner in found]
    return lines


def _versions(rows: list[Segment]) -> dict[str, Any]:
    return {"segment_ids": [row.id for row in rows], "expected_versions": {row.id: row.version for row in rows}}


@action(
    "segment.cut_into",
    SegmentCutIntoParams,
    domains=["segment"],
    undoable=True,
    invert=segments._invert_cut_words,
    redo_via_own_invert=True,
)
def _action_cut_into(db: Any, params: SegmentCutIntoParams, ctx: ActionContext):
    """Words (`level: word`) or words and characters (`level: character`) under each line of the selection, by
    `segment.cut_words` and `segment.cut_characters`. A region stands for its lines; a word is cut into characters
    and is refused at the word level. At the character level a line with no words is cut into words first, and a
    line that has words keeps them. A line with no reading refuses the whole action and is named (`no_reading`).
    One undo (`segment.uncut_words`) takes away everything this cut made; the run is one Activity row."""
    from fichero_server.execution import jobs

    if not params.segment_ids:
        raise HTTPException(status_code=422, detail="segment_ids is empty: nothing to cut")
    segments._refuse_repeated_ids(params.segment_ids)
    lines: dict[str, Segment] = {}
    words: dict[str, Segment] = {}
    regions: list[Segment] = []
    for segment_id in params.segment_ids:
        row = segments._live_current_row(db, segment_id, segments._require_expected_version(params.expected_versions, segment_id))
        if row.kind == "region":
            regions.append(row)
        elif row.kind == "line":
            lines[row.id] = row
        elif row.kind == "word" and params.level == "character":
            words[row.id] = row
        elif row.kind == "word":
            raise HTTPException(status_code=422, detail=f"{segment_id} is already a word: select its line to cut it into words again")
        else:
            raise HTTPException(status_code=422, detail=f"a {row.kind} cannot be cut into {params.level}s: {segment_id}")
    if regions:
        lines.update(_lines_of(db, regions))
    if not lines and not words:
        raise HTTPException(status_code=422, detail="the selected regions have no lines to cut")
    from fichero_server.api.routes.document import segment_readings

    texts = segment_readings.counting_texts(db, list(lines.values()))
    # A line with no transcription still counts as read when any other kind counts, as `segment.cut_words` reads it.
    unread = [line for line in lines.values() if not texts.get(line.id, "").strip()]
    other_kinds = segment_readings.counting_readings_of_every_kind(db, unread)
    no_reading = [
        line.id for line in unread
        if not any(reading.content.strip() for reading in other_kinds.get(line.id, {}).values())
    ]
    if no_reading:
        raise HTTPException(status_code=422, detail={
            "message": f"{len(no_reading)} of the lines have no reading yet: read them first", "no_reading": no_reading})

    register_job_kinds()
    first = next(iter([*lines.values(), *words.values()]))
    job_id = jobs.start_own_row(
        db, CUT_INTO_KIND, first.document_id, json.dumps({"level": params.level, "lines": len(lines) or len(words)}),
        replaces_held="Cut again")
    parts: list[tuple[dict, ChangeSpec]] = []
    to_words = list(lines.values())
    held_words = _live_children(db, list(lines), "word") if params.level == "character" else {}
    if params.level == "character":
        to_words = [line for line in to_words if not held_words[line.id]]
    if to_words:
        parts.append(segments._action_cut_words(db, segments.SegmentCutWordsParams(**_versions(to_words)), ctx))
    if params.level == "character":
        # The words the cut just made are read again; those held before are in `held_words`.
        for found in _live_children(db, list(lines), "word").values():
            words.update({word.id: word for word in found})
        parts.append(segments._action_cut_characters(db, segments.SegmentCutCharactersParams(**_versions(list(words.values()))), ctx))
    jobs.end_own_row(db, job_id, "done")

    made: dict[str, int] = {}
    replaced: list[str] = []
    entries: list[dict] = []
    left_alone: list[dict] = []
    for result, spec in parts:
        made.update(spec.after["made"])
        replaced.extend(spec.after["replaced"])
        entries.extend(spec.after["order_entries"])
        left_alone.extend(result["left_alone"])
    # A word made here and then cut is at the version the character cut left it, which is what the undo checks.
    made = {row.id: row.version for row in db.query_in(Segment, "id", list(made))}
    touched = [*made, *replaced]
    spec = ChangeSpec(
        audit_id=parts[0][1].audit_id,
        domains=["segment"],
        target_ids=touched,
        before=None,
        after={"made": made, "replaced": replaced, "order_entries": entries},
        emit_type="segment.created",
        segment_ids=touched,
        pass_ids=sorted({pass_id for _result, part in parts for pass_id in part.pass_ids}),
        document_ids=sorted({document_id for _result, part in parts for document_id in part.document_ids}),
    )
    return {"segment_ids": list(made), "replaced": replaced, "left_alone": left_alone, "job_id": job_id}, spec
