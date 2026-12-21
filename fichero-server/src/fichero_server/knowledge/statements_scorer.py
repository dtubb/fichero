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


#: The parts of a found statement `etp.extract.statements-are-scored-part-by-part` judges. `entity_link` is the pair
#: (subject entity, object entity); every other part is the statement's own key.
PARTS = ("roles", "speaker", "modality", "polarity", "date", "place", "amount", "entity_link")
FEW_PAGES = 10


def _part(st: dict[str, Any], part: str) -> Any:
    if part == "entity_link":
        link = (st.get("subject_entity"), st.get("object_entity"))
        return None if link == (None, None) else link
    return st.get(part)


def _cell(pages: list[str], gold: dict[str, list[dict[str, Any]]], predicted: dict[str, list[dict[str, Any]]],
          runs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    found = missed = refused = 0
    parts: dict[str, dict[str, int]] = {}
    for page in pages:
        preds = predicted.get(page, [])
        for truth in gold.get(page, []):
            pred = next((p for p in preds if all(_parts(p, truth))), None)
            if pred is None:
                missed += 1
                continue
            found += 1
            for part in PARTS:
                want, got = _part(truth, part), _part(pred, part)
                if want is None and got is None:
                    continue
                tally = parts.setdefault(part, {"right": 0, "wrong": 0})
                tally["right" if want == got else "wrong"] += 1
        refused += runs.get(page, {}).get("refused", 0)
    timed = [runs[p] for p in pages if p in runs]
    n = len(pages)
    return {"pages": n, "found": found, "missed": missed, "parts": parts, "refused": refused,
            "cost_per_page": sum(r["cost"] for r in timed) / len(timed) if timed else None,
            "seconds_per_page": sum(r["seconds"] for r in timed) / len(timed) if timed else None,
            "note": None if n >= FEW_PAGES else f"rests on {n} page{'' if n == 1 else 's'}, fewer than ten"}


def score_by_part(gold: dict[str, list[dict[str, Any]]], predicted: dict[str, list[dict[str, Any]]], *,
                  pages: dict[str, dict[str, str]], runs: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """`etp.extract.statements-are-scored-part-by-part` (#7943): score a system's statements against gold pages,
    each page's gold statements the whole truth. A gold statement is found when a prediction on its page matches its
    subject, verb and object as `score_statements` does; each part in `PARTS` of a found statement is right when the
    prediction's value equals the gold one, wrong when it differs or only one side states it, and not judged when
    neither does. `pages` gives each page's `language` and `genre`; `runs` gives a page's spans refused by the gate
    (`refused`), its `cost` and its `seconds`. Cells are reported by language, by genre and in total; a cell on fewer
    than ten pages carries a `note` saying so."""
    runs = runs or {}
    by: dict[str, dict[str, list[str]]] = {"language": {}, "genre": {}}
    for page in sorted(pages):
        for key in by:
            by[key].setdefault(pages[page][key], []).append(page)
    return {"by_language": {k: _cell(v, gold, predicted, runs) for k, v in by["language"].items()},
            "by_genre": {k: _cell(v, gold, predicted, runs) for k, v in by["genre"].items()},
            "total": _cell(sorted(pages), gold, predicted, runs)}


#: `etp.extract.gold-set-spans-domains-and-languages` (#7943): what the gold set must cover, as the line words it.
#: A page record is `{"genre", "language" (ISO 639-1), "script" (ISO 15924), "source", "licence", "transcribed_by",
#: "held_out", "living_people", "invented", "permission", "label", "citation"}`; the statements are not part of it,
#: so reading coverage never reads a held-out page's content.
DOCUMENTARY_GENRES = ("will", "sale", "baptism", "deposition", "inventory", "auction", "account", "certification")
OTHER_GENRES = ("excavation record", "museum catalogue entry", "interview", "newspaper article",
                "notebook of observations", "letter", "literary passage")
LANGUAGES = ("es", "en", "fr", "pt", "ar", "la")
LATIN_OR_ARABIC = ("Latn", "Arab")
RECORDED = ("source", "licence", "transcribed_by")
MACHINE_READ_CREDIT = "Transcription: Fichero project (machine-read)"
MACHINE_READ_LABEL = "uncorrected machine transcription"
CITATION = ("archive", "series", "signature", "folio")


def gold_set_coverage(pages: dict[str, dict[str, Any]]) -> list[str]:
    """Where the gold set falls short of `etp.extract.gold-set-spans-domains-and-languages`, one sentence a gap;
    an empty list when it meets the line. Documentary genres (`DOCUMENTARY_GENRES`)
    must be at least half the pages; every one of `OTHER_GENRES` and `LANGUAGES` must appear, and
    one script that is neither Latin nor Arabic; at least a third of the pages must be held out."""
    gaps: list[str] = []
    n = len(pages)
    genres = {p.get("genre") for p in pages.values()}
    documentary = sum(1 for p in pages.values() if p.get("genre") in DOCUMENTARY_GENRES)
    if documentary * 2 < n:
        gaps.append(f"documentary genres are {documentary} of {n} pages, fewer than half")
    gaps += [f"no page of the genre {g!r}" for g in OTHER_GENRES if g not in genres]
    languages = {p.get("language") for p in pages.values()}
    gaps += [f"no page in the language {lang!r}" for lang in LANGUAGES if lang not in languages]
    if not any(p.get("script") and p["script"] not in LATIN_OR_ARABIC for p in pages.values()):
        gaps.append("no page in a script that is neither Latin nor Arabic")
    held = sum(1 for p in pages.values() if p.get("held_out"))
    if held * 3 < n:
        gaps.append(f"{held} of {n} pages are held out, fewer than a third")
    for page, rec in sorted(pages.items()):
        gaps += [f"page {page} records no {field}" for field in RECORDED if not rec.get(field)]
        if rec.get("living_people") and not rec.get("invented"):
            gaps.append(f"page {page} names living people and is not invented")
        if rec.get("transcribed_by") == MACHINE_READ_CREDIT:
            if rec.get("label") != MACHINE_READ_LABEL:
                gaps.append(f"page {page} is machine-read and is not labelled {MACHINE_READ_LABEL!r}")
            citation = rec.get("citation") or {}
            gaps += [f"page {page} is machine-read and its citation names no {f}" for f in CITATION
                     if not citation.get(f)]
    return gaps


def may_send_to_cloud(page: dict[str, Any]) -> bool:
    """Only public-domain, invented and expressly permitted gold pages are sent to a cloud model."""
    return page.get("licence") == "public-domain" or bool(page.get("invented")) or bool(page.get("permission"))
