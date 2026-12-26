"""`kg.dates.page-numbers-are-not-dates` (#8586): a year comes from a dating context, never from a folio or page number."""

from __future__ import annotations

import pytest

from fichero_server.knowledge.date_context import year_in_dating_context, year_is_plausible
from fichero_server.workflows.tools.extract_svo_only import ground_date_items

#: A folio number at the page's edge beside a real date in the running text; invented names.
PAGE = "1912\nfol. 1913v\nEn la villa de Valdoro a tres de abril de 1769 pagó Matheo Roman diez pesos.\n 1914 \n"


@pytest.mark.parametrize("year,expected", [("1769", True), ("1912", False), ("1913", False), ("1914", False)])
def test_only_a_year_in_running_text_is_a_dating_context(year, expected):
    assert year_in_dating_context(year, PAGE) is expected


@pytest.mark.parametrize("text", ["f. 1769", "p. 1769", "pág. 1769", "n.º 1769", "No. 1769", "núm 1769", "Nr. 1769", "1769"])
def test_a_folio_page_or_catalogue_marker_or_a_number_alone_is_not_a_date(text):
    assert year_in_dating_context("1769", text) is False


def test_a_year_in_a_date_phrase_or_running_text_is_a_date():
    assert year_in_dating_context("1769", "a tres de abril de 1769 pagó") is True
    assert year_in_dating_context("1769", "Anno Domini 1769, die tertia") is True


def test_a_year_far_from_the_volumes_years_is_not_plausible_and_with_no_volume_years_anything_is():
    assert year_is_plausible(1769, [1768, 1769, 1770]) is True
    assert year_is_plausible(1912, [1768, 1769, 1770]) is False
    assert year_is_plausible(1912, []) is True


def test_the_dates_pass_keeps_only_the_real_date():
    rows = [{"date": "1912", "date_normalized": "1912"},
            {"date": "tres de abril de 1769", "date_normalized": "1769-04-03"}]
    kept = ground_date_items(rows, PAGE)
    assert [r["date_normalized"] for r in kept] == ["1769-04-03"]


def test_a_date_whose_year_is_off_the_volumes_period_is_dropped():
    page = "Matheo Roman pagó a tres de abril de 1912 diez pesos."
    rows = [{"date": "tres de abril de 1912", "date_normalized": "1912-04-03"}]
    assert ground_date_items(rows, page, volume_years=[1768, 1769, 1770]) == []
    assert ground_date_items(rows, page) == rows
