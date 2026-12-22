"""One page of the library as an interchange file (`source.format.everywhere`, #4943).

The bridge between the library and `fichero_server.formats`. The formats package deliberately touches
no database -- a reader turns bytes into a `SourcePage`, a writer turns a `SourcePage` into bytes --
so this module is where a library page becomes a `SourcePage`, and where the export's CHOICES are
made explicit (`source.format.export-choices`): which pass, which reading order, which kind of
reading. An export that did not say would be ambiguous the moment a page has two passes.

The loss report and the choices travel with the bytes. A report nobody sees is a swallow in a new
costume, so every surface (route, CLI, MCP) hands both to the person.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from fichero_server.formats import LossReport, format_named, known_formats, write_page
from fichero_server.formats.harness import PageOrder, PageSegment, SourcePage


class ExportRefused(LookupError):
    """The thing asked for is not there (no such document, pass or order)."""


@dataclass
class ExportChoices:
    """What was exported, stated (`source.format.export-choices`)."""

    document_id: str
    pass_id: str | None
    pass_basis: str | None
    pass_name: str | None
    order_id: str | None
    order_name: str
    reading_kind: str
    segment_count: int = 0
    #: Lines whose counted reading a machine made and nobody chose
    #: (`source.sync.writes-the-record-or-says-so`).
    machine_made_unchosen: int = 0
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "pass_id": self.pass_id,
            "pass_basis": self.pass_basis,
            "pass_name": self.pass_name,
            "order_id": self.order_id,
            "order_name": self.order_name,
            "reading_kind": self.reading_kind,
            "segment_count": self.segment_count,
            "machine_made_unchosen": self.machine_made_unchosen,
            "notes": list(self.notes),
        }


@dataclass
class PageExport:
    data: bytes
    filename: str
    format: str
    choices: ExportChoices
    report: LossReport



#: A cut word's source and confidence on its `PageSegment.foreign` (`segment-editor.export-carries-every-edit`):
#: PAGE writes them in `custom`, ALTO writes the confidence as `WC` and reports the source lost.
CUT_FACTS = "fichero:cut"

def _reading_maker(reading: Any) -> dict[str, str] | None:
    """A reading's maker: the person who wrote it, or the provider and model that read it; None when it names neither."""
    if str(getattr(reading.provenance_kind, "value", reading.provenance_kind)) == "human":
        return {"type": "Person", "name": reading.created_by} if reading.created_by else None
    name = "/".join(p for p in (reading.producer_provider, reading.producer_model) if p)
    return {"type": "Software", "name": name} if name else None


