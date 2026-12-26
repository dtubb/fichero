"""An A/B names exactly two readers and only those two are run (#8278).

WHY: naming two readers used to add them to the automatic selection (every eligible Kraken reader, a reader of each
other kind) and to ask the vision ones at every granularity. A person comparing A with B wants A and B on the same
pages and nothing else. Through the route Set Up calls; Kraken faked at its seam, no network.
"""
from __future__ import annotations

import pytest
from fichero_server.recipes import bakeoff
from tests.unit.recipes.test_bakeoff_contenders_5660 import apple_here  # noqa: F401  (fixture)
from tests.unit.recipes.test_bakeoff_readers import (  # noqa: F401  (fixtures)
    MEDIEVAL,
    PPOCR,
    _corrected,
    _run,
    _set_up,
    folder,
    homes,
    readers,
)


def _ground(db, tmp_path, folder):
    for i in (1, 2, 3):
        _corrected(db, tmp_path, f"SM_NPQ_C01_00{i}", folder)


def test_with_six_eligible_readers_exactly_the_two_named_are_run(client, db, tmp_path, folder, readers,  # noqa: F811
                                                                  apple_here, with_material):  # noqa: F811
    _set_up(client)
    _ground(db, tmp_path, folder)

    _, everyone = _run(client, db)
    assert len(everyone["rows"]) >= 6

    _, done = _run(client, db, named=[PPOCR, MEDIEVAL], exact=True)

    assert {r["card"] for r in done["rows"]} == {PPOCR, MEDIEVAL}
    assert all(r["measured"] for r in done["rows"])


@pytest.mark.parametrize("named", [[], [PPOCR], [PPOCR, MEDIEVAL, "kraken:hf/other@unpinned"]])
def test_exact_needs_two_named_readers(client, db, tmp_path, folder, readers, with_material, named):  # noqa: F811
    _set_up(client)
    _ground(db, tmp_path, folder)
    r = client.post("/api/recipes/project/bakeoffs", json={"named": named, "exact": True})
    assert r.status_code == 422, r.text
    assert "two" in r.json()["detail"]
