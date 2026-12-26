"""One interface for every calendar: a converter to and from a Julian Day Number (#8482).

A date is written in some calendar; the JDN is the one pivot for sorting and comparing, so a
Hebrew date and a Julian date meet at an integer, never through a Gregorian string. Each calendar
is a ``Calendar`` (``to_jdn`` and ``from_jdn``) in ``CALENDARS``. The standard calendars come from
``convertdate`` (MIT; Reingold and Dershowitz, *Calendrical Calculations*), never hand-rolled.
A calendar no library has (regnal years, indictions, local eras) is data, not an entry here.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType

from convertdate import (
    bahai,
    coptic,
    french_republican,
    gregorian,
    hebrew,
    indian_civil,
    islamic,
    julian,
    persian,
)

from fichero_server.core.failure_text import MissingInWords

Parts = tuple[int, int, int]


@dataclass(frozen=True)
class Calendar:
    name: str
    to_jdn: Callable[[int, int, int], int]
    from_jdn: Callable[[int], Parts]


def _from_library(name: str, lib: ModuleType) -> Calendar:
    # convertdate counts JD from midnight (x.5); a JDN is the integer day that starts at x.5 - 0.5.
    def to_jdn(year: int, month: int, day: int) -> int:
        return int(lib.to_jd(year, month, day) + 0.5)

    def from_jdn(jdn: int) -> Parts:
        year, month, day = lib.from_jd(jdn - 0.5)
        return (int(year), int(month), int(day))

    return Calendar(name, to_jdn, from_jdn)


CALENDARS: dict[str, Calendar] = {
    c.name: c
    for c in (
        _from_library("gregorian", gregorian),
        _from_library("julian", julian),
        _from_library("hebrew", hebrew),
        _from_library("islamic", islamic),
        _from_library("french_republican", french_republican),
        _from_library("persian", persian),
        _from_library("coptic", coptic),
        _from_library("bahai", bahai),
        _from_library("indian_civil", indian_civil),
    )
}


def get_calendar(name: str) -> Calendar:
    """The calendar called ``name``; an unknown name is an error, never a Gregorian guess."""
    try:
        return CALENDARS[name]
    except KeyError:
        raise MissingInWords(f"unknown calendar {name!r}; known: {sorted(CALENDARS)}") from None


def to_jdn(calendar: str, year: int, month: int, day: int) -> int:
    return get_calendar(calendar).to_jdn(year, month, day)


def from_jdn(calendar: str, jdn: int) -> Parts:
    return get_calendar(calendar).from_jdn(jdn)


def convert(jdn_from: tuple[str, Parts], to_calendar: str) -> Parts:
    """A date in one calendar as the same day in another, through the JDN."""
    name, (y, m, d) = jdn_from
    return from_jdn(to_calendar, to_jdn(name, y, m, d))
