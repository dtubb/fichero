"""The names scorer and its error table (`kg.teach.names-scorer`, `kg.teach.names-error-table`,
`kg.teach.cheapest-as-good-is-offered`, #5545).

One function scores names for every candidate, in the bake-off and after training. A predicted mention is right
when its start, its end and its kind all match a checked one. Precision, recall and F1 come per kind and over all,
each with the number of checked mentions it rests on; a kind with fewer than `MIN_CHECKED` checked mentions reads
"too few to judge" and is never ranked on. Beside the strict figures come the same three counting any overlap with
the right kind. The error table comes from the same pairing, so a figure and its errors cannot disagree.

Spans are `(start, end, kind)` over the page's text. `checked` and `predicted` are `{page id: [span, ...]}`; only
pages in `checked` are scored, and a page with no prediction is an empty one.
"""
from __future__ import annotations

import math
from typing import Any, Iterable

MIN_CHECKED = 20
TOO_FEW = "too few to judge"
EXAMPLES = 3
ERRORS = ("wrong_kind", "wrong_boundary", "invented", "missed", "not_on_page")

Span = tuple[int, int, str]


def _overlaps(a: Span, b: Span) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def _figures(right_predicted: int, predicted: int, right_checked: int, checked: int) -> dict[str, Any]:
    precision = right_predicted / predicted if predicted else None
    recall = right_checked / checked if checked else None
    f1 = (2 * precision * recall / (precision + recall)
          if precision is not None and recall is not None and precision + recall else
          0.0 if checked or predicted else None)
    return {"precision": precision, "recall": recall, "f1": f1, "predicted": predicted, "checked": checked}


def _tally(checked: dict[str, list[Span]], predicted: dict[str, list[Span]]) -> dict[str, dict[str, int]]:
    """Per kind (and "" for all): predicted, checked, strict and overlap hits on each side."""
    rows: dict[str, dict[str, int]] = {}

    def row(kind: str) -> dict[str, int]:
        return rows.setdefault(kind, dict.fromkeys(
            ("predicted", "checked", "strict_pred", "strict_chk", "overlap_pred", "overlap_chk"), 0))

    for page, truth in checked.items():
        guess = list(dict.fromkeys(predicted.get(page, [])))
        truth = list(dict.fromkeys(truth))
        exact = set(truth) & set(guess)
        for span in guess:
            hit = (span in exact, any(_overlaps(span, t) and t[2] == span[2] for t in truth))
            for key in (span[2], ""):
                r = row(key)
                r["predicted"] += 1
                r["strict_pred"] += hit[0]
                r["overlap_pred"] += hit[1]
        for span in truth:
            hit = (span in exact, any(_overlaps(span, g) and g[2] == span[2] for g in guess))
            for key in (span[2], ""):
                r = row(key)
                r["checked"] += 1
                r["strict_chk"] += hit[0]
                r["overlap_chk"] += hit[1]
    return rows


def _error_rows(checked: dict[str, list[Span]], predicted: dict[str, list[Span]], texts: dict[str, str],
                not_on_page: dict[str, list[str]]) -> list[dict[str, Any]]:
    found: dict[tuple[str, str], list[dict[str, Any]]] = {}

    def add(error: str, kind: str, page: str, span: Span | None, text: str, **more: Any) -> None:
        found.setdefault((error, kind), []).append({"document": page, "start": span[0] if span else None,
                                                    "end": span[1] if span else None, "text": text, **more})

    def at(page: str, span: Span) -> str:
        return texts.get(page, "")[span[0]:span[1]]

    for page, truth in checked.items():
        truth = list(dict.fromkeys(truth))
        guess = list(dict.fromkeys(predicted.get(page, [])))
        for span in guess:
            if span in truth:
                continue
            same_stretch = [t for t in truth if t[:2] == span[:2]]
            touching = [t for t in truth if _overlaps(span, t)]
            if same_stretch:
                add("wrong_kind", same_stretch[0][2], page, span, at(page, span), predicted_kind=span[2],
                    checked_kind=same_stretch[0][2])
            elif touching:
                same_kind = [t for t in touching if t[2] == span[2]]
                near = (same_kind or touching)[0]
                add("wrong_boundary", near[2], page, span, at(page, span), predicted_kind=span[2],
                    checked_kind=near[2], checked_text=at(page, near))
            else:
                add("invented", span[2], page, span, at(page, span), predicted_kind=span[2])
        for span in truth:
            if not any(_overlaps(span, g) for g in guess):
                add("missed", span[2], page, span, at(page, span), checked_kind=span[2])
        for string in not_on_page.get(page, []):
            add("not_on_page", "", page, None, string)
    rows = []
    for error in ERRORS:
        for (kind_error, kind), items in sorted(found.items()):
            if kind_error == error:
                rows.append({"error": error, "kind": kind, "count": len(items), "examples": items[:EXAMPLES]})
    return rows


