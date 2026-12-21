"""The SVO gold set and its per-field scorer (#7824, part 1).

A gold page is a folder `<root>/<page id>/` holding `page.txt` and `gold.json`:

    {"language": "es", "source": {"title": ..., "url": ..., "licence": ...},
     "statements": [{"subject": ..., "verb": ..., "object": ..., "time": ..., "place": ...,
                     "qualifiers": {"<preposition>": ...}, "attributed_to": ...,
                     "subject_entity": "e1", "object_entity": "e2"}]}

Every span (subject, verb, object, time, place, each qualifier value, attributed_to) is a verbatim slice of
`page.txt`; `gold_problems` says which is not. `statements_scorer` judges whether a statement matches a curated
one; this module scores each FIELD of a proposer's output against a page, and counts the proposals whose spans are
not on the page (grounding failures).
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from fichero_server.knowledge.svo_quality import same_statement

SPAN_FIELDS = ("subject", "verb", "object", "time", "place", "attributed_to")
FIELDS = (*SPAN_FIELDS, "qualifiers")
CORE = ("subject", "verb", "object")
REQUIRED = ("subject", "verb")


def load_gold(root: Path) -> dict[str, dict[str, Any]]:
    """`{page id: {"text", "language", "source", "statements"}}` for every page folder under `root`."""
    pages: dict[str, dict[str, Any]] = {}
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        gold = json.loads((folder / "gold.json").read_text(encoding="utf-8"))
        pages[folder.name] = {**gold, "text": (folder / "page.txt").read_text(encoding="utf-8")}
    return pages


def _spans(statement: dict[str, Any]) -> list[tuple[str, str]]:
    out = [(f, statement.get(f) or "") for f in SPAN_FIELDS]
    out += [(f"qualifiers.{k}", v or "") for k, v in (statement.get("qualifiers") or {}).items()]
    return [(name, span) for name, span in out if span]


def gold_problems(page_id: str, page: dict[str, Any]) -> list[str]:
    """What is wrong with a gold page: a missing source or licence, a statement with no subject or verb (an intransitive one has no object),
    or a span that is not a verbatim slice of the text."""
    problems: list[str] = []
    source = page.get("source") or {}
    for key in ("title", "url", "licence"):
        if not source.get(key):
            problems.append(f"{page_id}: source.{key} is missing")
    if not page.get("language"):
        problems.append(f"{page_id}: language is missing")
    for i, st in enumerate(page.get("statements") or []):
        for f in REQUIRED:
            if not st.get(f):
                problems.append(f"{page_id}[{i}]: {f} is empty")
        for name, span in _spans(st):
            if span not in page["text"]:
                problems.append(f"{page_id}[{i}]: {name} is not a verbatim slice: {span!r}")
    return problems


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


ISO_DATE = re.compile(r"\d{4}(-\d\d){0,2}")


def _agree(field: str, a: str, b: str) -> bool:
    if not a or not b:
        return False
    if field == "time" and ISO_DATE.fullmatch(a):
        # The spaCy tier normalises a date to ISO; it is right when its year is in the gold date as written.
        return a[:4] in b
    if field == "verb":
        return same_statement(a, b)
    fa, fb = _fold(a), _fold(b)
    return fa == fb or fa in fb or fb in fa


def _field_agree(field: str, pred: dict[str, Any], gold: dict[str, Any]) -> bool:
    if field == "qualifiers":
        g, p = gold.get("qualifiers") or {}, pred.get("qualifiers") or {}
        return bool(g) and bool(p) and all(_agree("object", p.get(k, ""), v) for k, v in g.items())
    accepted = gold.get(field) or ""
    forms = accepted if isinstance(accepted, list) else [accepted]  # a loader may give several accepted forms of a verb
    return any(_agree(field, pred.get(field) or "", form or "") for form in forms)


def disagreeing(pred: dict[str, Any], gold: dict[str, Any]) -> list[str]:
    """The core fields (subject, verb, object) on which a paired prediction and gold statement differ."""
    return [f for f in CORE if not _field_agree(f, pred, gold)]


def _present(field: str, st: dict[str, Any]) -> bool:
    return bool(st.get(field))


def pair(preds: list[dict[str, Any]], golds: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """Greedy one-to-one pairing: a prediction goes to the gold statement it agrees with on the most of
    subject, verb and object, and at least two of them."""
    scored = sorted(
        ((sum(_field_agree(f, p, g) for f in CORE), -abs(i - j), i, j)
         for i, p in enumerate(preds) for j, g in enumerate(golds)),
        reverse=True,
    )
    used_p: set[int] = set()
    used_g: set[int] = set()
    pairs: list[tuple[int, int]] = []
    for score, _, i, j in scored:
        if score >= 2 and i not in used_p and j not in used_g:
            pairs.append((i, j))
            used_p.add(i)
            used_g.add(j)
    return pairs


def grounding_failures(text: str, preds: list[dict[str, Any]]) -> list[str]:
    """Every predicted span that is not a verbatim slice of the page."""
    return [
        f"{name}: {span!r}" for p in preds for name, span in _spans(p)
        if span not in text and not (name == "time" and ISO_DATE.fullmatch(span))
    ]


def score_page(text: str, golds: list[dict[str, Any]], preds: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts for one page: per field `predicted`, `gold` and `correct`, the statement counts and the
    grounding failures."""
    pairs = pair(preds, golds)
    counts = {f: {"predicted": 0, "gold": 0, "correct": 0} for f in FIELDS}
    for f in FIELDS:
        counts[f]["predicted"] = sum(_present(f, p) for p in preds)
        counts[f]["gold"] = sum(_present(f, g) for g in golds)
        counts[f]["correct"] = sum(_field_agree(f, preds[i], golds[j]) for i, j in pairs)
    return {
        "fields": counts,
        "statements": {"predicted": len(preds), "gold": len(golds), "matched": len(pairs)},
        "grounding_failures": grounding_failures(text, preds),
    }


