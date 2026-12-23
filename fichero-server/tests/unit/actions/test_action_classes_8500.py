"""Every registered action has exactly one class, from one table: `audit.every-action-has-one-class`
(docs/contributor_manual/specs/harness/audited-action-layer.md, #8500).

WHY: the agent door grants classes (read, propose, run), never single actions, and protected always needs the
person. An action nobody classed would be either silently open to agents or silently shut; the guard makes the
author of each new write decide.
"""

from __future__ import annotations

import pytest

from fichero_server.actions import action_classes
from fichero_server.actions.action_classes import ActionClass, Unclassified, action_class
from fichero_server.actions.registry import ActionRegistration, registry


@pytest.fixture(scope="module")
def every_action() -> list[ActionRegistration]:
    import fichero_server.api.main  # noqa: F401  registers every route module's actions

    regs = registry.all()
    assert len(regs) >= 400, f"only {len(regs)} actions registered: the guard has gone blind"
    return regs


def test_every_registered_action_has_exactly_one_class(every_action):
    unreached = []
    for reg in every_action:
        try:
            assert action_class(reg) in set(ActionClass)
        except Unclassified:
            unreached.append(reg.name)
    assert not unreached, f"class these actions in fichero_server/actions/action_classes.py: {unreached}"


def test_the_named_sets_name_only_real_actions_and_never_overlap(every_action):
    names = {reg.name for reg in every_action}
    sets = {"PROTECTED": action_classes.PROTECTED, "PROPOSE": action_classes.PROPOSE, "RUN": action_classes.RUN}
    for label, named in sets.items():
        assert named <= names, f"{label} names actions that are not registered: {sorted(named - names)}"
    assert not action_classes.PROTECTED & action_classes.PROPOSE
    assert not action_classes.PROTECTED & action_classes.RUN
    assert not action_classes.PROPOSE & action_classes.RUN


def test_owner_only_and_the_persons_stops_are_protected(every_action):
    by_name = {reg.name: reg for reg in every_action}
    for reg in every_action:
        if reg.owner_only:
            assert action_class(reg) is ActionClass.PROTECTED, reg.name
    # The person's stops: merging, accepting, marking ground truth, keys, caps, deleting for good, the outside bridge.
    for name in ("entity.merge", "review.accept", "reading.ground_truth", "page.mark_checked", "provider.set_api_key",
                 "run.change_cap", "document.purge", "mcp.call_tool", "rights.set"):
        assert action_class(by_name[name]) is ActionClass.PROTECTED, name


def test_reads_proposals_and_runs_land_where_the_door_expects(every_action):
    by_name = {reg.name: reg for reg in every_action}
    assert action_class(by_name["entity.list"]) is ActionClass.READ
    assert action_class(by_name["research.task.create"]) is ActionClass.PROPOSE
    assert action_class(by_name["workflow.run"]) is ActionClass.RUN
    assert action_class(by_name["entity.update"]) is ActionClass.RUN  # undoable


def test_an_unnamed_write_that_is_not_undoable_fails_the_guard():
    """Self-test: a synthesised new write with no class is caught, not defaulted."""
    from pydantic import BaseModel

    class _P(BaseModel):
        pass

    reg = ActionRegistration(name="zz.brand_new_write", params_model=_P, execute=lambda *a: None, domains=["zz"])
    with pytest.raises(Unclassified, match="zz.brand_new_write"):
        action_class(reg)
