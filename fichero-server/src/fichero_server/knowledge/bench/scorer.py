"""Score predicted entities and statements against gold. Pure functions over plain dicts; no language knowledge.

Entities (one document at a time, then pooled): a mention is `{"start", "end", "type", "id"}`; gold and predicted mentions
match when their character span is identical. A matched pair of the same type is a hit; of another type, a type error; a gold
mention with no predicted span is missed, a predicted one with no gold span spurious. `id` names the entity a mention
belongs to (same id, same entity); merge quality is B-cubed over the span-matched mentions that have a gold id.

Statements: a triple is `{"subject", "relation", "object", "date"}`, `relation` a normalised lemma (or a list of accepted
forms). Subject and object match by `same_entity`, relation by `same_relation`. A predicted triple matching all three is a
hit; one matching two of them is the error of the third (wrong subject, relation or object); any other is spurious, and a
gold triple nothing claimed is missed. A hit whose gold has a date and whose prediction has none is a missing date.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from fichero_server.knowledge import svo_gold
from fichero_server.knowledge.svo_gold import ratio
from fichero_server.knowledge.svo_quality import fold

_WORD = re.compile(r"\w+", re.UNICODE)


def _prf(tp: int, fp: int, fn: int) -> dict[str, Any]:
    p, r = ratio(tp, tp + fp), ratio(tp, tp + fn)
    f1 = None if p is None or r is None or not (p + r) else round(2 * p * r / (p + r), 4)
    return {"precision": p, "recall": r, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def score_entities(docs: list[dict[str, list[dict[str, Any]]]]) -> dict[str, Any]:
    """`docs`: `[{"gold": [mention], "pred": [mention]}]`. Per-type and overall precision/recall/F1, the three error counts and
    the merge scores (`merge`, None when no gold id was given)."""
    tp, fp, fn = Counter(), Counter(), Counter()
    errors = Counter()
    matched: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
    for n, doc in enumerate(docs):
        preds = {(m["start"], m["end"]): m for m in doc["pred"]}
        golds = {(m["start"], m["end"]): m for m in doc["gold"]}
        for span, g in golds.items():
            p = preds.get(span)
            if p is None:
                errors["missed"] += 1
                fn[g["type"]] += 1
            elif p["type"] == g["type"]:
                tp[g["type"]] += 1
                matched.append((n, g, p))
            else:
                errors["type_errors"] += 1
                fn[g["type"]] += 1
                fp[p["type"]] += 1
                matched.append((n, g, p))
        for span, p in preds.items():
            if span not in golds:
                errors["spurious"] += 1
                fp[p["type"]] += 1
    types = sorted(set(tp) | set(fp) | set(fn))
    gold_total = sum(len(d["gold"]) for d in docs)
    pred_total = sum(len(d["pred"]) for d in docs)
    return {
        "overall": _prf(sum(tp.values()), sum(fp.values()), sum(fn.values())),
        "by_type": {t: _prf(tp[t], fp[t], fn[t]) for t in types},
        "errors": {"type_errors": errors["type_errors"], "missed": errors["missed"], "spurious": errors["spurious"]},
        "rates": {"type_error_rate": ratio(errors["type_errors"], gold_total),
                  "missed_rate": ratio(errors["missed"], gold_total),
                  "spurious_rate": ratio(errors["spurious"], pred_total)},
        "mentions": {"gold": gold_total, "pred": pred_total},
        "merge": score_merges(matched),
    }


def score_merges(matched: list[tuple[int, dict[str, Any], dict[str, Any]]]) -> dict[str, Any] | None:
    """B-cubed precision/recall/F1 of the predicted clusters against the gold ids, and the wrong merges (pairs of mentions
    predicted the same entity that gold says differ) and wrong splits (the reverse). A predicted mention with no id is its own cluster."""
    rows = [(n, g["id"], p.get("id") if p.get("id") is not None else f"_single{n}:{p['start']}") for n, g, p in matched if g.get("id") is not None]
    if not rows:
        return None
    gold_size, pred_size, both_size = Counter(), Counter(), Counter()
    for _, g, p in rows:
        gold_size[g] += 1
        pred_size[p] += 1
        both_size[(g, p)] += 1
    precision = sum(both_size[(g, p)] / pred_size[p] for _, g, p in rows) / len(rows)
    recall = sum(both_size[(g, p)] / gold_size[g] for _, g, p in rows) / len(rows)
    pairs = lambda sizes: sum(s * (s - 1) // 2 for s in sizes.values())  # noqa: E731
    same_both = pairs(both_size)
    f1 = 0.0 if not precision + recall else 2 * precision * recall / (precision + recall)
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
            "wrong_merges": pairs(pred_size) - same_both, "wrong_splits": pairs(gold_size) - same_both, "mentions": len(rows)}


def _words(text: str) -> list[str]:
    return _WORD.findall(fold(text))


def score_statements(docs: list[dict[str, list[dict[str, Any]]]]) -> dict[str, Any]:
    """`docs`: `[{"gold": [triple], "pred": [triple]}]`. Precision/recall/F1 and the error counts by kind. The pairing and the
    agreement of each part are `svo_gold`'s (the one statement scorer's); a triple is read as its subject, verb, object and time."""
    hits = 0
    errors = Counter()
    with_date = missing_date = gold_total = pred_total = 0
    for doc in docs:
        golds = [_as_statement(t) for t in doc["gold"]]
        preds = [_as_statement(t) for t in doc["pred"]]
        gold_total += len(golds)
        pred_total += len(preds)
        pairs = svo_gold.pair(preds, golds)
        for i, j in pairs:
            wrong = svo_gold.disagreeing(preds[i], golds[j])
            if not wrong:
                hits += 1
                if golds[j].get("time"):
                    with_date += 1
                    missing_date += not preds[i].get("time")
            else:
                errors["wrong_relation" if wrong[0] == "verb" else f"wrong_{wrong[0]}"] += 1
        errors["spurious"] += len(preds) - len(pairs)
        errors["missed"] += len(golds) - len(pairs)
    return {
        **_prf(hits, pred_total - hits, gold_total - hits),
        "errors": {k: errors[k] for k in ("wrong_subject", "wrong_relation", "wrong_object", "spurious", "missed")} | {"missing_date": missing_date},
        "rates": {**{f"{k}_rate": ratio(errors[k], gold_total) for k in ("wrong_subject", "wrong_relation", "wrong_object", "missed")},
                  "spurious_rate": ratio(errors["spurious"], pred_total), "missing_date_rate": ratio(missing_date, with_date)},
        "triples": {"gold": gold_total, "pred": pred_total},
    }


def _as_statement(triple: dict[str, Any]) -> dict[str, Any]:
    return {"subject": triple["subject"], "verb": triple["relation"], "object": triple["object"], "time": triple.get("date") or ""}


def name_only_share(sentences: list[str], names: list[str]) -> dict[str, Any]:
    """The share of a paragraph's sentences that say nothing beyond one entity's name."""
    known = {tuple(_words(n)) for n in names if _words(n)}
    name_only = sum(1 for s in sentences if tuple(_words(s)) in known)
    return {"sentences": len(sentences), "name_only": name_only, "share": ratio(name_only, len(sentences))}
