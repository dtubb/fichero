"""A statement on a yardstick page is the person's key (`agent-setup.yardstick.extraction`): a run or an agent may
not curate it. The claim actions pass their ids through `person_only_on_the_yardstick`."""
from __future__ import annotations

from typing import Any

from fichero_server.actions.registry import ActionContext
from fichero_server.api.routes.document.content_representations import assert_a_person
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.training.held_out import yardstick_ids


def person_only_on_the_yardstick(db: Any, ctx: ActionContext, claim_ids: list[str]) -> list[str]:
    """`claim_ids` unchanged; `ChoiceNeedsAPerson` when `ctx` is not a person and one stands on a yardstick page."""
    if yard := set(yardstick_ids(db)):
        for claim_id in claim_ids:
            claim = db.get(KnowledgeClaim, claim_id)
            if claim is not None and claim.source_document_id in yard:
                assert_a_person(ctx, "a statement on a yardstick page")
    return claim_ids
