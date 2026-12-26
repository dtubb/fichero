"""The engine's one resolver of a page's segments (`source.store.one-resolver`, #8185).

`page_segments` is what the segments route and the page export (and through it the training set) read: a pass's
live rows in one order, each with its readings and the one that counts. It lives beside `segment_readings`, whose
counting rule it calls, because that module is at its size cap (`check_python_file_size_ratchet`).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from fichero_server.api.routes.document.segment_readings import (
    ReadingMeasures,
    ReadingRead,
    _reading_read_from_row,
    _retired_memo,
    counting_by_kind,
    counting_by_kind_and_level,
    retired_readings_of,
    segment_order_key,
)
from fichero_server.db import Database
from fichero_server.models import ContentRepresentation
from fichero_server.models.readings import (
    CountingAnswer,
    ReadingChoice,
    canonical_reading_level,
    counting_level,
    project_record_rule,
    reading_kind_filter,
)
from fichero_server.models.segments import Segment, SegmentPass


class PageRow(BaseModel):
    """One live segment of a pass as every consumer reads it (`page_segments`): its live readings of the kind (and
    level) asked, the counting one first, and which counts and why (None where none does)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    row: Segment
    readings: list[ReadingRead]
    counted: CountingAnswer | None


def page_segments(
    db: Database, doc_id: str, pass_id: str, *, kind: str = "transcription", level: str | None = None,
    rows: list[Segment] | None = None,
) -> list[PageRow]:
    """A pass's live segments in box order (`segment_order_key`), each with its readings and the one that counts
    (`counting_by_kind`): the engine's one resolver, which the segments route and the page export (and through it the
    training set) read (`source.store.one-resolver`, #8185). `kind` and `level` name the readings asked for; `rows`
    are the pass's live rows a caller already picked (an area or kind filter on the indexed columns), in place of
    all. A reading is left out when retracted or retired by its line's edit (#5190). Only stored readings are read: a
    converted row's words are its readings, never its artifact's box (`source.store.authoritative-record`)."""
    if rows is None:
        rows = [r for r in db.query(Segment, pass_id=pass_id, document_id=doc_id) if r.deleted_at is None]
    rows = sorted(rows, key=segment_order_key)
    ids = [row.id for row in rows]
    want_kind, want_level = reading_kind_filter(kind)
    want_level = canonical_reading_level(level) if level is not None else want_level
    rep_rows: dict[str, list[ContentRepresentation]] = {}
    for rep_row in db.query_in(ContentRepresentation, "segment_id", ids):
        rep_rows.setdefault(rep_row.segment_id, []).append(rep_row)
    if not rep_rows:   # nothing read yet: no rule, choice or measure to look up (a pass of bare shapes)
        return [PageRow(row=row, readings=[], counted=None) for row in rows]
    rule = project_record_rule(db)
    retired_memo = _retired_memo(db, {row.id: row for row in rows}, rows, want_kind, rule, rep_rows)
    choices_by_row: dict[str, list[ReadingChoice]] = {}
    for choice in db.query_in(ReadingChoice, "segment_id", ids):
        choices_by_row.setdefault(choice.segment_id, []).append(choice)
    pass_row = db.get(SegmentPass, pass_id)
    counting = dict(rule=rule, retired_memo=retired_memo, measures=ReadingMeasures(db),
                    on_ground_truth=bool(pass_row is not None and pass_row.ground_truth))
    page: list[PageRow] = []
    for row in rows:
        retired = retired_readings_of(db, row.id, want_kind, rule, retired_memo, row)
        items = [i for i in map(_reading_read_from_row, rep_rows.get(row.id, []))
                 if i.kind == want_kind and not i.retracted and i.id not in retired
                 and (want_level is None or counting_level(i.level) == want_level)]
        each = dict(counting, choices=choices_by_row.get(row.id, []), segment=row)
        counted = (None if not items
                   else counting_by_kind(db, row.id, items, **each).get(want_kind) if want_level is None
                   else counting_by_kind_and_level(db, row.id, items, **each).get((want_kind, want_level)))
        counting_id = counted.representation_id if counted else None
        items.sort(key=lambda i: (i.id != counting_id, i.created_at))
        page.append(PageRow(row=row, readings=items, counted=counted))
    return page
