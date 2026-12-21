"""A double-year date is read only when its second year and month agree with the old-style convention (#8184)."""
from __future__ import annotations

import pytest

from fichero_server.histdate import parse_historical_date


@pytest.mark.parametrize("text", ["10 Feb 1723/4", "10 February 1723/24", "1 Jan 1699/00", "24 Mar 1723/4"])
def test_a_matching_suffix_in_january_to_march_is_read(text):
    assert parse_historical_date(text, year_start_march=True) is not None


@pytest.mark.parametrize("text", [
    "10 Feb 1723/9",    # the suffix contradicts the following year
    "10 Aug 1723/4",    # a summer date has no double year
    "25 Mar 1723/4",    # the year began on 25 March: no double year from then on
    "10 Feb 1723/25",
])
def test_a_contradictory_double_year_is_not_given_a_precise_date(text):
    assert parse_historical_date(text, year_start_march=True) is None
