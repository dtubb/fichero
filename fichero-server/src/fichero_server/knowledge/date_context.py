"""A year is a date only in a dating context (`kg.dates.page-numbers-are-not-dates`, #8586).

A four-digit number alone on a line, or right after a folio, page or catalogue marker, is a leaf or catalogue number
at the page's edge, not a year. A year also has to be plausible for the volume's period. The markers are data.
"""

from __future__ import annotations

import re

from fichero_server.knowledge.svo_quality import fold

#: Words (folded, without their dot) that put a number after them in the margin: folio, page, number, catalogue.
NUMBERING_MARKERS = frozenset(
    "f fol fols folio folios fo p pp pag pagina page pages no n nro num numero nr nr cat ms cod codex leaf".split()
)
#: How far from the volume's own years a year may lie and still be that volume's.
PERIOD_SLACK_YEARS = 50


def year_in_dating_context(year: str, page_text: str | None) -> bool:
    """Whether ``year`` is written on the page at least once as a year: not alone on its line, not after a numbering marker."""
    for line in (page_text or "").splitlines():
        for found in re.finditer(rf"(?<!\d){re.escape(year)}(?!\d)", line):
            if re.sub(r"[\W_]+", "", line.replace(year, "")) == "":
                continue  # the number is the whole line: a leaf or page number
            before = fold(line[: found.start()].replace("º", "").replace("°", "")).rstrip(" .:#-")
            marker = re.split(r"[^\w]+", before)[-1] if before else ""
            if marker in NUMBERING_MARKERS:
                continue
            return True
    return False


def year_is_plausible(year: int, volume_years: list[int]) -> bool:
    """A year within ``PERIOD_SLACK_YEARS`` of the volume's years; with no volume years, any year."""
    return not volume_years or min(volume_years) - PERIOD_SLACK_YEARS <= year <= max(volume_years) + PERIOD_SLACK_YEARS
