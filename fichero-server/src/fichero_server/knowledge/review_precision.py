"""The precision of each maker on what a person reviewed (`kg.teach.precision-from-review-decisions`, #5545).

Read from the review states and the attribution chain that exist, no data of its own. A name's maker is the first
`extractor` step on its attribution chain (provider, model, run, and the prompt version when the step carries one);
a statement's is the claim's provider and model. Names: verified over verified, rejected and merged away.
Statements: curated over curated and rejected. Every row says "of the reviewed, not of all": it is neither recall
nor a stand-in for the check set, and a maker with nothing reviewed has no figure.
"""
from __future__ import annotations

OF_THE_REVIEWED = "of the reviewed, not of all"
NOT_REVIEWED = "not reviewed"


def _value(x):
    return getattr(x, "value", x)


def precision_by_maker(db) -> list[dict]:
    """One row per (kind, maker, category), sorted: the counts of each decision, `reviewed`, `unreviewed`, and
    `precision` (None, with `status` "not reviewed", when nothing of the maker was reviewed)."""
    from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

    groups: dict[tuple, dict] = {}

    def tally(key: tuple, maker: dict, state: str, good: str, bad: tuple[str, ...]) -> None:
        row = groups.setdefault(key, {**maker, "kind": key[0], "category": key[-1], "verified" if key[0] == "name"
                                      else "curated": 0, "rejected": 0, "merged": 0, "unreviewed": 0})
        if state == good:
            row["verified" if key[0] == "name" else "curated"] += 1
        elif state in bad:
            row[state] += 1
        else:
            row["unreviewed"] += 1

    for e in db.query(KnowledgeEntity):
        step = next((s for s in e.attribution_chain if _value(s.role) == "extractor"), None)
        if step is None:
            continue  # a person's own entity has no machine maker
        extra = step.model_extra or {}
        maker = {"provider": step.name, "model": step.label, "prompt_version": extra.get("prompt_version"),
                 "run_id": extra.get("run_id")}
        key = ("name", step.name, step.label, maker["prompt_version"], maker["run_id"], str(_value(e.entity_type)))
        tally(key, maker, _value(e.curation_state), "verified", ("rejected", "merged"))

    for c in db.query(KnowledgeClaim):
        if not (c.provider or c.model):
            continue  # a person's own claim has no machine maker
        key = ("statement", c.provider, c.model, str(_value(getattr(c, "claim_type", None)) or "statement"))
        tally(key, {"provider": c.provider, "model": c.model}, _value(c.curation_state), "curated", ("rejected",))

    out = []
    for key in sorted(groups, key=lambda k: tuple(map(str, k))):
        row = groups[key]
        good = row.get("verified", row.get("curated", 0))
        row["reviewed"] = good + row["rejected"] + row["merged"]
        row["precision"] = good / row["reviewed"] if row["reviewed"] else None
        row["status"] = NOT_REVIEWED if not row["reviewed"] else "reviewed"
        row["note"] = OF_THE_REVIEWED
        out.append(row)
    return out