def page_from_library(
    db: Any,
    document_id: str,
    *,
    pass_id: str | None = None,
    order_id: str | None = None,
    reading_kind: str = "transcription",
    reading_level: str | None = None,
    georeference: bool = False,
) -> tuple[SourcePage, ExportChoices]:
    """The library's page as the one `SourcePage` every format speaks.

    Defaults are the spec's: the WORKING pass, the order as written, the counting reading of the
    requested kind. Whatever was used is returned in `ExportChoices`.

    `reading_level` exports one level of the kind (`source.reading.levels`): the readings at that level
    and the one that counts there. An older kind (`normalized_text`) is the kind at its level
    (`source.reading.normalized-text-is-a-level`), so its old rows are exported as that level.
    """
    from fichero_server.api.routes.document.segment_readings import (
        ReadingMeasures,
        counting_by_kind,
        _readings_for_live_rows,
        counting_by_kind_and_level,
        document_text,
        is_unconverted_pass,
        retired_readings_of,
    )
    from fichero_server.models import Document, Segment
    from fichero_server.models.readings import (
        CountingBasis,
        canonical_reading_level,
        counting_level,
        project_record_rule,
        reading_kind_filter,
    )
    from fichero_server.models.reading_orders import AS_WRITTEN, ReadingOrder, ReadingOrderEntry
    from fichero_server.models.segments import SegmentPass

    document = db.get(Document, document_id)
    if document is None:
        raise ExportRefused(f"document not found: {document_id}")
    if georeference and pass_id is None:
        # A georeference exports the image's WORKING georeferencing pass (#5122, maps C3), chosen
        # among its own kind -- never the text pass, which has no control points.
        from fichero_server.api.routes.document.georeference import working_georeference

        pass_id, _basis = working_georeference(db, document_id)
        if pass_id is None:
            raise ExportRefused(f"document {document_id} is not georeferenced: no pass on it has a transformation")
    try:
        derived = document_text(db, document_id, pass_id=pass_id, order=order_id, kind=reading_kind)
    except LookupError as exc:
        raise ExportRefused(str(exc)) from exc
    if derived.pass_id is None:
        raise ExportRefused(
            f"document {document_id} has no pass to export: nothing has been segmented or imported"
        )
    if is_unconverted_pass(derived.pass_id):
        # Its working pass is a run's result not yet made a pass (#5467): there are no rows to write,
        # and an export of nothing would read as an empty page.
        raise ExportRefused(
            f"document {document_id} has no pass to export: its working pass is a run's result "
            "not yet converted to segments"
        )
    pass_row = db.get(SegmentPass, derived.pass_id)
    order_row = db.get(ReadingOrder, order_id) if order_id else None
    if order_id and order_row is None:
        raise ExportRefused(f"reading order not found: {order_id}")

    choices = ExportChoices(
        document_id=document_id,
        pass_id=derived.pass_id,
        pass_basis=derived.pass_basis,
        pass_name=pass_row.name if pass_row else None,
        order_id=order_id,
        order_name=order_row.name if order_row else AS_WRITTEN,
        reading_kind=reading_kind,
    )

    from fichero_server.api.routes.document.segment_readings import segment_order_key

    # The page's order, the same key as its text (#5137): the database's row order is none.
    rows = sorted(
        (r for r in db.query(Segment, pass_id=derived.pass_id) if r.deleted_at is None),
        key=segment_order_key,
    )
    ids = {r.id for r in rows}
    # A georeferencing pass (#5122, maps C3): each GCP's two ends and the mask it controls, from the
    # library -- the point anchor, the counted `world-point` reading, the `controls` link.
    controls: dict[str, str] = {}
    if pass_row is not None and pass_row.transformation:
        from fichero_server.models.typed_links import TypedLink

        for link in db.query_in(TypedLink, "from_id", sorted(ids)):
            if link.link_type == "controls" and link.deleted_at is None and link.to_id in ids:
                controls[link.from_id] = link.to_id
    # The kind and level exported: an older kind is the kind at its level (`normalized_text` is a
    # transcription, regularised); a level named is that level of the kind.
    want_kind, want_level = reading_kind_filter(reading_kind)
    if reading_level is not None:
        want_level = canonical_reading_level(reading_level)
    if want_level is not None:
        choices.notes.append(f"reading level: {want_level}")
    segments: list[PageSegment] = []
    rule = project_record_rule(db)
    retired_memo: dict[tuple[str, str], set[str]] = {}
    on_lines = _record_on_lines(db, document_id)   # the page's names and dates, by line (#5603)
    measures = ReadingMeasures(db)   # which machine reading counts, looked up once for the page (#5558)
    # Each of these is read for the whole page in one query and handed to its line: a query a line grew the
    # page's cost with its lines (#6804).
    from fichero_server.models.editorial import EditorialFact
    from fichero_server.models.readings import ReadingChoice

    readings_by_row = _readings_for_live_rows(db, rows, document_id, {})
    choices_by_row: dict[str, list[Any]] = {}
    for choice in db.query_in(ReadingChoice, "segment_id", sorted(ids)):
        choices_by_row.setdefault(choice.segment_id, []).append(choice)
    facts_by_row: dict[str, list[Any]] = {}
    for fact in db.query_in(EditorialFact, "segment_id", sorted(ids)):
        facts_by_row.setdefault(fact.segment_id, []).append(fact)
    # One pass, asked once: on a pass a person marked ground truth the file's readings are theirs (#5513).
    on_ground_truth = bool(pass_row is not None and pass_row.ground_truth)
    for row in rows:
        # A word its line's edit took out is written with its shape and no text, and its
        # retired readings are not alternatives either (#5190, `retired-words-in-the-export`).
        retired = retired_readings_of(db, row.id, want_kind, rule, retired_memo, row)
        items = [
            i for i in readings_by_row[row.id]
            if i.kind == want_kind and (want_level is None or counting_level(i.level) == want_level)
            and not i.retracted and i.id not in retired
        ]
        # A run that writes its pass keeps its artifact too, so the read seam offers a line's
        # stored reading AND its artifact echo. The export writes the words once: an echo that a
        # stored reading says word for word is dropped; a correction keeps the machine's original.
        said = {i.content for i in items if not i.provisional}
        items = [i for i in items if not (i.provisional and i.content in said)]
        counting = dict(rule=rule, retired_memo=retired_memo, on_ground_truth=on_ground_truth, measures=measures,
                        choices=choices_by_row.get(row.id, []), segment=row)
        counted = (
            None if not items
            else counting_by_kind(db, row.id, items, **counting).get(want_kind) if want_level is None
            else counting_by_kind_and_level(db, row.id, items, **counting).get((want_kind, want_level))
        )
        counting_id = counted.representation_id if counted else None
        if row.kind == "line" and counted is not None and counted.basis is CountingBasis.newest_machine_unchosen:
            choices.machine_made_unchosen += 1
        items.sort(key=lambda i: (i.id != counting_id, i.created_at))
        anchor = row.anchor
        # A segment its file placed nowhere is written with no shape: its whole-page anchor is
        # where the library keeps it, not a place anybody drew (`format_import.SHAPE_UNSTATED`).
        unstated = row.metadata.get("shape") == "unstated"
        segments.append(
            PageSegment(
                kind=row.kind,
                rect=list(anchor.rect) if anchor.rect and not unstated else None,
                polygon=[list(p) for p in anchor.polygon] if anchor.polygon and not unstated else None,
                baseline=[list(p) for p in row.baseline] if row.baseline else None,
                language=row.language,
                script=row.script,
                direction=row.direction,
                orientation=row.orientation,
                line_progression=row.line_progression,
                readings=[("normalized_text" if i.kind == "transcription" and counting_level(i.level) == "regularised" else i.kind, i.content)
                          for i in items],
                ref=row.id,
                parent_ref=row.parent_segment_id if row.parent_segment_id in ids else None,
                kind_raw=row.kind_raw,
                confidence=row.confidence,
                reading_confidence=items[0].machine_confidence if items else None,
                reading_confidences=[i.machine_confidence for i in items],
                reading_maker=_reading_maker(items[0]) if items else None,
                # What the IMPORT kept because the model has no field for it
                # (`source.format.keeps-unrecognised`). Read back out here, or a file
                # imported into a library and then exported loses what the import
                # kept -- the write-back half was true format-to-format and false
                # library-to-format, which is how it passed every round-trip test.
                #
                # eScriptorium's `custom="structure {type:title;}"` is the case: it
                # survives PAGE XML in and out, and before this it did not survive a
                # library in between.
                foreign=dict(row.metadata.get("foreign") or {}),
            )
        )
        # `segment-editor.export-carries-every-edit`: how a cut word was cut, for the formats that can say it.
        if row.metadata.get("cut_source"):
            segments[-1].foreign[CUT_FACTS] = {
                "source": row.metadata["cut_source"], "confidence": row.metadata.get("cut_confidence"),
            }
        # Always set, empty or not: the library's facts are the record, so a writer drops whatever
        # the file's own marks said when it was imported (a fact a person withdrew stays withdrawn).
        # Imported here, not at module scope: format modules load on first use (#4038).
        from fichero_server.formats.tei import EDITORIAL_FACTS

        segments[-1].foreign[EDITORIAL_FACTS] = _editorial_facts_on(facts_by_row.get(row.id, []), items[0].id if items else None)
        if items and row.id in on_lines:
            from fichero_server.formats.tei import RECORD_MARKS

            marks = _marks_on_reading(on_lines[row.id], items[0].id, items[0].content)
            if marks:
                segments[-1].foreign[RECORD_MARKS] = marks
        if pass_row is not None and pass_row.transformation:
            _georeference_ends(db, row, segments[-1], controls)
    choices.segment_count = len(segments)
    if any(r.is_furniture for r in rows):
        choices.notes.append(
            "furniture segments (running heads, folio numbers) are included as segments; the "
            "derived page TEXT leaves them out"
        )

    orders: list[PageOrder] = []
    for order in db.query(ReadingOrder, pass_id=derived.pass_id):
        if order.deleted_at is not None:
            continue
        # The TOP level only: a format's reading order is of blocks (PAGE ReadingOrder, ALTO block
        # order), and an order's lines and words are nested entries beneath them.
        entries = sorted(
            (e for e in db.query(ReadingOrderEntry, order_id=order.id) if e.parent_entry_id is None),
            key=lambda e: e.position,
        )
        orders.append(
            PageOrder(name=order.name, refs=[e.segment_id for e in entries if e.segment_id in ids], kind=order.kind)
        )
    orders.sort(key=lambda o: (o.name != choices.order_name, o.name != AS_WRITTEN))
    if not orders:
        # No named order was recorded: the order is box order, and it is written as one so the
        # format's reading order is never silently absent.
        ordered = sorted(rows, key=segment_order_key)
        orders.append(PageOrder(name=AS_WRITTEN, refs=[r.id for r in ordered if r.kind == "region"] or [r.id for r in ordered]))
        choices.notes.append("no named reading order is recorded for this pass; box order was written")

    width = document.width
    height = document.height
    page = SourcePage(
        producer=(pass_row.model or pass_row.provider or pass_row.name) if pass_row else None,
        image_name=PurePosixPath(document.path or document.name or "").name or document.name,
        image_size=(int(width), int(height)) if width and height else None,
        # The DOCUMENT's own three facts (#5085), read from the document rather than
        # resolved onto every segment: a page states its language once, and a writer
        # that has to look at a line to find it will report a page with no language.
        language=document.language,
        script=document.script,
        direction=document.direction,
        segments=segments,
        orders=orders,
        signs=_declared_signs_used(db, segments),
    )
    if (document.metadata or {}).get("alto_styles"):
        page.foreign["alto:Styles"] = document.metadata["alto_styles"]
    if pass_row is not None and pass_row.transformation:
        from fichero_server.models.geo import transformation_to_iiif

        page.transformation = transformation_to_iiif(pass_row.transformation)
    return page, choices


