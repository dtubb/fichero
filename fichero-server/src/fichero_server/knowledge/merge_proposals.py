"""A model proposes entity merges; a person decides them (#8576 F2, `kg.entity.a-model-proposes-merges`).

1. `candidate_groups`: same-type names joined by cheap signals, no model: the same folded name or a name both hold,
   the same `spelling_key`, one name's words inside the other's (an initial standing for a word), every word sharing
   its opening letters (a case ending: `Marcus Tullius` / `Marci Tullii`), a vector neighbour at or above
   `VECTOR_FLOOR` (`near`: `entity_vectors.find_similar` in a run), or the same page with a word in common. No word list or language table: any script.
2. `propose_merges`: one model call per group (`ask`), its answer checked against the group, and one
   `EntityMatchCandidate` (method `model`) per proposed member, with the model's reason and the lines each side was read
   from. Never a merge: the review queue's accept and reject decide. A pair ever queued (pending, accepted, rejected) is
   not proposed again, and a group with no new pair costs no call.
3. The run: the audited action `review.propose` (through `POST /api/actions/invoke`, the CLI's `actions invoke` and the
   MCP tool `fichero_actions_invoke`) queues one `propose-merges` job on the remote lane; `run` asks the named model, or
   the library's text model, with `llm.chat` (its egress gate applies) and the entity vectors as `near`.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Callable

from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, started_by_for

from fichero_server.knowledge.dedupe import _Union, _entity_survivor_rank, normalize_name, spelling_key
from fichero_server.models.knowledge import (
    EntityCurationState,
    EntityMatchCandidate,
    KnowledgeClaim,
    KnowledgeEntity,
    PendingMatchMethod,
)

GROUP_CAP = 12  # names a model reads at once; ponytail: a bigger component is cut in name order, a split by signal strength is the upgrade
LINES_PER_NAME = 3
VECTOR_FLOOR = 0.75
PROMPT = ("These names were read from the same documents. Which refer to the same real entity? Answer each cluster with a "
          "reason that quotes the evidence, or 'unsure'. A different person who shares a surname or first name is not the "
          "same. Do not translate names. Answer JSON: {\"clusters\": [{\"members\": [ids], \"reason\": str, "
          "\"quote_ids\": [ids], \"confidence\": 0..1}]}")


def _words_match(a: str, b: str) -> bool:
    return a == b or (len(a) == 1 and b.startswith(a)) or (len(b) == 1 and a.startswith(b))


def _inside(short: list[str], long: list[str]) -> bool:
    """Every word of `short` stands for a different word of `long`, in order (an initial for the word it opens)."""
    i = 0
    for w in long:
        if i < len(short) and _words_match(short[i], w):
            i += 1
    return bool(short) and i == len(short)


def _same_openings(a: list[str], b: list[str]) -> bool:
    """As many words, each pair sharing its opening letters up to two short of the shorter word (a case ending)."""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        need = max(3, min(len(x), len(y)) - 2)
        if x != y and (min(len(x), len(y)) < 3 or x[:need] != y[:need]):
            return False
    return True


def _joined(a: KnowledgeEntity, b: KnowledgeEntity, pages: dict[str, set[str]], close: set) -> bool:
    ka, kb = normalize_name(a.canonical_name), normalize_name(b.canonical_name)
    wa, wb = ka.split(), kb.split()
    names_a = {normalize_name(n) for n in [a.canonical_name, *a.aliases]} - {""}
    names_b = {normalize_name(n) for n in [b.canonical_name, *b.aliases]} - {""}
    if names_a & names_b or (spelling_key(a.canonical_name) and spelling_key(a.canonical_name) == spelling_key(b.canonical_name)):
        return True
    if _inside(wa, wb) or _inside(wb, wa) or _same_openings(wa, wb):
        return True
    if frozenset((a.id, b.id)) in close:
        return True
    return bool(pages.get(a.id, set()) & pages.get(b.id, set())) and bool(set(wa) & set(wb))


def _lines(db) -> dict[str, list[KnowledgeClaim]]:
    out: dict[str, list[KnowledgeClaim]] = {}
    for c in db.query(KnowledgeClaim):
        if c.merged_into_id is None:
            for eid in dict.fromkeys([*c.entity_ids, *([c.subject_entity_id] if c.subject_entity_id else [])]):
                out.setdefault(eid, []).append(c)
    return out


Near = Callable[[KnowledgeEntity], list[tuple[str, float, str]]]  # an entity's vector neighbours: (id, similarity, name)


def candidate_groups(db, *, near: Near | None = None, lines: dict | None = None) -> list[list[KnowledgeEntity]]:
    """Same-type live entities joined by any cheap signal, each group at most `GROUP_CAP` names."""
    lines = _lines(db) if lines is None else lines
    pages = {eid: {c.source_document_id for c in cs if c.source_document_id} for eid, cs in lines.items()}
    live = [e for e in db.query(KnowledgeEntity) if e.merged_into_id is None and e.curation_state != EntityCurationState.rejected]
    close = {frozenset((e.id, hit)) for e in live for hit, score, _ in (near(e) if near else []) if score >= VECTOR_FLOOR}
    groups: list[list[KnowledgeEntity]] = []
    for kind in sorted({e.entity_type.value for e in live}):
        same = sorted((e for e in live if e.entity_type.value == kind), key=lambda e: (e.canonical_name, e.id))
        uf = _Union(parent=list(range(len(same))))
        for i, a in enumerate(same):  # ponytail: every pair of a type; blocking by word or opening is the upgrade past a few thousand names
            for j in range(i + 1, len(same)):
                if uf.find(i) != uf.find(j) and _joined(a, same[j], pages, close):
                    uf.union(i, j, "normalized-name")
        parts: dict[int, list[KnowledgeEntity]] = {}
        for i, e in enumerate(same):
            parts.setdefault(uf.find(i), []).append(e)
        for members in parts.values():
            groups += [members[k:k + GROUP_CAP] for k in range(0, len(members), GROUP_CAP) if len(members[k:k + GROUP_CAP]) > 1]
    return groups


def _evidence(e: KnowledgeEntity, lines: dict) -> list[dict]:
    return [{"entity_id": e.id, "page": c.source_document_id, "excerpt": c.source_excerpt or c.text}
            for c in lines.get(e.id, [])[:LINES_PER_NAME]]


def propose_merges(db, ask: Callable[[dict], dict], *, near: Near | None = None, max_calls: int | None = None) -> dict:
    """One `ask` per candidate group with a pair never queued; each cluster it returns (two or more of the group's own
    ids, not 'unsure') is one review row per member against the member most likely to stay; at most `max_calls` calls
    (the run's cap). {groups, asked, proposed}."""
    lines = _lines(db)
    seen = {frozenset((c.survivor_entity_id, c.candidate_entity_id)) for c in db.query(EntityMatchCandidate)}
    groups = candidate_groups(db, near=near, lines=lines)
    asked = proposed = 0
    for group in groups:
        if all(frozenset((a.id, b.id)) in seen for i, a in enumerate(group) for b in group[i + 1:]):
            continue
        if max_calls is not None and asked >= max_calls:
            break
        by_id = {e.id: e for e in group}
        asked += 1
        answer = ask({"prompt": PROMPT, "entity_type": group[0].entity_type.value, "names": [
            {"id": e.id, "name": e.canonical_name, "aliases": list(e.aliases),
             "lines": [{"page": ev["page"], "text": ev["excerpt"]} for ev in _evidence(e, lines)]} for e in group]})
        for cluster in (answer or {}).get("clusters") or []:
            members = list(dict.fromkeys(cluster.get("members") or []))
            reason = str(cluster.get("reason") or "").strip()
            if len(members) < 2 or any(m not in by_id for m in members) or not reason or reason.lower() == "unsure":
                continue  # the model's answer is checked against the group it was given, never trusted
            try:
                score = min(1.0, max(0.0, float(cluster.get("confidence", 0.5))))
            except (TypeError, ValueError):
                score = 0.5
            keep, *others = sorted((by_id[m] for m in members), key=_entity_survivor_rank, reverse=True)
            for other in others:
                if frozenset((keep.id, other.id)) in seen:
                    continue
                db.save(EntityMatchCandidate(survivor_entity_id=keep.id, candidate_entity_id=other.id, score=score,
                                             method=PendingMatchMethod.model, reason=reason,
                                             evidence=_evidence(keep, lines) + _evidence(other, lines)))
                seen.add(frozenset((keep.id, other.id)))
                proposed += 1
    return {"groups": len(groups), "asked": asked, "proposed": proposed}


KIND = "propose-merges"


class ProposeMergesRequest(BaseModel):
    provider: str | None = Field(default=None, description="The model's provider; the library's text model when neither is named.")
    model: str | None = Field(default=None, description="The model; the library's text model when neither is named.")
    max_calls: int = Field(default=20, ge=1, le=500, description="At most this many model calls, one per group of names.")


@action("review.propose", ProposeMergesRequest, domains=["job"], undoable=False)
def _action_propose(db, params: ProposeMergesRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Queue one `propose-merges` job; nothing is merged, each proposed pair waits in the review queue."""
    from fichero_server.execution import jobs

    provider, model = params.provider, params.model
    if not (provider and model):
        from fichero_server.db.app import get_app_db

        defaults = get_app_db().get_ai_defaults()
        provider = defaults.get("default_text_provider") or "apple"
        model = defaults.get("default_text_model") or "apple-intelligence"
    request = {"provider": provider, "model": model, "max_calls": params.max_calls}
    job_id = jobs.enqueue_remote(db, KIND, f"{KIND}:{uuid.uuid4()}", target=provider, detail=json.dumps({"request": request}),
                                 reason=f"Waiting to propose entity merges with {model}", started_by=started_by_for(ctx))
    return {"job_id": job_id}, ChangeSpec(domains=["job"], target_ids=[job_id], after={"job_id": job_id, "kind": KIND},
                                          emit_type="job.created")


def run(db, subject: str) -> dict:
    """The job: `propose_merges` with the request's model; its counts are the row's reason."""
    from fichero_server import llm
    from fichero_server.execution import jobs
    from fichero_server.knowledge import entity_vectors
    from fichero_server.media.ocr_geometry import _first_json_value

    job_id = jobs.job_id_for(db, KIND, subject)
    request = json.loads(jobs.read_job(db, job_id)["detail"])["request"]
    config = llm.LLMConfig(provider=request["provider"], model=request["model"])

    def ask(group: dict) -> dict:
        found = _first_json_value(asyncio.run(llm.chat(f"{group['prompt']}\n\n{json.dumps(group, ensure_ascii=False)}", config)))
        return found if isinstance(found, dict) else {}  # no JSON object: no cluster, nothing queued

    counts = propose_merges(db, ask, near=lambda e: entity_vectors.find_similar(db, e.canonical_name, e.entity_type),
                            max_calls=request["max_calls"])
    jobs.save_detail(db, job_id, json.dumps({"request": request, "result": counts}),
                     reason=f"{counts['groups']} groups, {counts['asked']} asked, {counts['proposed']} proposed")
    return counts


def register_job_kinds() -> None:
    from fichero_server.execution import jobs

    if KIND not in jobs.KINDS:
        jobs.register_kind(KIND, run, model=None, lane="remote", name="Propose entity merges")
