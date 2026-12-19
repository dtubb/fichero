"""Run the engine's free tier over a dataset and score it, per language. Local models only; no model call is made.

The extraction is the one `importers.nlp_draft.run_nlp_draft` makes (spaCy entities through the draft quality gate,
`spacy_svo` proposals through its shared quality filter and mention linking), minus the database and the document: the same
functions on the same text. A language the free tier has no model for is reported as skipped, never scored as zero.
"""
from __future__ import annotations

import re
from typing import Any

from fichero_server.knowledge.bench import datasets, scorer

_MARKERS = str.maketrans("", "", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def predict_entities(text: str, language: str) -> list[dict[str, Any]]:
    from fichero_server.importers.nlp_draft import passes_draft_quality_gate
    from fichero_server.knowledge import spacy_ner

    return [{"start": s.start, "end": s.end, "type": s.fichero_type, "id": None}
            for s in spacy_ner.extract_entities(text, language=language) if passes_draft_quality_gate(s.text, s.fichero_type)]


def predict_triples(text: str, language: str) -> list[dict[str, Any]]:
    from fichero_server.knowledge import spacy_svo

    kept, _rejected = spacy_svo.filter_proposals(spacy_svo.propose_triples(text, language=language), text)
    return [{"subject": t.subject, "relation": t.verb, "object": t.object, "date": t.time_start}
            for t in spacy_svo.link_mentions(kept)]


def _unavailable(language: str, step: str) -> str | None:
    """Why the free tier cannot read `language` for `step`, or None."""
    from fichero_server.knowledge import spacy_ner, spacy_svo

    if step == "entities":
        lang = spacy_ner.normalize_language(language)
        if lang is None or not spacy_ner.is_pipeline_available(lang):
            return f"no spaCy entity model installed for {language!r}"
    elif language not in spacy_svo.MODELS or spacy_svo._pipeline(language) is None:  # noqa: SLF001 (the installed-model check svo_gold makes)
        return f"no spaCy parser installed for {language!r}"
    return None


def name_only(triples: list[dict[str, Any]]) -> dict[str, Any]:
    """The sentences the paragraph renderer writes for these statements, and how many say only an entity's name."""
    from fichero_server.knowledge.paragraph import render_paragraph_claims
    from fichero_server.models.knowledge import KnowledgeClaim

    names = [t[k] for t in triples for k in ("subject", "object") if t[k]]
    sentences = [
        render_paragraph_claims([KnowledgeClaim(text=t["subject"] or t["object"], svo_subject=t["subject"], svo_verb=t["relation"],
                                                svo_object=t["object"])]).text.translate(_MARKERS)
        for t in triples
    ]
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
            results[lang] = scorer.score_entities([{"gold": d["mentions"], "pred": predict_entities(d["text"], lang)} for d in rows])
        else:
            pairs = [{"gold": d["triples"], "pred": predict_triples(d["text"], lang)} for d in rows]
            results[lang] = {**scorer.score_statements(pairs), "paragraph": name_only([t for p in pairs for t in p["pred"]])}
    return {"dataset": name, "step": step, "limit": limit, "languages": results, "skipped": skipped}
