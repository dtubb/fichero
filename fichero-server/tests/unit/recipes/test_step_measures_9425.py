"""#9425: the measure of a step that had none. Find regions: IoU/F1 against checked regions."""
from fichero_server.recipes.step_measures import region_scores


def test_regions_match_by_iou_one_to_one():
    checked = [[0, 0, 10, 10], [20, 0, 10, 10], [40, 0, 10, 10]]
    found = [[0, 0, 10, 10], [21, 0, 10, 10], [100, 100, 5, 5], [0, 0, 10, 10]]
    got = region_scores(found, checked)
    # two matched (the duplicate of the first cannot match twice); 2 of 4 found, 2 of 3 checked
    assert got["matched"] == 2 and got["found"] == 4 and got["checked"] == 3
    assert got["precision"] == 0.5 and round(got["recall"], 4) == 0.6667
    assert round(got["f1"], 4) == 0.5714
    assert round(got["mean_iou"], 4) == round((1 + 9 / 11) / 2, 4)


def test_no_checked_regions_is_not_measured_never_zero():
    got = region_scores([[0, 0, 1, 1]], [])
    assert got["f1"] is None and got["precision"] is None and got["recall"] is None
    assert "no checked regions" in got["why"]


def test_checked_but_nothing_found_is_zero_recall():
    got = region_scores([], [[0, 0, 1, 1]])
    assert got["recall"] == 0.0 and got["f1"] == 0.0 and got["precision"] is None
