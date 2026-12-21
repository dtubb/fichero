"""Run the engine's free tier over a dataset and score it, per language. Local models only; no model call is made.

The extraction is the one `importers.nlp_draft.run_nlp_draft` makes (spaCy entities through the draft quality gate,
`spacy_svo` proposals through its shared quality filter and mention linking), minus the database and the document: the same
functions on the same text. A language the free tier has no model for is reported as skipped, never scored as zero.
"""
from __future__ import annotations

import re
from typing import Any

from fichero_server.knowledge import svo_gold
from fichero_server.knowledge.bench import datasets, scorer



def predict_entities(text: str, language: str) -> list[dict[str, Any]]:
    from fichero_server.importers.nlp_draft import passes_draft_quality_gate
    from fichero_server.knowledge import spacy_ner

    return [{"start": start, "end": end, "type": s.fichero_type, "id": None, "text": s.text}
            for s in spacy_ner.extract_entities(text, language=language) if passes_draft_quality_gate(s.text, s.fichero_type)
            for start, end in (s.occurrences or ((s.start, s.end),))]


def assign_ids(per_doc: list[list[dict[str, Any]]]) -> None:
    """Give each predicted mention the id of its alias cluster over the whole language's mentions: the engine's own merge
    (`spacy_ner.cluster_aliases`), so the merge scores measure it."""
    from fichero_server.knowledge import spacy_ner

    spans = {(m["text"], m["type"]): spacy_ner.EntitySpan(text=m["text"], fichero_type=m["type"], start=0, end=0, label="")
             for preds in per_doc for m in preds}
    canonical = {(name, c.fichero_type): c.text for c, aliases in spacy_ner.cluster_aliases(list(spans.values())).items() for name in (c.text, *aliases)}
    for preds in per_doc:
        for m in preds:
            m["id"] = f"{m['type']}:{canonical[(m['text'], m['type'])]}"


def predict_triples(text: str, language: str) -> list[dict[str, Any]]:
    return [{"subject": t["subject"], "relation": t["verb"], "object": t["object"], "date": t["time"]}
            for t in svo_gold.spacy_statements(text, language, as_engine=True)]


def _unavailable(language: str, step: str) -> str | None:
    """Why the free tier cannot read `language` for `step`, or None."""
    if step == "entities":
        from fichero_server.knowledge import spacy_ner

        lang = spacy_ner.normalize_language(language)
        if lang is None or not spacy_ner.is_pipeline_available(lang):
            return f"no spaCy entity model installed for {language!r}"
        return None
    return svo_gold.spacy_unavailable(language)


def name_only(triples: list[dict[str, Any]]) -> dict[str, Any]:
    """The sentences the claim-text composer writes for these statements, and how many say only an entity's name."""
    from fichero_server.knowledge._common import compose_claim_sentence

    names = [t[k] for t in triples for k in ("subject", "object") if t[k]]
    sentences = [compose_claim_sentence(t["subject"], t["relation"], t["object"]) for t in triples]
    return scorer.name_only_share(sentences, names)


def run_dataset(name: str, *, limit: int | None = None, languages: set[str] | None = None) -> dict[str, Any]:
    """`{"dataset", "step", "languages": {lang: scores}, "skipped": {lang: reason}}`."""
    step, load = datasets.LOADERS[name]
    docs = load(limit=limit, languages=languages)
    by_lang: dict[str, list[dict[str, Any]]] = {}
    for d in docs:
        by_lang.setdefault(d["language"], []).append(d)
    results: dict[str, Any] = {}
    skipped: dict[str, str] = {}
    for lang, rows in sorted(by_lang.items()):
        why = _unavailable(lang, step)
        if why:
            skipped[lang] = why
        elif step == "entities":
            preds = [predict_entities(d["text"], lang) for d in rows]
            assign_ids(preds)
            results[lang] = scorer.score_entities([{"gold": d["mentions"], "pred": p} for d, p in zip(rows, preds)])
        else:
            pairs = [{"gold": d["triples"], "pred": predict_triples(d["text"], lang)} for d in rows]
            results[lang] = {**scorer.score_statements(pairs), "paragraph": name_only([t for p in pairs for t in p["pred"]])}
    return {"dataset": name, "step": step, "limit": limit, "languages": results, "skipped": skipped}
