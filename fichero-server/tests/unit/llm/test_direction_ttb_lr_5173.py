"""`ttb-lr`: vertical lines whose columns advance left to right (#5173).

Spec: `languages-scripts-signs.md` -- `source.dir.ttb-lr` (ruled 2026-10-04).

WHY: `ttb` alone cannot say which way the columns of a vertical page advance. Chinese and Japanese
columns run right to left; Mongolian, Manchu and Phags-pa columns run left to right. With one value
for both, a Mongolian page is laid out with its columns in the reverse order, and a person who
states the right direction on a segment is refused. If this regresses, Set Up's own answer for a
Mongolian project (`ttb-lr`) is a value the write path refuses and the cascade never gives.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from fichero_server.api.routes.document.segment_inspect_rows import _choices
from fichero_server.llm.language_policy import (
    DIRECTIONS,
    SOURCE_DERIVED_FROM_SCRIPT,
    assert_known_direction,
    resolve_direction,
)
from fichero_server.api.routes.document.segments import estimated_cut, proposed_baseline
from fichero_server.media.layout_order import line_axis
from fichero_server.media.line_join import joined_baseline
from fichero_server.recipes.answers import default_direction

pytestmark = pytest.mark.source_model


def _holder(**kwargs) -> SimpleNamespace:
    kwargs.setdefault("direction", None)
    kwargs.setdefault("direction_meta", None)
    kwargs.setdefault("script", None)
    kwargs.setdefault("script_meta", None)
    return SimpleNamespace(**kwargs)


def test_the_write_path_accepts_ttb_lr():
    assert "ttb-lr" in DIRECTIONS
    assert_known_direction("ttb-lr")


@pytest.mark.parametrize("script", ["Mong", "Phag"])
def test_a_script_written_in_columns_left_to_right_derives_ttb_lr(script):
    resolved = resolve_direction(segment=_holder(script=script))

    assert resolved.language == "ttb-lr"
    assert resolved.source == SOURCE_DERIVED_FROM_SCRIPT
    assert resolved.level is None
    assert script in resolved.basis


def test_a_stated_direction_wins_over_the_script():
    resolved = resolve_direction(segment=_holder(script="Mong", direction="ltr"))

    assert resolved.language == "ltr"


def test_a_mongolian_page_of_columns_is_not_read_as_chinese_columns():
    """The shape of the lines says "vertical"; it does not say which way the columns advance."""
    resolved = resolve_direction(segment=_holder(script="Mong"), lines_are_vertical=True)

    assert resolved.language == "ttb-lr"


def test_han_columns_still_derive_ttb_and_han_alone_left_to_right():
    assert resolve_direction(segment=_holder(script="Hani"), lines_are_vertical=True).language == "ttb"
    assert resolve_direction(segment=_holder(script="Hani")).language == "ltr"


def test_set_up_answers_the_same_direction_the_cascade_derives():
    assert default_direction("Mong") == "ttb-lr"
    assert default_direction("Phag") == "ttb-lr"
    assert default_direction("Hani") == "ttb"


def test_a_line_of_either_vertical_direction_runs_top_to_bottom():
    assert line_axis("ttb-lr") == "ttb"
    assert line_axis("ttb") == "ttb"
    assert line_axis("rtl") == "rtl"
    assert line_axis(None) is None


def test_a_proposed_baseline_runs_down_the_middle_of_a_ttb_lr_line():
    rect = [0.4, 0.2, 0.1, 0.6]

    assert proposed_baseline(rect, "ttb-lr") == proposed_baseline(rect, "ttb")
    assert proposed_baseline(rect, "ttb-lr") != proposed_baseline(rect, "ltr")


def test_a_ttb_lr_line_is_cut_across_its_height():
    rect = [0.4, 0.2, 0.1, 0.6]

    assert estimated_cut(rect, 0.25, "ttb-lr") == estimated_cut(rect, 0.25, "ttb")
    assert estimated_cut(rect, 0.25, "ttb-lr") != estimated_cut(rect, 0.25, "ltr")


def test_joined_ttb_lr_baselines_run_down_the_page_however_each_was_drawn():
    drawn_upward, drawn_downward = [[0.5, 0.4], [0.5, 0.1]], [[0.5, 0.5], [0.5, 0.9]]

    joined = joined_baseline([drawn_upward, drawn_downward], "ttb-lr")

    assert joined == [[0.5, 0.1], [0.5, 0.4], [0.5, 0.5], [0.5, 0.9]]


def test_the_inspector_offers_it_in_words():
    labels = {choice.value: choice.label for choice in _choices("direction", {}, [])}

    assert labels["ttb-lr"] == "Top to Bottom, Columns Left to Right"
