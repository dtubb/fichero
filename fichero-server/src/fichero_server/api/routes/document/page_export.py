"""Export one page as PAGE XML, ALTO or TEI (`source.format.everywhere`, #4943).

Thin over `fichero_server.page_export`: the route adds no second export path. The response carries
the file's text AND the export's choices AND its loss report, so a caller that only shows the file
has visibly dropped something.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from fichero_server.api.main import get_library_database
from fichero_server.db import Database
from fichero_server.formats import (
    FormatCannotWrite,
    InvalidExport,
    UnknownFormat,
    known_formats,
)
from fichero_server.api.routes.document.format_import import ErrorDetail
from fichero_server.models.reading_orders import OrderIsOfAnotherPass
from fichero_server.api.lazy_routes import lazy_function
export_page = lazy_function("fichero_server.page_export", "export_page")

router = APIRouter()


class LossOut(BaseModel):
    what: str
    count: int
    why: str


class ExportChoicesOut(BaseModel):
    document_id: str
    pass_id: str | None = None
    pass_basis: str | None = None
    pass_name: str | None = None
    order_id: str | None = None
    order_name: str
    reading_kind: str
    segment_count: int
    #: Lines whose reading a machine made and nobody has chosen (#4952): the file says so too.
    machine_made_unchosen: int = 0
    notes: list[str]


class PageExportResponse(BaseModel):
    format: str
    filename: str
    #: The file, as text (all three formats are XML). Written to disk by the caller.
    content: str
    choices: ExportChoicesOut
    losses: list[LossOut]


class FormatInfo(BaseModel):
    name: str
    extensions: list[str]
    reads: bool
    writes: bool
    validated: bool


class FormatListResponse(BaseModel):
    items: list[FormatInfo]


@router.get("/formats", response_model=FormatListResponse, summary="Interchange formats this build reads and writes")
async def list_formats() -> FormatListResponse:
    return FormatListResponse(
        items=[
            FormatInfo(
                name=spec.name,
                extensions=list(spec.extensions),
                reads=spec.reads,
                writes=spec.writes,
                validated=spec.schema is not None or spec.check is not None,
            )
            for spec in known_formats()
        ]
    )


@router.get(
    "/documents/{doc_id}/export/{format_name}",
    response_model=PageExportResponse,
    summary="Export one page as PAGE XML, ALTO or TEI",
    # THE SIBLING OF #5089, found by sweeping the class rather than waiting for it: this route
    # raises 404 and 409 with a SENTENCE and declared neither, so the generated client saw them
    # as undocumented and the app turned "this document has no pass to export: nothing has been
    # segmented or imported" into `unexpectedResponse`. The sentence names what to do next and
    # the app was replacing it with a word that names nothing.
    #
    # `ErrorDetail` is IMPORTED from the import route rather than redefined. FastAPI names a
    # schema component after its class, so a second class of the same name would not be shared --
    # it would collide, and both would be emitted under long qualified names, leaving the app two
    # types for one shape. It should live somewhere neither route owns; that move waits until the
    # import route is not being edited, and is said here rather than left as a silent oddity.
    responses={
        404: {
            "model": ErrorDetail,
            "description": (
                "No such document, no such format, or the document has no pass to export "
                "-- nothing has been segmented or imported yet."
            ),
        },
        409: {
            "model": ErrorDetail,
            "description": "This build can read that format but cannot write it.",
        },
        422: {
            "model": ErrorDetail,
            "description": (
                "The file was written and did not validate against the format's own schema, so "
                "nothing is returned (`source.format.export-validated`). A file that does not "
                "validate is a failure and no file."
            ),
        },
    },
)
async def export_document_page(
    doc_id: str,
    format_name: str,
    pass_id: str | None = Query(None, description="The pass to export; defaults to the working pass"),
    order_id: str | None = Query(None, description="A named reading order's id; defaults to the order as written"),
    reading_kind: str = Query("transcription", description="Which kind of reading to write"),
    db: Database = Depends(get_library_database),
) -> PageExportResponse:
    from fichero_server.page_export import ExportRefused  # on first use: off the app import (#7225)
    try:
        result = export_page(
            db, doc_id, format_name, pass_id=pass_id, order_id=order_id, reading_kind=reading_kind
        )
    except UnknownFormat as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FormatCannotWrite as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ExportRefused as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OrderIsOfAnotherPass as exc:
        # The same refusal the derived-text route sends, reaching HERE because this route passes
        # `order_id` through to `document_text`. Found by asking who ELSE calls that function with
        # an order, once the refusal existed: a `ValueError` nobody catches is a 500, so a caller
        # naming a mismatched order would have been told the engine broke — when the engine had
        # caught their mistake and could name the pass to ask for instead.
        #
        # 422 and not 404: the order exists and the pass exists. The PAIRING is what is wrong,
        # and a 404 would send someone looking for a missing thing.
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except InvalidExport as exc:
        # A file that does not validate is a failure and no file (`source.format.export-validated`).
        # 422, as `responses=` above has always DECLARED: it raised 500, which tells a person
        # "the app broke" when the truth is "this page cannot be written validly in this
        # format" -- and the sentence says why. The generated client saw an undeclared 500.
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return PageExportResponse(
        format=result.format,
        filename=result.filename,
        content=result.data.decode("utf-8"),
        choices=ExportChoicesOut(**result.choices.as_dict()),
        losses=[LossOut(what=loss.what, count=loss.count, why=loss.why) for loss in result.report.losses],
    )