def _editorial_facts_on(facts: list[Any], reading_id: str | None) -> list[dict[str, Any]]:
    """The live editorial facts on the reading being written (#5179), for a writer to draw: a fact
    on another reading of the segment is about other letters, and one with no place in the text
    (an `unclear` with no span) has nowhere to stand."""
    out = []
    for fact in facts:
        if fact.withdrawn_at is not None or fact.char_start is None:
            continue
        if fact.representation_id is not None and fact.representation_id != reading_id:
            continue
        out.append({
            "kind": fact.kind.value if hasattr(fact.kind, "value") else str(fact.kind),
            "start": fact.char_start, "end": fact.char_end, "reason": fact.reason, "place": fact.place,
            "certainty": fact.certainty, "extent": fact.extent,
            "extent_quantity": fact.extent_quantity, "extent_unit": fact.extent_unit,
        })
    return out


#: The TEI element a name of each entity type is written as; any other type is an `<rs type=...>`.
NAME_TAGS = {"person": "persName", "location": "placeName", "organization": "orgName"}


def _mention_maker(made_by: dict[str, Any] | None) -> dict[str, str] | None:
    """A mention's maker as a `reading_maker` does: the person, or the provider and model of the run."""
    if not made_by:
        return None
    if made_by["by"] == "person":
        return {"type": "Person", "name": made_by["name"]} if made_by.get("name") else None
    name = "/".join(p for p in (made_by.get("provider"), made_by.get("model")) if p)
    return {"type": "Software", "name": name} if name else None


