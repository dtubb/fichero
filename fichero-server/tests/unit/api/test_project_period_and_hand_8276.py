"""source.recipe.every-step-draws-on-the-source (#8276): period and hand join the project's facts; place does not."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models.source_declarations import PROJECT_FACT_KEYS, project_facts
import fichero_server.api.routes.document.source_settings  # noqa: F401

pytestmark = pytest.mark.source_model


def _person() -> ActionContext:
    return ActionContext(actor="historian", is_bootstrap=True)


def test_the_project_facts_are_the_five_and_never_place():
    assert PROJECT_FACT_KEYS == ("language", "script", "direction", "period", "hand")


@pytest.mark.parametrize("key,value", [("period", "1250"), ("hand", "gothic bookhand")])
def test_a_project_states_and_clears_a_period_or_a_hand(db, key, value):
    registry.invoke(db, "source_setting.set", {"level": "project", "key": key, "value": value}, _person())
    assert getattr(project_facts(db), key) == value
    registry.invoke(db, "source_setting.clear", {"level": "project", "key": key}, _person())
    assert getattr(project_facts(db), key) is None


@pytest.mark.parametrize("key", ["period", "hand"])
def test_a_period_or_a_hand_is_a_project_fact_only(db, key):
    with pytest.raises(HTTPException) as raised:
        registry.invoke(db, "source_setting.set", {"level": "node", "target_id": "x", "key": key, "value": "v"}, _person())
    assert raised.value.status_code == 422


def test_place_is_refused_as_a_project_fact(db):
    with pytest.raises(HTTPException) as raised:
        registry.invoke(db, "source_setting.set", {"level": "project", "key": "place", "value": "Bavaria"}, _person())
    assert raised.value.status_code == 422


def test_stating_only_a_period_leaves_the_language_cascade_to_the_app_policy(db):
    registry.invoke(db, "source_setting.set", {"level": "project", "key": "period", "value": "1250"}, _person())
    assert project_facts(db).states_nothing
