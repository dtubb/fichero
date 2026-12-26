"""The audited action that queues the spaCy names tagger (`kg.teach.spacy-trained-on-this-mac`, #8125)."""
from __future__ import annotations

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, started_by_for
from fichero_server.db import Database
from fichero_server.training import spacy_names_local
from fichero_server.training.spacy_names_local import TrainNamesHereRequest


@action("training.start_names_here", TrainNamesHereRequest, domains=["job"], undoable=False)
def _action_start_names_here(db: Database, params: TrainNamesHereRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Train on the whole names set (the pages checked for names), so no page scope is read; a set too small to
    teach the tagger is refused in words."""
    started = spacy_names_local.start(db, params, started_by=started_by_for(ctx))
    return started, ChangeSpec(domains=["job"], target_ids=[started["job_id"]],
                               after={"job_id": started["job_id"], "kind": spacy_names_local.KIND},
                               emit_type="job.created")