def _record_on_lines(db: Any, document_id: str) -> dict[str, list[dict[str, Any]]]:
    """The page's names and dates that stand on a line, by segment (#5603, `source.extract.exported`):
    each mention (`export_service.record_mentions`, the record stream's own reader) and each date claim
    whose anchor names its line, with the reading its span was measured on."""
    from fichero_server.export_service import anchor_columns, record_mentions
    from fichero_server.models.knowledge import KnowledgeClaim

    out: dict[str, list[dict[str, Any]]] = {}
    for mention in record_mentions(db, [document_id]):
        if mention["segment_id"] is None or mention["segment_char_start"] is None:
            continue
        out.setdefault(mention["segment_id"], []).append({
            "kind": "name", "start": mention["segment_char_start"], "end": mention["segment_char_end"],
            "reading_id": mention["reading_id"], "exact": mention["excerpt"],
            "tag": NAME_TAGS.get(mention["entity_type"], "rs"), "type": mention["entity_type"],
            "ref": mention["entity_id"], "certainty": mention["confidence"],
            "maker": _mention_maker(mention["made_by"]),
        })
    for claim in db.query(KnowledgeClaim, source_document_id=document_id):
        date_text = (claim.metadata or {}).get("date_text")
        anchor = anchor_columns(claim.source_anchor)
        if claim.merged_into_id or not date_text or anchor["segment_id"] is None or anchor["segment_char_start"] is None:
            continue
        out.setdefault(anchor["segment_id"], []).append({
            "kind": "date", "start": anchor["segment_char_start"], "end": anchor["segment_char_end"],
            "reading_id": anchor["reading_id"], "exact": None, "date_text": date_text,
            "when": (claim.metadata or {}).get("date_normalized") or claim.time_start, "ref": claim.id,
        })
    return out


