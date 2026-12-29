"""#8641: the per-area review batch. Its trigger (N landed steps, or a day with one) and the tags its findings carry."""
import pytest

from fichero_builder import review_batch


def test_five_landed_steps_make_an_area_batch_due_and_four_do_not():
    assert review_batch.batch_due(5, 0.0) and review_batch.batch_due(6, 1.0)
    assert not review_batch.batch_due(4, 1.0), "four steps and under a day: no batch yet"


def test_a_day_with_a_landed_step_makes_a_batch_due_below_n():
    assert review_batch.batch_due(1, 24.0), "once a day per active area"
    assert not review_batch.batch_due(1, 23.9)


def test_an_area_with_no_landed_step_is_never_due_however_long_it_waited():
    assert not review_batch.batch_due(0, 500.0), "nothing landed since the last batch: nothing to review"


def test_batch_steps_defaults_to_five_and_a_bad_value_refuses():
    assert review_batch.batch_steps({}) == 5
    assert review_batch.batch_steps({"review": {"batch_steps": 3}}) == 3
    for bad in (0, -1, "5", 2.5):
        with pytest.raises(ValueError):
            review_batch.batch_steps({"review": {"batch_steps": bad}})


def test_a_finding_carries_one_of_the_five_tags_and_any_other_refuses():
    assert review_batch.TAGS == ("bug", "hygiene", "speed", "test", "design")
    assert review_batch.check_tag("speed") == "speed"
    with pytest.raises(ValueError):
        review_batch.check_tag("style")
