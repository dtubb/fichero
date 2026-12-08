"""Every person's decision as a labelled example (`kg.confidence.decisions-are-labels`), and what the labels measure.

Read from the rows the decisions already leave, no table of its own: an entity pair's `EntityMatchCandidate` state,
an entity's or a statement's `curation_state` with the `ActionAudit` row that set it (or the `MutationLog` row an older build wrote), and an authority link's
`same_as` / `different_from` typed link. A row the system withdrew, or any decision whose actor is a machine, is
never a label. `maker_priors` is the share of positive labels per kind, maker and category; `fit_calibration` is a
monotone fit from a maker's score to that share, with its expected calibration error and a ten-bin table.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from fichero_server.knowledge.check_set import is_a_person

PAIR, NAME, STATEMENT, LINK = "pair", "name", "statement", "link"
KINDS = (PAIR, NAME, STATEMENT, LINK)
#: Fewest labelled rows a fit is made from.
MIN_FIT_ROWS = 50


@dataclass(frozen=True)
class DecisionLabel:
    kind: str
    subject_id: str  # the pair, entity, statement or link the decision was about
    label: str  # "positive" (accepted, verified, curated, chosen) or "negative"
    maker: str  # who made the thing decided on: a pair method, a model, an authority
    category: str  # the pair method's kind, the name type, the statement kind, the authority
    score: float | None  # the maker's own score, when it returned one
    decided_by: str
    decided_at: datetime | None


#: The audited actions that set `curation_state` in bulk: action name -> (entity type, the state it sets, the ids it changed).
_CURATION_ACTIONS = {
    "entity.batch_curation": ("KnowledgeEntity", lambda a: a.get("curation_state"), lambda a: a.get("updated_ids")),
    "claim.batch_curation": ("KnowledgeClaim", lambda a: a.get("curation_state"), lambda a: a.get("updated_ids")),
    "claim.prune_trivial": ("KnowledgeClaim", lambda a: "rejected", lambda a: a.get("suppressed_claim_ids")),
}


def _latest_person_decisions(db, entity_type: str, decided: dict[str, str]) -> dict:
    """For each row id in `decided` (id -> the state it is in now), the newest record that set `curation_state` to
    that state, when a person made it: an `ActionAudit` row of a curation action, or a `MutationLog` row an older
    build wrote. Each has `created_by` and `created_at`. One query per source for all the ids."""
    from types import SimpleNamespace

    from fichero_server.models import ActionAudit
    from fichero_server.models.knowledge import MutationLog

    if not decided:
        return {}
    newest: dict[str, object] = {}

    def _keep(row_id: str, who: str, when) -> None:
        if row_id not in newest or str(when) > str(newest[row_id].created_at):
            newest[row_id] = SimpleNamespace(created_by=who, created_at=when)

    for m in db.query_in(MutationLog, "entity_id", list(decided)):
        if (m.entity_type == entity_type and "curation_state" in (m.changed_fields or [])
                and (m.after_state or {}).get("curation_state") == decided.get(m.entity_id)):
            _keep(m.entity_id, m.created_by, m.created_at)
    for audit in db.query_json_list_intersects(ActionAudit, "target_ids", list(decided)):
        kind = _CURATION_ACTIONS.get(audit.action_name)
        if kind is None or kind[0] != entity_type:
            continue
        after = audit.after or {}
        for row_id in kind[2](after) or []:
            if row_id in decided and kind[1](after) == decided[row_id]:
                _keep(row_id, audit.actor, audit.created_at)
    return {k: m for k, m in newest.items() if is_a_person(m.created_by)}


def _value(x):
    return getattr(x, "value", x)


def decision_labels(db, kind: str | None = None) -> list[DecisionLabel]:
    if kind is not None and kind not in KINDS:
        raise ValueError(f"no labels of kind {kind!r}: kinds are {KINDS}")
    from fichero_server.knowledge.authorities import DIFFERENT_FROM, SAME_AS, authority_of_uri
    from fichero_server.models.knowledge import (
        ClaimCurationState,
        EntityCurationState,
        EntityMatchCandidate,
        KnowledgeClaim,
        KnowledgeEntity,
        PendingMatchState,
    )
    from fichero_server.models.typed_links import TypedLink

    out: list[DecisionLabel] = []
    want = lambda k: kind in (None, k)  # noqa: E731

    if want(PAIR):
        for c in db.query_in(EntityMatchCandidate, "state", [PendingMatchState.accepted, PendingMatchState.rejected]):
            if is_a_person(c.decided_by):
                out.append(DecisionLabel(
                    PAIR, c.id, "positive" if c.state == PendingMatchState.accepted else "negative",
                    str(_value(c.method)), str(_value(c.method)), c.score, c.decided_by, c.decided_at or c.created_at))

    if want(NAME):
        entities = db.query_in(KnowledgeEntity, "curation_state",
                               [EntityCurationState.verified, EntityCurationState.rejected])
        latest = _latest_person_decisions(db, "KnowledgeEntity", {e.id: e.curation_state.value for e in entities})
        for e in entities:
            state = e.curation_state.value
            m = latest.get(e.id)
            if m is None:
                continue
            maker = next((f"{s.name or ''}/{s.label or ''}" for s in e.attribution_chain
                          if _value(s.role) == "extractor"), "unknown")
            out.append(DecisionLabel(NAME, e.id, "positive" if state == "verified" else "negative", maker,
                                     str(_value(e.entity_type)), None, m.created_by, m.created_at))

    if want(STATEMENT):
        claims = db.query_in(KnowledgeClaim, "curation_state", [ClaimCurationState.curated, ClaimCurationState.rejected])
        latest = _latest_person_decisions(db, "KnowledgeClaim", {c.id: c.curation_state.value for c in claims})
        for c in claims:
            state = c.curation_state.value
            m = latest.get(c.id)
            if m is None:
                continue
            maker = f"{c.provider}/{c.model}" if c.provider or c.model else "person"
            out.append(DecisionLabel(STATEMENT, c.id, "positive" if state == "curated" else "negative", maker,
                                     str(_value(getattr(c, "claim_type", None)) or "statement"), c.confidence,
                                     m.created_by, m.created_at))

    if want(LINK):
        for link in db.query_in(TypedLink, "link_type", [SAME_AS, DIFFERENT_FROM]):
            if (link.from_kind == "entity" and link.to_kind == "uri"
                    and link.deleted_at is None and is_a_person(link.created_by)):
                found = authority_of_uri(link.to_id)
                if found is None:
                    continue
                out.append(DecisionLabel(LINK, link.id, "positive" if link.link_type == SAME_AS else "negative",
                                         found[0], found[0], link.certainty, link.created_by, link.created_at))
    return out


def maker_priors(labels: list[DecisionLabel]) -> list[dict]:
    """Per (kind, maker, category): the labelled rows and the share of them positive. Nothing is guessed for a
    group with no labels: it is simply absent."""
    groups: dict[tuple[str, str, str], list[DecisionLabel]] = {}
    for lab in labels:
        groups.setdefault((lab.kind, lab.maker, lab.category), []).append(lab)
    return [{"kind": k, "maker": m, "category": c, "labelled": len(rows),
             "positive": (pos := sum(r.label == "positive" for r in rows)), "prior": pos / len(rows)}
            for (k, m, c), rows in sorted(groups.items())]


def fit_calibration(scored: list[tuple[float, bool]], min_rows: int = MIN_FIT_ROWS) -> dict | None:
    """Isotonic fit (pool adjacent violators) of the decided outcome on the maker's score; None under `min_rows`
    scored rows. Returns `steps` ([(score_from, probability)], read as the last step at or below a score), `ece`
    (the labelled rows' mean gap between a bin's mean score and its share positive) and a ten-bin `reliability`
    table. ponytail: isotonic only; Platt scaling is the upgrade for a maker with too few rows for steps."""
    if len(scored) < min_rows:
        return None
    pts = sorted(scored)
    ties: dict[float, list[float]] = {}  # equal scores are one point, so their order cannot change the fit
    for score, ok in pts:
        tie = ties.setdefault(score, [0.0, 0.0])
        tie[0] += float(ok)
        tie[1] += 1.0
    blocks: list[list[float]] = []  # [sum of outcomes, count, first score]
    for score, (hits, count) in ties.items():
        blocks.append([hits, count, score])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            top = blocks.pop()
            blocks[-1][0] += top[0]
            blocks[-1][1] += top[1]
    steps = [(b[2], b[0] / b[1]) for b in blocks]
    bins = []
    for i in range(10):
        lo, hi = i / 10, (i + 1) / 10
        rows = [(s, ok) for s, ok in pts if lo <= s < hi or (i == 9 and s == 1.0)]
        bins.append({"low": lo, "high": hi, "count": len(rows),
                     "mean_score": sum(s for s, _ in rows) / len(rows) if rows else None,
                     "share_positive": sum(ok for _, ok in rows) / len(rows) if rows else None})
    ece = sum(b["count"] * abs(b["mean_score"] - b["share_positive"]) for b in bins if b["count"]) / len(pts)
    return {"rows": len(pts), "steps": steps, "ece": ece, "reliability": bins}


def calibrated(fit: dict, score: float) -> float:
    """The fit's probability for a score: the step at or below it (the first step for a lower score)."""
    value = fit["steps"][0][1]
    for start, prob in fit["steps"]:
        if start <= score:
            value = prob
    return value
