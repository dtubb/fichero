"""`kg.teach.names-scorer` (#5545): a perfect, a boundary-off-by-one, a wrong-kind and an empty prediction each give
their known figures; a kind with few checked mentions reads too few; the noise band is the spread over splits."""
from __future__ import annotations

from fichero_server.knowledge.names_scorer import TOO_FEW, noise_band, score_names

# one page of 20 person names, each 3 characters wide at 10-character steps
PERSON = [(i * 10, i * 10 + 3, "person") for i in range(20)]
CHECKED = {"p": PERSON + [(300, 305, "place")] * 1 + [(310, 315, "place"), (320, 325, "place"), (330, 335, "place"),
                                                         (340, 345, "place")]}


def _strict(result, kind="person"):
    return result["per_kind"][kind]["strict"]


def test_a_perfect_prediction_scores_one():
    result = score_names(CHECKED, CHECKED)
    assert _strict(result)["precision"] == _strict(result)["recall"] == _strict(result)["f1"] == 1.0
    assert result["per_kind"]["person"]["checked"] == 20
    assert result["ranking_f1"] == 1.0


def test_an_off_by_one_boundary_is_strictly_wrong_and_overlap_right():
    moved = {"p": [(s, e + 1, k) for s, e, k in PERSON]}
    result = score_names({"p": PERSON}, moved)
    assert _strict(result)["f1"] == 0.0
    assert result["per_kind"]["person"]["overlap"]["f1"] == 1.0


def test_a_wrong_kind_is_wrong_in_both_readings():
    result = score_names({"p": PERSON}, {"p": [(s, e, "place") for s, e, _ in PERSON]})
    assert _strict(result)["recall"] == 0.0
    assert result["per_kind"]["person"]["overlap"]["recall"] == 0.0


def test_an_empty_prediction_has_no_precision_and_no_recall():
    result = score_names({"p": PERSON}, {})
    assert _strict(result)["precision"] is None and _strict(result)["recall"] == 0.0 and _strict(result)["f1"] == 0.0


def test_a_kind_with_five_mentions_reads_too_few_and_is_not_ranked_on():
    result = score_names(CHECKED, {"p": PERSON})  # places all missed
    place = result["per_kind"]["place"]
    assert place["checked"] == 5 and place["judged"] is False and place["reading"] == TOO_FEW
    assert result["ranking_f1"] == 1.0  # only the judged kind counts
    assert result["overall"]["checked"] == 25


def test_the_noise_band_is_the_spread_over_the_splits():
    assert abs(noise_band([0.50, 0.55, 0.52]) - 0.05) < 1e-9 and noise_band([0.5]) == 0.0
