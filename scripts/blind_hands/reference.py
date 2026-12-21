"""The reference behind a figure (#7356, `hands.truth.reference-is-a-persons-or-says-so`,
`hands.truth.every-figure-says-its-reference`).

A page is *person-checked* when a person checked every one of its lines (the engine's `made_by_a_person` rule counts
`person_checked_lines`), *model-checked* when no person did and `reference_model` names the frontier model whose
reading is the reference, and *unchecked* otherwise (a half-corrected page); `figures` refuses an unchecked page.
Person-checked and model-checked pages never share a mean: each kind gets its own figure, the model-checked one is
called "agreement", and each carries the count of person-checked and of model-checked lines behind it. A figure holds
a number only from the report half, and only after `MIN_DECISIONS` checked lines or `MIN_PAGES_PER_HALF` pages in
each half; below that it says "not enough checked yet" and holds no number.
"""

from __future__ import annotations

PERSON, MODEL, UNCHECKED = "person-checked", "model-checked", "unchecked"
MIN_DECISIONS, MIN_PAGES_PER_HALF = 100, 5
NOT_ENOUGH = "not enough checked yet"


class ReferenceError(ValueError):
    pass


def reference_kind(page: dict) -> str:
    if page["lines"] > 0 and page["person_checked_lines"] >= page["lines"]:
        return PERSON
    if page.get("reference_model") and page["person_checked_lines"] == 0:
        return MODEL
    return UNCHECKED


def figures(pages: list[dict]) -> dict[str, dict]:
    """One figure per reference kind present: `{"value" | None, "name", "line"?, line counts, "pages", "decisions"}`.

    A page is `{"id", "half": "fit"|"report", "lines", "person_checked_lines", "reference_model", "cer"}`."""
    by_kind: dict[str, list[dict]] = {PERSON: [], MODEL: []}
    for page in pages:
        kind = reference_kind(page)
        if kind == UNCHECKED:
            raise ReferenceError(f"page {page['id']!r} has no checked reference: a person checked "
                                 f"{page['person_checked_lines']} of {page['lines']} lines and no model reference is named")
        by_kind[kind].append(page)
    out = {}
    for kind, rows in by_kind.items():
        if not rows:
            continue
        report = [p for p in rows if p["half"] == "report"]
        fit = [p for p in rows if p["half"] == "fit"]
        decisions = sum(p["lines"] for p in report)
        enough = decisions >= MIN_DECISIONS or (len(report) >= MIN_PAGES_PER_HALF and len(fit) >= MIN_PAGES_PER_HALF)
        fig = {"reference_kind": kind, "name": "error" if kind == PERSON else "agreement",
               "person_checked_lines": sum(p["person_checked_lines"] for p in rows),
               "model_checked_lines": sum(p["lines"] for p in rows if kind == MODEL),
               "pages": len(report), "decisions": decisions, "value": None}
        if enough:
            fig["value"] = sum(p["cer"] * p["lines"] for p in report) / decisions
        else:
            fig["line"] = NOT_ENOUGH
        out[kind] = fig
    return out


def claim_rows(rows: list[dict]) -> list[dict]:
    """The rows of a claim report, which never holds a model-checked one."""
    for row in rows:
        if row["reference_kind"] != PERSON:
            raise ReferenceError(f"the claim report refuses the model-checked row of hand {row.get('hand')!r}")
    return rows
