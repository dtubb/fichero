"""The expert read's checks in code, the placement onto line boxes and the reproducible pass (#9538,
`step.read-a-page.expert-read-checks`, `step.read-a-page.expert-read-reproducible`)."""

from __future__ import annotations

from decimal import Decimal

from fichero_server.recipes import expert_read as er

PIN = {"cloud": "anthropic", "model": "claude-opus-5-5", "version": "2026-12-01"}


def _page():
    return [
        {
            "text": "6 yds cloth at 2s",
            "kind": "item",
            "quantity": "6",
            "rate": "2",
            "amount": "12",
        },
        {
            "text": "3 yds linen at 1s",
            "kind": "item",
            "quantity": "3",
            "rate": "1",
            "amount": "3",
        },
        {"text": "sum", "kind": "total", "amount": "15"},
    ]


def _boxes(n):
    return [{"id": f"b{i}"} for i in range(n)]


def test_clean_page_has_no_flags():
    lines = er.number_lines(_page())
    assert er.check_page(lines) == []
    assert [line["n"] for line in lines] == [1, 2, 3]


def test_a_line_product_that_does_not_add_up_flags_that_line():
    page = _page()
    page[1]["amount"] = "4"
    flags = er.check_page(er.number_lines(page))
    assert [(f["n"], f["check"]) for f in flags if f["check"] == "product"] == [
        (2, "product")
    ]


def test_a_page_total_that_does_not_add_up_flags_the_total_line():
    page = _page()
    page[2]["amount"] = "16"
    flags = er.check_page(er.number_lines(page))
    assert [(f["n"], f["check"]) for f in flags] == [(3, "page-total")]


def test_a_carried_total_must_match_the_next_pages_brought_forward():
    one = er.number_lines(
        _page() + [{"text": "carried", "kind": "carried", "amount": "15"}]
    )
    good = er.number_lines([{"text": "brought", "kind": "brought", "amount": "15"}])
    bad = er.number_lines([{"text": "brought", "kind": "brought", "amount": "14"}])
    assert er.check_carried(one, good) == []
    assert [(f["n"], f["check"]) for f in er.check_carried(one, bad)] == [
        (4, "carried-total")
    ]


def test_every_line_lands_on_a_box_and_an_extra_line_is_flagged():
    lines = er.number_lines(_page())
    placed, flags = er.place_on_boxes(lines, _boxes(2))
    assert [line.get("box") for line in placed] == ["b0", "b1", None]
    assert [(f["n"], f["check"]) for f in flags] == [(3, "no-box")]


def test_amounts_are_exact_decimals():
    page = [
        {"text": "x", "kind": "item", "quantity": "3", "rate": "0.1", "amount": "0.3"}
    ]
    assert er.check_page(er.number_lines(page)) == []
    assert er.money("0.3") == Decimal("0.3")


def test_an_unreadable_figure_flags_the_line_and_never_raises():
    page = _page()
    page[0]["amount"] = "1?"
    flags = er.check_page(er.number_lines(page))
    assert (1, "figure") in [(f["n"], f["check"]) for f in flags]


def test_the_pass_is_labelled_and_a_rerun_gives_the_same_pass():
    inputs = {"image": b"img", "boxes": _boxes(3), "prompt": "read it", "model": PIN}
    a = er.build_pass(_page(), _boxes(3), inputs, PIN, recipe_version="3")
    b = er.build_pass(_page(), _boxes(3), inputs, PIN, recipe_version="3")
    assert a == b
    assert a["label"] == "expert read"
    assert a["model"] == PIN and a["recipe_version"] == "3"
    assert set(a["input_hashes"]) == {"image", "boxes", "prompt", "model"}
    assert all(len(h) == 64 for h in a["input_hashes"].values())


def test_a_changed_input_changes_its_hash_only():
    base = {"image": b"img", "boxes": _boxes(3), "prompt": "read it", "model": PIN}
    other = {**base, "prompt": "read it again"}
    a = er.input_hashes(base)
    b = er.input_hashes(other)
    assert [k for k in a if a[k] != b[k]] == ["prompt"]


def test_a_failing_check_is_in_the_pass_with_its_line_marked_for_review():
    page = _page()
    page[2]["amount"] = "16"
    p = er.build_pass(
        page,
        _boxes(3),
        {"image": b"i", "boxes": [], "prompt": "p", "model": PIN},
        PIN,
        recipe_version="1",
    )
    assert [line["n"] for line in p["lines"] if line["review"]] == [3]
    assert p["flags"][0]["check"] == "page-total"
