"""The experiment record, its hash and its validator (`mql.exp.record-is-complete`,
`mql.propose.validated-before-review`, #8125)."""
from __future__ import annotations

import dataclasses

import pytest

from fichero_server.training import experiment as ex


def _config(**over):
    base = dict(step="names", language="es", script="Latn", kind="configuration", model="m/x",
                model_revision="abc123", model_licence="Apache-2.0", prompt="Find names.",
                settings={"temperature": 0}, place="local", data_classes=("public",),
                estimated_cost=0.0, cost_cap=1.0)
    return ex.ExperimentRecord(**{**base, **over})


def _finetune(**over):
    base = dict(kind="fine-tune", trainer="spacy", seed=7, data_set="corrections-es", data_hash="d1")
    return _config(**{**base, **over})


def test_a_configuration_without_a_revision_is_refused_naming_the_field():
    with pytest.raises(ex.InvalidExperiment, match="model_revision"):
        ex.require_complete(_config(model_revision=""))


def test_a_fine_tune_without_a_data_hash_is_refused_naming_the_field():
    with pytest.raises(ex.InvalidExperiment, match="data_hash"):
        ex.require_complete(_finetune(data_hash=""))


def test_a_distil_without_a_teacher_set_is_refused():
    with pytest.raises(ex.InvalidExperiment, match="teacher_set_hash"):
        ex.require_complete(_finetune(kind="distil", teacher={"model": "t", "revision": "r"}))


def test_a_complete_record_is_accepted_and_the_hash_is_stable():
    ex.require_complete(_finetune())
    assert ex.record_hash(_finetune()) == ex.record_hash(_finetune())
    assert len(ex.record_hash(_finetune())) == 64


def test_the_hash_ignores_key_order_and_changes_with_the_dataset_or_a_setting():
    one = _config(settings={"a": 1, "b": 2})
    assert ex.record_hash(one) == ex.record_hash(_config(settings={"b": 2, "a": 1}))
    assert ex.record_hash(_finetune()) != ex.record_hash(_finetune(data_hash="d2"))
    assert ex.record_hash(_config()) != ex.record_hash(_config(settings={"temperature": 1}))
    assert ex.record_hash(_config()) != ex.record_hash(_config(language="la"))


def test_the_hash_does_not_depend_on_the_run_or_the_estimate():
    assert ex.record_hash(_config()) == ex.record_hash(_config(estimated_cost=0.5, place="local"))


@pytest.mark.parametrize("record, ran, word", [
    (_config(model_revision=""), set(), "model_revision"),
    (_config(), None, "already run"),
    (_config(model_licence="Proprietary"), set(), "licence"),
    (_config(estimated_cost=2.0), set(), "cap"),
    (_config(data_classes=("library",), place="huggingface-jobs"), set(), "library"),
])
def test_each_planted_proposal_is_refused_with_its_reason(record, ran, word):
    ran = {(record.cell, ex.record_hash(record))} if ran is None else ran
    reason = ex.refusal(record, ran)
    assert reason and word in reason


def test_a_hash_run_on_another_cell_is_not_a_repeat():
    record = _config()
    assert ex.refusal(record, {(("names", "la", "Latn"), ex.record_hash(record))}) is None


def test_a_valid_proposal_has_no_refusal_and_the_record_is_frozen():
    assert ex.refusal(_finetune(), set()) is None
    with pytest.raises(dataclasses.FrozenInstanceError):
        _config().model = "other"
