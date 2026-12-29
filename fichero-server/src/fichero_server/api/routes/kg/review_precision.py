"""The precision of each maker on what a person reviewed (`kg.teach.precision-from-review-decisions`, #5545, #7758).

One read route over `knowledge/review_precision.precision_by_maker`; its caller is the Models window's reviewed-names
view. The engine works the figures out; the app only shows them.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from fichero_server.api.main import get_library_database, whole_library_reader_only
from fichero_server.db import Database

router = APIRouter(dependencies=[Depends(whole_library_reader_only)], prefix="/kg")


class MakerPrecision(BaseModel):
    """One maker's decisions for one kind of name or statement: `precision` is None, and `status` says "not
    reviewed", when none of its work was reviewed; `note` is "of the reviewed, not of all"."""
    kind: str
    provider: Optional[str] = None
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    run_id: Optional[str] = None
    category: str
    verified: int = 0
    curated: int = 0
    rejected: int = 0
    merged: int = 0
    unreviewed: int = 0
    reviewed: int
    precision: Optional[float] = None
    status: str
    note: str


class ReviewPrecision(BaseModel):
    makers: list[MakerPrecision]


@router.get("/review-precision", response_model=ReviewPrecision)
def get_review_precision(db: Database = Depends(get_library_database)) -> ReviewPrecision:
    """Per maker (provider, model, prompt version) and per kind: how much of what a person reviewed they verified."""
    from fichero_server.knowledge.review_precision import precision_by_maker  # on first use: off the app import (#7225)

    return ReviewPrecision(makers=precision_by_maker(db))
