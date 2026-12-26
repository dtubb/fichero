"""One class per registered action: read, propose, run or protected (`audit.every-action-has-one-class`, #8500).

The agent door (`security/agent_door.py`) grants classes, never single actions; protected always needs the person.
The table decides in this order, and an action it does not reach raises :class:`Unclassified`, so the author of a new
write classes it here (the guard is `tests/unit/actions/test_action_classes_8500.py`):

1. owner-only -> protected;
2. read-only -> read;
3. named in :data:`PROTECTED` -> protected (the person's stops: accepting, merging, judging, marking ground truth,
   rights, keys, caps, settings of the engine, deleting for good, moving between machines or folders on disk);
4. named in :data:`PROPOSE` -> propose (the agent's own record or a proposal, outside every count);
5. undoable -> run (reversible through the one undo route);
6. named in :data:`RUN` -> run (a job start, cancel or retry, a rebuild, or the inverse an undo replays).
"""

from __future__ import annotations

from enum import Enum

from fichero_server.actions.registry import ActionRegistration


class ActionClass(str, Enum):
    READ = "read"
    PROPOSE = "propose"
    RUN = "run"
    PROTECTED = "protected"


class Unclassified(LookupError):
    """An action the table does not reach: class it in this module."""


PROTECTED: frozenset[str] = frozenset({
    # Accepting, judging and merging are the person's (research.ops.stops.five-are-the-persons).
    "review.accept", "review.reject", "review.restore_pair", "finddocs.accept", "image.accept_proposal",
    "segment.match_accept", "segment.match_reject", "check.verdict", "claim.transition", "claim.batch_transition",
    "claim.batch_curation", "entity.batch_curation", "pykeen.decide_review", "pykeen.verify_prediction",
    "kg.predictions.apply", "entity.merge", "claim.merge", "annotation.merge", "try.adopt", "try.unadopt",
    # Ground truth is never marked by a model (truth.mark.never-by-a-model).
    "reading.ground_truth", "segment.ground_truth", "segment.pass_ground_truth", "page.mark_checked",
    "page.unmark_checked", "page.restore_checked",
    # Rights, keys, providers, caps and where pages may go.
    "rights.set", "rights.set_many", "rights.withdraw", "rights.withdraw_many", "rights.restore", "rights.restore_many",
    "provider.set_api_key", "provider.update_ref", "provider.delete_ref", "provider.restore_ref", "run.change_cap",
    "project.allow_cloud", "cloud.accept_unpriced", "device.list", "device.revoke",
    # Settings of the engine and the project as a whole.
    "search.change_embedding_model", "search.set_embedding_model", "training.make_model_global",
    "background.mode", "background.pause", "activity.pause_all", "activity.continue_all", "activity.stop_all",
    "source_setting.set", "source_setting.clear", "units.set_conversion",
    # Deleting for good, emptying, bulk pruning.
    "document.purge", "document.empty_trash", "document.list_trash", "document.cleanup_orphans", "activity.delete",
    "activity.cleanup", "kg.claim_rule.delete_many", "kg.entity_rule.delete_many", "claim.prune_trivial",
    "entity.purge_nlp_draft", "set.delete",
    # Moving between machines, projects and folders on disk.
    "document.transfer", "document.transfer_in", "document.transfer_out", "document.transfer_to_machine",
    "document.untransfer", "document.copy_into_project", "document.uncopy_from_project", "sync.follow", "sync.intake",
    "sync.mode", "sync.tie", "sync.untie", "sync.arrange", "sync.remove_duplicates", "folder.promote_catalogue",
    "folder.unpromote_catalogue", "import.upload_file", "iiif.import", "format.import",
})