def _marks_on_reading(entries: list[dict[str, Any]], reading_id: str, text: str) -> list[dict[str, Any]]:
    """The names and dates to draw on the reading being written, at their spans in it. A span measured on
    another reading of the line is drawn only where that reading's words are the same at that place; a
    date stands on the words that write it inside its statement's span; anything else is left unmarked,
    so the text is never changed and a mark is never put on the wrong words."""
    marks: list[dict[str, Any]] = []
    seen: set[tuple[str, int, int]] = set()
    for entry in entries:
        start, end = entry["start"], entry["end"]
        if end is None or not 0 <= start < end <= len(text):
            continue
        if entry["reading_id"] != reading_id and (entry["exact"] is None or text[start:end] != entry["exact"]):
            continue
        if entry["kind"] == "date":
            at = text.find(entry["date_text"], start, end)
            if at < 0:
                continue
            start, end = at, at + len(entry["date_text"])
        if (entry["kind"], start, end) in seen:
            continue
        seen.add((entry["kind"], start, end))
        marks.append({k: v for k, v in entry.items() if k not in ("reading_id", "exact", "date_text")}
                     | {"start": start, "end": end})
    return marks


def _georeference_ends(db: Any, row: Any, segment: PageSegment, controls: dict[str, str]) -> None:
    """A GCP's pixel end (its point, in the page's frame) and world end (its counted world point,
    when it has a place in WGS 84), and the mask it controls -- or nothing, and the writer's loss
    report says "control points without both ends"."""
    import json

    from fichero_server.api.routes.document.georeference import NoKnownAlignment, page_frame_points
    from fichero_server.api.routes.document.segment_readings import counting_by_kind, readings_of_segment
    from fichero_server.formats.iiif_georef import MASK_LINK
    from fichero_server.models import ContentRepresentation
    from fichero_server.models.geo import WORLD_POINT

    if row.id in controls:
        segment.foreign[MASK_LINK] = controls[row.id]
    point = next((sh.points[0] for sh in row.anchor.shapes or []
                  if str(getattr(sh.kind, "value", sh.kind)) == "point" and sh.points), None)
    if point is not None:
        try:
            [segment.point] = page_frame_points(db, row.anchor.rendition_id, [point])
        except NoKnownAlignment:
            segment.point = None
    counted = counting_by_kind(db, row.id, readings_of_segment(db, row.id)).get(WORLD_POINT)
    reading = db.get(ContentRepresentation, counted.representation_id) if counted and counted.representation_id else None
    # What the file SAID at import is not what counts now (a person may have declared the CRS since):
    # the world end written is the counted one, in WGS 84, and it says so.
    for key in ("gcp:crs", "gcp:axis_order"):
        segment.foreign.pop(key, None)
    if reading is not None:
        world = json.loads(reading.content)
        if world.get("lon") is not None and world.get("lat") is not None:
            segment.world = (world["lon"], world["lat"])
            segment.foreign["gcp:crs"], segment.foreign["gcp:axis_order"] = "EPSG:4326", "lon,lat"


