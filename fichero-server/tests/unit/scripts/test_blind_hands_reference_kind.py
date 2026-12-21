"""The reference of a figure (#7356, `hands.truth.reference-is-a-persons-or-says-so`,
`hands.truth.every-figure-says-its-reference`). Offline."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("blind_hands_reference", REPO_ROOT / "scripts" / "blind_hands" / "reference.py")
r = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(r)


def _page(pid, cer, *, lines=10, person=10, model=None, half="report"):
    return {"id": pid, "half": half, "lines": lines, "person_checked_lines": person, "reference_model": model, "cer": cer}


def test_a_page_every_line_of_which_a_person_checked_is_person_checked():
    assert r.reference_kind(_page("a", 0.1)) == "person-checked"


def test_a_half_corrected_page_is_not_person_checked():
    assert r.reference_kind(_page("a", 0.1, person=9)) == "unchecked"
    assert r.reference_kind(_page("a", 0.1, person=0, model="frontier-x")) == "model-checked"


def test_a_page_with_no_reference_at_all_is_refused_by_a_figure():
    with pytest.raises(r.ReferenceError, match="no checked reference"):
        r.figures([_page("a", 0.1, person=3)])


def test_a_model_checked_page_is_never_in_a_person_checked_mean():
    pages = [_page(f"p{i}", 0.1, half="report" if i % 2 else "fit") for i in range(10)]
    pages += [_page(f"m{i}", 0.9, person=0, model="frontier-x", half="report" if i % 2 else "fit") for i in range(10)]
    out = r.figures(pages)
    assert out["person-checked"]["value"] == pytest.approx(0.1)
    assert out["model-checked"]["value"] == pytest.approx(0.9)
    assert out["model-checked"]["name"] == "agreement"
    assert out["person-checked"]["name"] == "error"
    assert "all" not in out


def test_every_figure_carries_the_two_line_counts():
    pages = [_page(f"p{i}", 0.2, half="report" if i % 2 else "fit") for i in range(10)]
    fig = r.figures(pages)["person-checked"]
    assert (fig["person_checked_lines"], fig["model_checked_lines"]) == (100, 0)
    assert fig["reference_kind"] == "person-checked"


def test_below_the_floor_no_number_is_shown():
    pages = [_page(f"p{i}", 0.2, lines=3, person=3, half="report" if i % 2 else "fit") for i in range(4)]
    fig = r.figures(pages)["person-checked"]
    assert fig["value"] is None and fig["line"] == "not enough checked yet"


def test_a_hundred_decisions_or_five_pages_in_each_half_pass_the_floor():
    many = [_page("a", 0.2, lines=100, person=100)]
    assert r.figures(many)["person-checked"]["value"] == pytest.approx(0.2)
    five_each = [_page(f"p{i}", 0.2, lines=1, person=1, half="report" if i < 5 else "fit") for i in range(10)]
    assert r.figures(five_each)["person-checked"]["value"] == pytest.approx(0.2)
    four_report = [_page(f"p{i}", 0.2, lines=1, person=1, half="report" if i < 4 else "fit") for i in range(10)]
    assert r.figures(four_report)["person-checked"]["value"] is None


def test_the_mean_uses_the_report_half_only():
    pages = [_page(f"r{i}", 0.1, lines=20, person=20) for i in range(6)] + \
            [_page(f"f{i}", 0.9, lines=20, person=20, half="fit") for i in range(6)]
    assert r.figures(pages)["person-checked"]["value"] == pytest.approx(0.1)


def test_the_claim_report_refuses_a_model_checked_row():
    rows = [{"hand": "h", "reference_kind": "person-checked", "value": 0.1}]
    assert r.claim_rows(rows) == rows
    with pytest.raises(r.ReferenceError, match="model-checked"):
        r.claim_rows(rows + [{"hand": "g", "reference_kind": "model-checked", "value": 0.2}])