PROPOSE: frozenset[str] = frozenset({
    # The agent's own planning records and memory.
    "research.project.create", "research.project.update", "research.plan.create", "research.plan.update",
    "research.task.create", "research.task.update", "research.step.create", "research.step.update",
    "research.note.create", "research.note.update", "research.checklist.create", "research.checklist.update",
    "research.source.create", "agent_memory.create", "agent_memory.update",
    # Proposals the person accepts or rejects.
    "segment.match_propose", "kg.comment.add",
})

RUN: frozenset[str] = frozenset({
    # Jobs: start, cancel, retry.
    "workflow.run", "workflow.create_node", "batch.execute", "batch.cancel", "batch.pause", "batch.resume",
    "batch.retry", "check.run", "check.cancel", "evaluation.run", "finddocs.run", "finddocs.score", "finddocs.restate",
    "image.segment", "job.cancel", "job.retry", "job.clear_failed", "reading.start_at_scale", "reading.cancel_at_scale",
    "reading.catch_up", "reading.resend_failed", "training.start", "training.start_here", "training.start_regions_here",
    "training.start_vision_lora", "training.cancel", "training.cancel_reasons", "training.gather_reasons",
    "training.measure_reasons_ab", "pykeen.train", "pykeen.create_review", "review.queue",
    # Rebuilds and derived data.
    "triangulation.recompute", "kg.rebuild", "search.reindex", "claim.embed", "entity.embed",
    "document.backfill_pdf_pages", "claim.assign_time_period", "claim.assign_time_period_from_metadata",
    # Bulk adds that land as rows a run can take back.
    "document.bulk_create", "artifact.bulk_create", "entity.bulk_upsert", "entity.enrich_import",
    "entity.link_authority", "entity.take_back_run", "bibliography.bulk_import", "annotation.promote_to_claim",
    "framework.create", "interpretation.create", "milestone.create", "pattern.create", "pattern.add_claim",
    "circle_state.create", "circle_state.navigate", "circle_state.backtrack", "export.keep", "export.unkeep",
    "export.update", "hand.reattribute", "hand.reattribute_many", "reading_order.renumber", "representation.revise",
    "segment.match_set_state", "segment.match_withdraw", "image.clear_show_through_only",
    # The inverses the one undo route replays.
    "actionlib.restore", "allograph.restore", "annotation.unmerge", "artifact.restore", "batch.restore",
    "campaign.restore", "canvas.item.restore", "canvas.layout.restore", "citation.restore", "claim.restore",
    "claim.restore_link", "editorial.restore", "editorial.restore_many", "entity.restore", "finddocs.unaccept",
    "finddocs.unadjust", "hand.restore", "image.restore_batch", "image.restore_blank", "image.restore_proposals",
    "image.revert_prepared", "kg.claim_rule.restore", "kg.clear.restore", "kg.comment.restore", "kg.entity_rule.restore",
    "library-link.restore", "mention.restore", "pykeen.restore_prediction", "pykeen.restore_review",
    "reading_order.flow_restore", "reading_order.restore", "reading_order.restore_default",
    "reading_order.restore_place", "reference.restore", "research.checklist.restore", "research.note.restore",
    "research.plan.restore", "research.project.restore", "research.source.restore", "research.step.restore",
    "research.task.restore", "segment.pass_restore", "segment.uncarry", "segment.uncombine", "segment.uncut_words",
    "segment.unmerge", "segment.unmerge_rows", "segment.unsplit", "segment.unsplit_many", "sign.restore",
    "source.restore", "typed_link.restore",
})


def action_class(reg: ActionRegistration) -> ActionClass:
    """The one class of ``reg``; :class:`Unclassified` when the table does not reach it."""
    if reg.owner_only:
        return ActionClass.PROTECTED
    if reg.read_only:
        return ActionClass.READ
    if reg.name in PROTECTED:
        return ActionClass.PROTECTED
    if reg.name in PROPOSE:
        return ActionClass.PROPOSE
    if reg.undoable or reg.name in RUN:
        return ActionClass.RUN
    raise Unclassified(f"{reg.name} has no class: name it in fichero_server/actions/action_classes.py")