def ratio(num: float, den: float) -> float | None:
    return round(num / den, 4) if den else None


def score_set(pages: dict[str, dict[str, Any]], predicted: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Score every gold page; a page with no entry in `predicted` counts as no proposals. The result has
    `fields` (precision, recall, counts per field), `statements` (the same for whole statements: matched on at
    least two of subject, verb and object), `grounding_failures` (a count and the first few) and `pages`."""
    totals = {f: {"predicted": 0, "gold": 0, "correct": 0} for f in FIELDS}
    st = {"predicted": 0, "gold": 0, "matched": 0}
    failures: list[str] = []
    per_page: dict[str, Any] = {}
    for pid, page in pages.items():
        r = score_page(page["text"], page["statements"], predicted.get(pid, []))
        per_page[pid] = r
        for f in FIELDS:
            for k in totals[f]:
                totals[f][k] += r["fields"][f][k]
        for k in st:
            st[k] += r["statements"][k]
        failures += [f"{pid} {x}" for x in r["grounding_failures"]]
    fields = {
        f: {**c, "precision": ratio(c["correct"], c["predicted"]), "recall": ratio(c["correct"], c["gold"])}
        for f, c in totals.items()
    }
    return {
        "fields": fields,
        "statements": {**st, "precision": ratio(st["matched"], st["predicted"]),
                       "recall": ratio(st["matched"], st["gold"])},
        "grounding_failures": {"count": len(failures), "first": failures[:10]},
        "pages": per_page,
    }


def spacy_unavailable(language: str) -> str | None:
    """Why the spaCy parser cannot read `language` (no parser for it, or its model is not installed), or None."""
    from fichero_server.knowledge import spacy_svo

    if language not in spacy_svo.MODELS:
        return f"no spaCy parser for language {language!r}"
    if spacy_svo._pipeline(language) is None:  # noqa: SLF001 (the installed-model check)
        return f"spaCy model {spacy_svo.MODELS[language]} is not installed"
    return None


def spacy_statements(text: str, language: str, *, as_engine: bool = False) -> list[dict[str, Any]]:
    """The spaCy tier's proposals for `text`, as gold-shaped statements. `as_engine` runs them through the engine's own
    quality filter and mention linking, as `importers.nlp_draft` does; without it they are the parser's raw proposals."""
    from fichero_server.knowledge import spacy_svo

    triples = spacy_svo.propose_triples(text, language=language)
    if as_engine:
        triples = spacy_svo.link_mentions(spacy_svo.filter_proposals(triples, text)[0])
    return [
        {"subject": t.subject, "verb": t.verb, "object": t.object, "time": t.time_start, "place": t.place,
         "qualifiers": dict(t.qualifiers), "attributed_to": t.attributed_to or ""}
        for t in triples
    ]


def spacy_predictions(pages: dict[str, dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], dict[str, str]]:
    """The spaCy tier's proposals for every gold page, and for each page it could not parse the reason in words.
    No model call is made."""
    predicted: dict[str, list[dict[str, Any]]] = {}
    skipped: dict[str, str] = {}
    for pid, page in pages.items():
        why = spacy_unavailable(page["language"])
        if why:
            skipped[pid] = why
        else:
            predicted[pid] = spacy_statements(page["text"], page["language"])
    return predicted, skipped


def baseline(root: Path) -> dict[str, Any]:
    """The spaCy-tier-only baseline over the gold set at `root`: `score_set` plus the pages it skipped."""
    pages = load_gold(root)
    predicted, skipped = spacy_predictions(pages)
    return {"scored_pages": sorted(predicted), "skipped_pages": skipped, **score_set(pages, predicted)}


if __name__ == "__main__":
    import sys

    result = baseline(Path(sys.argv[1]))
    result.pop("pages")
    print(json.dumps(result, ensure_ascii=False, indent=1))
