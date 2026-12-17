"""Checks that go with the statement's shape (#7937): a reading needs its span, and a person is not goods.

Deterministic and the same for every source: nothing here reads a language, a genre or a corpus."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from fichero_server.knowledge._common import enum_value

NO_SPAN_RECORDED = "no span recorded"


def spans_missing(claim: Any) -> list[str]:
    """The parts of ``claim`` that carry a reading but have no span on the page.

    A reading is something Fichero derived: a role key, a calendar, a denial, a named speaker. Each needs the words
    it was read from."""
    have = {s.part for s in (claim.evidence_spans or [])}
    need: list[str] = []
    if claim.role:
        need.append(claim.role)
    if claim.calendar is not None or claim.date_as_written:
        need.append("date")
    if enum_value(claim.polarity) == "denied":
        need.append("polarity")
    if claim.speaker_entity_id or claim.speaker_name:
        need.append("speaker")
    if claim.amount is not None:
        need.append("amount")
    return [part for part in need if part not in have]


def refuse_ungrounded(claim: Any) -> None:
    """A new statement with a reading and no span is not grounded and is not written."""
    missing = spans_missing(claim)
    if missing:
        raise ValueError(f"statement is not grounded: no span for {', '.join(missing)}")


def span_status(claim: Any) -> str:
    """'no span recorded' for a stored statement that predates spans; else 'spans recorded'."""
    return "spans recorded" if claim.evidence_spans else NO_SPAN_RECORDED


def goods_only(claims: Iterable[Any]) -> list[Any]:
    """The input filter of a chain of holders or a sum of goods: a person a source lists among goods is dropped."""
    return [c for c in claims if not getattr(c, "listed_as_property", False)]
