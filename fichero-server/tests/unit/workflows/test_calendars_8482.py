"""#8482: every calendar converts through one JDN interface."""

from __future__ import annotations

import pytest

from fichero_server.knowledge import calendars
from fichero_server.histdate import gregorian_to_jdn, jdn_to_gregorian


@pytest.mark.parametrize(
    ("calendar", "parts"),
    [
        ("gregorian", (1794, 7, 30)),
        ("julian", (1752, 9, 2)),
        ("islamic", (1420, 9, 24)),
        ("hebrew", (5784, 7, 1)),
        ("french_republican", (2, 11, 12)),
        ("persian", (1403, 1, 1)),
        ("coptic", (1740, 5, 5)),
    ],
)
def test_a_date_round_trips_through_the_jdn(calendar, parts):
    jdn = calendars.to_jdn(calendar, *parts)
    assert calendars.from_jdn(calendar, jdn) == parts


def test_gregorian_agrees_with_the_histdate_pivot():
    assert calendars.to_jdn("gregorian", 2000, 1, 1) == gregorian_to_jdn(2000, 1, 1) == 2451545
    assert calendars.from_jdn("gregorian", 2451545) == jdn_to_gregorian(2451545)


def test_julian_runs_ten_days_behind_in_the_1580s_and_thirteen_in_1900():
    # 5 Oct 1582 (Julian) is 15 Oct 1582 (Gregorian): the same JDN, the date ten days apart.
    assert calendars.convert(("julian", (1582, 10, 5)), "gregorian") == (1582, 10, 15)
    assert calendars.convert(("julian", (1900, 2, 29)), "gregorian") == (1900, 3, 13)


def test_thermidor_an_ii_is_30_july_1794_in_any_calendar():
    assert calendars.convert(("french_republican", (2, 11, 12)), "gregorian") == (1794, 7, 30)
    assert calendars.convert(("gregorian", (1794, 7, 30)), "french_republican") == (2, 11, 12)


def test_a_hijri_date_meets_a_gregorian_one_at_the_jdn():
    assert calendars.convert(("islamic", (1420, 9, 24)), "gregorian") == (2000, 1, 1)


def test_an_unknown_calendar_is_an_error_not_a_gregorian_guess():
    with pytest.raises(KeyError, match="unknown calendar"):
        calendars.to_jdn("klingon", 1, 1, 1)
