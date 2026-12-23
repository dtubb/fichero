"""A finished evaluation writes what it measured into each reader's card (#8342): the script, language and hand the
pages are, the seconds and cost of every page, and a warning when the pages may be in the reader's training data.

Run through the bake-off as the scheduler runs it, with Kraken faked at its seam (as `test_bakeoff_readers` does)."""
from __future__ import annotations

from fichero_server.training import evaluation
from tests.unit.recipes.test_bakeoff_readers import (  # noqa: F401  (fixtures)
    MEDIEVAL,
    PPOCR,
    READER_IDS,
    _corrected,
    _run,
    _set_up,
    folder,
    homes,
    no_apple_vision,
    readers,
)


def _evaluated(client, db, tmp_path, folder, *, name_of_pages="SM_NPQ_C01"):  # noqa: F811
    _set_up(client)
    for i in (1, 2, 3):
        _corrected(db, tmp_path, f"{name_of_pages}_00{i}", folder)
    _run(client, db)
    return evaluation.model_evaluations(READER_IDS[MEDIEVAL], "kraken")[-1]


def test_the_card_keeps_the_script_language_and_hand_of_the_pages(client, db, tmp_path, folder, readers, with_material):  # noqa: F811
    entry = _evaluated(client, db, tmp_path, folder)
    assert entry["scope"] == {"scripts": ["Latn"], "languages": ["es"], "hands": []}


def test_the_card_keeps_seconds_and_cost_of_every_page(client, db, tmp_path, folder, readers, with_material):  # noqa: F811
    entry = _evaluated(client, db, tmp_path, folder)
    assert len(entry["per_page"]) == 3
    for page in entry["per_page"]:
        assert isinstance(page["seconds"], float) and page["seconds"] >= 0
        assert page["cost_usd"] == 0.0  # a reader on this Mac costs nothing
    assert entry["cost_usd"] == {"total": 0.0, "per_page": 0.0}


def test_pages_that_may_be_in_the_training_data_are_warned_about(client, db, tmp_path, folder, readers, with_material):  # noqa: F811
    """CATMuS includes CREMMA: scoring it on CREMMA pages measures what it saw."""
    entry = _evaluated(client, db, tmp_path, folder, name_of_pages="CREMMA_Medieval")
    assert "CREMMA" in entry["leakage"][0] and "training" in entry["leakage"][0]
    other = evaluation.model_evaluations(READER_IDS[PPOCR], "kraken")[-1]
    assert other.get("leakage") is None


def test_pages_from_elsewhere_carry_no_leakage_warning(client, db, tmp_path, folder, readers, with_material):  # noqa: F811
    entry = _evaluated(client, db, tmp_path, folder)
    assert entry.get("leakage") is None


def test_a_reader_on_this_mac_costs_nothing_and_a_cloud_call_is_priced_or_unknown():
    from fichero_server.models.compute_requests import EvaluationCandidate

    kraken = EvaluationCandidate(model="kraken-catmus-medieval", reader="kraken")
    assert evaluation.page_cost(kraken, []) == 0.0
    cloud = EvaluationCandidate(model="no-such-model-8342", reader="vision", provider="openrouter")
    assert evaluation.page_cost(cloud, []) is None  # nothing priced: unknown, not zero


def test_a_cost_with_a_page_unknown_is_unknown():
    assert evaluation.cost_summary([{"cost_usd": 0.5}, {"cost_usd": 1.5}]) == {"total": 2.0, "per_page": 1.0}
    assert evaluation.cost_summary([{"cost_usd": 0.5}, {"cost_usd": None}]) is None


def test_leakage_names_the_dataset_the_pages_say_they_are_from():
    found = evaluation.leakage_warnings("kraken-catmus-medieval", ["page 1"], ["CREMMA-Medieval"])
    assert len(found) == 1 and "CREMMA" in found[0]
    assert evaluation.leakage_warnings("kraken-zenodo-21788410", ["page 1"], ["CREMMA-Medieval"]) == []
    assert evaluation.leakage_warnings("kraken-catmus-medieval", ["page 1"], ["other-set"]) == []
