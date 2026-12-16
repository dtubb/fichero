"""The statements scorer (`kg.teach.statements-set-and-scorer`, #5545, #5637).

A statement is `{"subject": (start, end), "verb": str, "object": (start, end), "subject_entity": id | None,
"object_entity": id | None}` over its page's text. `curated` and `rejected` are `{page id: [statement, ...]}`;
`marked` is the set of page ids marked checked for statements. A predicted statement matches a checked one when its
subject and its object each fall on the checked span (overlap) or resolve to the same entity, and its verb is the
same statement under `svo_quality.same_statement`, the normaliser the claims table uses.

Precision is always reported. On a marked page the curated claims are the whole truth: a prediction that matches
none is wrong. On a page not marked a prediction is right when it matches a curated claim, wrong when it matches a
rejected one (a rejected claim is a counted wrong answer on any page), and otherwise not judged. Recall is counted
on marked pages only; with none, `recall` is None and `reading` says "precision only".
"""
from __future__ import annotations

from typing import Any, Iterable

from fichero_server.knowledge.svo_quality import same_statement, usable_entity_name

EXAMPLES = 3
ERRORS = ("wrong_subject", "wrong_object", "wrong_verb", "invented", "date_or_role_as_person")
PRECISION_ONLY = "precision only"


def _on(a: tuple[int, int] | None, b: tuple[int, int] | None, ea: Any, eb: Any) -> bool:
    if ea is not None and ea == eb:
        return True
    return bool(a and b and a[0] < b[1] and b[0] < a[1])


def _parts(pred: dict[str, Any], truth: dict[str, Any]) -> tuple[bool, bool, bool]:
    return (_on(pred.get("subject"), truth.get("subject"), pred.get("subject_entity"), truth.get("subject_entity")),
            _on(pred.get("object"), truth.get("object"), pred.get("object_entity"), truth.get("object_entity")),
            same_statement(pred.get("verb") or "", truth.get("verb") or ""))


def _matches(pred: dict[str, Any], truths: Iterable[dict[str, Any]]) -> bool:
    return any(all(_parts(pred, t)) for t in truths)


def _error(pred: dict[str, Any], truths: list[dict[str, Any]], text: str) -> str:
    def stretch(key: str) -> str:
        span = pred.get(key)
        return text[span[0]:span[1]] if span else ""

    if usable_entity_name(stretch("subject"), "person") is None and stretch("subject"):
        return "date_or_role_as_person"
    for t in truths:
        s, o, v = _parts(pred, t)
        if o and v and not s:
            return "wrong_subject"
        if s and v and not o:
            return "wrong_object"
        if s and o and not v:
            return "wrong_verb"
    return "invented"


def score_statements(curated: dict[str, list[dict[str, Any]]], rejected: dict[str, list[dict[str, Any]]],
                     predicted: dict[str, list[dict[str, Any]]], *, marked: Iterable[str],
                     texts: dict[str, str] | None = None) -> dict[str, Any]:
    """Score `predicted` against the curated and rejected claims. Pages are those with a curated or rejected claim,
    or marked; a prediction on any other page is ignored."""
    marked = set(marked)
    texts = texts or {}
    pages = set(curated) | set(rejected) | marked
    right = wrong = rejected_hits = unjudged = 0
    found: dict[str, list[dict[str, Any]]] = {}
    for page in sorted(pages):
        truths = curated.get(page, [])
        bad = rejected.get(page, [])
        for pred in predicted.get(page, []):
            if _matches(pred, truths):
                right += 1
            elif _matches(pred, bad):
                wrong += 1
                rejected_hits += 1
            elif page in marked:
                wrong += 1
                kind = _error(pred, truths, texts.get(page, ""))
                found.setdefault(kind, []).append({"document": page, "verb": pred.get("verb"),
                                                   "subject": pred.get("subject"), "object": pred.get("object")})
            else:
                unjudged += 1
    chk = sum(len(curated.get(p, [])) for p in marked)
    got = sum(1 for p in marked for t in curated.get(p, [])
              if any(all(_parts(pred, t)) for pred in predicted.get(p, [])))
    precision = right / (right + wrong) if right + wrong else None
    recall = got / chk if marked and chk else None
    table = [{"error": e, "count": len(found[e]), "examples": found[e][:EXAMPLES]} for e in ERRORS if e in found]
    if rejected_hits:
        table.append({"error": "repeats_rejected", "count": rejected_hits, "examples": []})
    return {"precision": precision, "judged": right + wrong, "not_judged": unjudged, "recall": recall,
            "checked": chk, "reading": None if recall is not None else PRECISION_ONLY,
            "errors": {"table": table}}


def statements_set(db: Any) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    """The curated and the rejected claims, by the page (document) they stand on. A claim has no subject or object
    span of its own, so each statement is matched by its entity ids and verb. Which pages are marked checked for
    statements is not stored yet; the caller passes `marked`."""
    from fichero_server.models.knowledge import ClaimCurationState, KnowledgeClaim

    out: dict[ClaimCurationState, dict[str, list[dict[str, Any]]]] = {
        ClaimCurationState.curated: {}, ClaimCurationState.rejected: {}}
    for c in db.query(KnowledgeClaim):
        if c.curation_state in out and c.source_document_id and c.predicate_verb:
            out[c.curation_state].setdefault(c.source_document_id, []).append(
                {"verb": c.predicate_verb, "subject_entity": c.subject_entity_id, "object_entity": c.object_entity_id})
    return out[ClaimCurationState.curated], out[ClaimCurationState.rejected]
