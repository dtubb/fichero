"""A person's verdict on a stored link prediction, as audited actions (`audit.every-mutating-route-uses-the-registry`, #4831).

`pykeen.verify_prediction` records the verdict and notes; `pykeen.restore_prediction` is its inverse. The route is
`PATCH /api/kg/pykeen/stored/{prediction_id}/verify` (`api/routes/kg/pykeen.py`).
"""

from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.knowledge.pykeen_inference import StoredPrediction, get_inference


class VerifyPredictionRequest(BaseModel):
    verified: bool
    notes: str | None = None


class VerifyPredictionParams(VerifyPredictionRequest):
    prediction_id: str


class RestorePredictionParams(BaseModel):
    """Params for `pykeen.restore_prediction`: the stored prediction as it was, the idiom of `pykeen.restore_review`."""

    snapshot: dict


@action("pykeen.restore_prediction", RestorePredictionParams, domains=["claim"], undoable=False)
def _action_restore_prediction(
    db: Database, params: RestorePredictionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    restored = StoredPrediction.model_validate(params.snapshot)
    get_inference().store_prediction(restored)
    after = restored.model_dump(mode="json")
    return after, ChangeSpec(domains=["claim"], target_ids=[restored.prediction_id], after=after)


def _invert_verify_prediction(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not before:
        return None
    return ("pykeen.restore_prediction", {"snapshot": before})


@action(
    "pykeen.verify_prediction",
    VerifyPredictionParams,
    domains=["claim"],
    undoable=True,
    invert=_invert_verify_prediction,
)
def _action_verify_prediction(
    db: Database, params: VerifyPredictionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """A person's verdict and notes on a stored prediction. The prediction lives in the PyKEEN inference store the engine
    process holds, not in the library; its audit row holds the verdict before and after."""
    inference = get_inference()
    prediction = inference.get_prediction(params.prediction_id)
    if prediction is None:
        raise HTTPException(status_code=404, detail=f"Prediction {params.prediction_id} not found")
    before = prediction.model_dump(mode="json")
    prediction.verified = params.verified
    if params.notes:
        prediction.notes = params.notes
    inference.store_prediction(prediction)
    after = prediction.model_dump(mode="json")
    return after, ChangeSpec(domains=["claim"], target_ids=[prediction.prediction_id], before=before, after=after)
