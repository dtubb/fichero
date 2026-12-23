"""An ALTO or PAGE import that brought text offers "this is ground truth" in its answer (#8342).

Found 2026-12-21: pages imported with their ALTO text were not counted as checked until each pass was marked one by
one. The import answer says the file's text can be marked, so the app asks once for the set; `ground_truth=true`
on the import (already there) marks it."""
from __future__ import annotations

from tests.unit.recipes.test_import_ground_truth import _import, folder  # noqa: F401  (fixture)
from tests.unit.training.test_kraken_training_set import _page


def test_an_import_with_text_offers_to_mark_it_ground_truth(client, db, tmp_path, folder):  # noqa: F811
    page = _page(db, tmp_path, "SM_NPQ_C01_001", folder, read_by=None)
    made = _import(client, page)
    assert made["readings"] > 0 and made["ground_truth"] is False
    assert made["ground_truth_offered"] is True


def test_an_import_already_marked_has_nothing_to_offer(client, db, tmp_path, folder):  # noqa: F811
    page = _page(db, tmp_path, "SM_NPQ_C01_001", folder, read_by=None)
    made = _import(client, page, ground_truth="true")
    assert made["ground_truth_offered"] is False
