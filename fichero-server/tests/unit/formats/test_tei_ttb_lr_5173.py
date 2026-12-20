"""TEI carries `ttb-lr` as its CSS hint, `writing-mode: vertical-lr` (#5173).

Spec: `languages-scripts-signs.md` -- `source.dir.ttb-lr`.

WHY: TEI's writer knew `vertical-rl` for `ttb` and nothing for `ttb-lr`, so a Mongolian page left
with its direction reported lost; and the reader took any `vertical` style for `ttb`, so a file
that says `vertical-lr` came in with its columns in the reverse order.
"""

from __future__ import annotations

import pytest

from fichero_server.formats import round_trip, write_page
from fichero_server.formats.harness import PageSegment, SourcePage

pytestmark = pytest.mark.source_model


def _page(direction: str) -> SourcePage:
    return SourcePage(
        producer="Fichero",
        image_name="p.jpg",
        image_size=(1000, 2000),
        segments=[
            PageSegment(kind="region", ref="r1", script="Mong", direction=direction,
                        polygon=[[0.1, 0.05], [0.9, 0.05], [0.9, 0.95], [0.1, 0.95]]),
            PageSegment(kind="line", ref="l1", parent_ref="r1", script="Mong", direction=direction,
                        polygon=[[0.1, 0.05], [0.2, 0.05], [0.2, 0.95], [0.1, 0.95]],
                        readings=[("transcription", "ᠮᠣᠩᠭᠣᠯ")]),
        ],
    )


def test_ttb_lr_is_written_as_vertical_lr():
    data, report = write_page("tei", _page("ttb-lr"))

    assert b"writing-mode: vertical-lr" in data
    assert "direction" not in report.lost


@pytest.mark.parametrize("direction", ["ttb-lr", "ttb"])
def test_either_vertical_direction_comes_back_as_it_left(direction):
    returned, report = round_trip("tei", _page(direction))

    # By position: TEI names its own zones, so a segment's ref does not survive.
    assert [(s.kind, s.direction) for s in returned.segments] == [("region", direction), ("line", direction)]
    assert "direction" not in report.lost