def _merge(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The table over all kinds: one row per error, its examples the first three over the kinds."""
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        total = out.setdefault(r["error"], {"error": r["error"], "count": 0, "examples": []})
        total["count"] += r["count"]
        total["examples"] = (total["examples"] + r["examples"])[:EXAMPLES]
    return [out[e] for e in ERRORS if e in out]


def score_names(checked: dict[str, Iterable[Span]], predicted: dict[str, Iterable[Span]], *,
                texts: dict[str, str] | None = None, text_class: str = "page_text",
                not_on_page: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """Score `predicted` against `checked`. `not_on_page` is a language model's returned names that its page does
    not write (counted in the error table, never scored). `ranking_f1` is the strict F1 over the judged kinds only:
    what a candidate is ranked on."""
    chk = {p: [tuple(s) for s in spans] for p, spans in checked.items()}  # type: ignore[misc]
    pred = {p: [tuple(s) for s in spans] for p, spans in predicted.items() if p in chk}  # type: ignore[misc]
    texts = texts or {}
    tally = _tally(chk, pred)
    per_kind: dict[str, Any] = {}
    judged = {"predicted": 0, "checked": 0, "strict_pred": 0, "strict_chk": 0}
    for kind in sorted(k for k in tally if k):
        t = tally[kind]
        entry: dict[str, Any] = {"checked": t["checked"], "predicted": t["predicted"],
                                 "judged": t["checked"] >= MIN_CHECKED}
        entry["strict"] = _figures(t["strict_pred"], t["predicted"], t["strict_chk"], t["checked"])
        entry["overlap"] = _figures(t["overlap_pred"], t["predicted"], t["overlap_chk"], t["checked"])
        if not entry["judged"]:
            entry["reading"] = TOO_FEW
        else:
            for key in judged:
                judged[key] += t[key]
        per_kind[kind] = entry
    total = tally.get("", dict.fromkeys(("predicted", "checked", "strict_pred", "strict_chk", "overlap_pred",
                                         "overlap_chk"), 0))
    overall = {"checked": total["checked"], "predicted": total["predicted"],
               "strict": _figures(total["strict_pred"], total["predicted"], total["strict_chk"], total["checked"]),
               "overlap": _figures(total["overlap_pred"], total["predicted"], total["overlap_chk"], total["checked"])}
    ranking = (_figures(judged["strict_pred"], judged["predicted"], judged["strict_chk"], judged["checked"])["f1"]
               if judged["checked"] else None)
    errors = _error_rows(chk, pred, texts, not_on_page or {})
    return {"text_class": text_class, "overall": overall, "per_kind": per_kind, "ranking_f1": ranking,
            "errors": {"table": _merge(errors), "by_kind": errors}}


def noise_band(f1_by_split: list[float]) -> float:
    """The spread of F1 over held-out splits (three of them): the names noise band."""
    return max(f1_by_split) - min(f1_by_split) if len(f1_by_split) >= 2 else 0.0


def offer(candidates: list[dict[str, Any]], *, pages: int, noise: float,
          mac_memory_gb: float | None = None) -> dict[str, Any]:
    """The candidates measured on the same held-out pages, listed with score, seconds a page, memory and the cost of
    the whole project, and the one offered: the cheapest whose score is within the noise band of the best
    (`recipes.bakeoff.recommend`, with F1 read as a loss of 1 - F1 in place of CER). A candidate whose score is None
    (no kind judged) is listed and never offered. Each is `{card, name, f1, seconds_per_page, memory_gb, local,
    cost_usd (for the project), runs_on}`."""
    from fichero_server.recipes.bakeoff import recommend

    rows = [{"card": c["card"], "name": c.get("name"), "measured": c.get("f1") is not None,
             "cer": None if c.get("f1") is None else 1.0 - c["f1"], "local": bool(c.get("local")),
             "runs_on": c.get("runs_on"), "cost_usd": {"value": c.get("cost_usd")},
             "pages_per_hour": (3600.0 / c["seconds_per_page"]) if c.get("seconds_per_page") else None,
             "peak_memory_gb": c.get("memory_gb")} for c in candidates]
    chosen = recommend(rows, volume=pages, noise_band=noise, mac_memory_gb=mac_memory_gb)
    listed = [{"card": c["card"], "name": c.get("name"), "f1": c.get("f1"), "seconds_per_page": c.get("seconds_per_page"),
               "memory_gb": c.get("memory_gb"), "cost_usd": c.get("cost_usd"),
               "offered": bool(chosen and chosen["card"] == c["card"])}
              for c in sorted(candidates, key=lambda c: -(c.get("f1") if c.get("f1") is not None else -math.inf))]
    if chosen is None:
        return {"offered": None, "candidates": listed, "sentence": "No candidate has a score to compare."}
    best = max((c for c in candidates if c.get("f1") is not None), key=lambda c: c["f1"])
    me = next(c for c in candidates if c["card"] == chosen["card"])
    cost = "free" if not me.get("cost_usd") else f"${me['cost_usd']:.2f} for the project"
    speed = f", {me['seconds_per_page']:g} s a page" if me.get("seconds_per_page") else ""
    if me["card"] == best["card"]:
        sentence = f"{me.get('name') or me['card']} scores best on {pages} pages: {cost}{speed}."
    else:
        sentence = (f"{me.get('name') or me['card']} is as good as {best.get('name') or best['card']} on {pages} "
                    f"pages (within the noise band): {cost}{speed}.")
    return {"offered": chosen["card"], "candidates": listed, "sentence": sentence}