def _declared_signs_used(db: Any, segments: list[PageSegment]) -> list[dict[str, Any]]:
    """The project's declared signs whose characters this page's readings use
    (`source.sign.export-honest`, #4939), for a format that can say what they mean."""
    from fichero_server.models.signs import DeclaredSign, code_point_char

    text = "".join(reading[1] for segment in segments for reading in segment.readings)
    return [
        {"id": sign.id, "name": sign.name, "code_point": sign.code_point,
         "list_references": list(sign.list_references)}
        for sign in db.all(DeclaredSign)
        if sign.deleted_at is None and sign.code_point and code_point_char(sign.code_point) in text
    ]


def export_stem(name: str | None, fallback: str) -> str:
    """The name an export is built on: the page's file name without ITS OWN format extension.

    An imported page is named after the file it came from -- `x.page.xml`, `x.alto.xml` -- so
    taking only the last suffix off left `x.page` and a PAGE export of it read `x.page.page.xml`.
    The longest extension any registered format reads or writes is taken off (`.page.xml` before
    `.xml`); a name no format claims -- an image, `onb-syr1.0001.jpg` -- loses only its last suffix,
    keeping every dot in its stem.
    """
    base = PurePosixPath(name).name if name else ""
    lower = base.lower()
    specs = known_formats()
    known = sorted({ext.lower() for spec in specs for ext in (spec.file_extension, *spec.extensions) if ext},
                   key=len, reverse=True)
    for ext in known:
        if lower.endswith(ext) and len(base) > len(ext):
            return base[: -len(ext)]
    stem = PurePosixPath(base).stem
    # A page image named after its sidecar (`x.page.jpg`, as the corpus's pages are) still carries the
    # sidecar's infix once its own suffix is gone: that infix goes too, or a PAGE export reads
    # `x.page.page.xml`. Only the registry's compound infixes (`.page`, `.alto`, `.tei`, `.georef`).
    infixes = {ext.lower()[: -len(PurePosixPath(ext).suffix)] for spec in specs
               for ext in (spec.file_extension,) if ext.count(".") > 1}
    for infix in sorted(infixes, key=len, reverse=True):
        if stem.lower().endswith(infix) and len(stem) > len(infix):
            return stem[: -len(infix)]
    return stem or fallback


def export_page(
    db: Any,
    document_id: str,
    format_name: str,
    *,
    pass_id: str | None = None,
    order_id: str | None = None,
    reading_kind: str = "transcription",
    reading_level: str | None = None,
) -> PageExport:
    """One page, validated, with the loss report and the choices that were made."""
    spec = format_named(format_name)  # UnknownFormat names what this build has
    page, choices = page_from_library(
        db, document_id, pass_id=pass_id, order_id=order_id, reading_kind=reading_kind,
        reading_level=reading_level, georeference=spec.name in ("iiif-georef", "qgis-points"),
    )
    page.identity = {
        "fichero-source": document_id,
        "fichero-pass": choices.pass_id or "",
        "fichero-reading-order": choices.order_name,
        "fichero-reading-kind": choices.reading_kind,
    }
    machine = choices.machine_made_unchosen  # `source.sync.writes-the-record-or-says-so`
    if machine:
        page.identity["fichero-machine-made-lines"] = str(machine)
    data, report = write_page(spec.name, page)
    if machine:
        report.note("machine-made", machine, "lines whose reading a machine made and nobody has chosen: "
                    "not yet reviewed, and not the record")
    stem = export_stem(page.image_name, document_id)
    # The format's own export extension, from the registry: a second table here defaulted every
    # unlisted format to `.xml`, so hOCR and YOLO exports were misnamed.
    return PageExport(data=data, filename=f"{stem}{spec.file_extension}", format=spec.name, choices=choices, report=report)
