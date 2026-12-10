"""A month-precision date range ends on the month's real last day (#6767)."""
import datetime

import pytest

from fichero_server.workflows.tools._entity_writer import (
    EvidenceBasis,
    _range_from_date_text,
)


@pytest.mark.parametrize(
    "text, last",
    [
        ("1624-02", "1624-02-29"),
        ("1623-02", "1623-02-28"),
        ("1900-02", "1900-02-28"),
        ("2000-02", "2000-02-29"),
        ("1624-04", "1624-04-30"),
        ("1624-12", "1624-12-31"),
    ],
)
def test_a_month_ends_on_its_real_last_day(text, last):
    value = _range_from_date_text(text, basis=EvidenceBasis.asserted, source_document_id="d1")
    assert value.precision == "month"
    assert value.start == f"{text}-01"
    assert value.end == last
    datetime.date.fromisoformat(value.end)
