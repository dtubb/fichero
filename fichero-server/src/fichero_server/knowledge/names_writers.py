"""The names set's three writers (`kg.teach.one-set-three-writers`, #5536): every trainer reads `names.jsonl`
through one of these, and none has a set of its own.

* spaCy binary documents, one file a split (`spacy/<split>.spacy`);
* chat lines for a language model (`chat.jsonl`): the page is the question, the names a list of exact text and kind
  the answer;
* tokens with begin and inside tags for a token classifier (`bio.jsonl`).

A span that does not start and end on the edges of the blank tokenizer's tokens cannot be written as a spaCy entity
or as tags. It is dropped from all three, so the three forms agree on every span that survives, and the count of
dropped spans goes on `manifest.json` under `writers`. The chat lines say the prompt version is absent: the names
prompt is not versioned yet. The raw reading's text class is not written (`names_set.TEXT_CLASS`).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fichero_server.knowledge.names_set import SPLITS

LANGUAGE = "xx"  # the multi-language blank: splits on whitespace and punctuation, no model to download


def _align(rows: list[dict], nlp: Any) -> tuple[list[tuple[dict, Any, list[Any]]], int]:
    """Each row with its tokenised page and its spans that fall on token edges, and how many spans did not."""
    out, dropped = [], 0
    for row in rows:
        doc = nlp.make_doc(row["text"])
        kept = []
        for start, end, kind, _entity in row["spans"]:
            span = doc.char_span(start, end, label=kind, alignment_mode="strict")
            if span is None:
                dropped += 1
            else:
                kept.append(span)
        out.append((row, doc, kept))
    return out, dropped


def _chat(row: dict, doc: Any, spans: list[Any]) -> dict:
    names = [{"text": s.text, "kind": s.label_} for s in spans]
    return {"id": row["id"], "split": row["split"], "prompt_version": None,
            "messages": [{"role": "user", "content": row["text"]},
                         {"role": "assistant", "content": json.dumps(names, ensure_ascii=False)}]}


def _bio(row: dict, doc: Any, spans: list[Any]) -> dict:
    tags = ["O"] * len(doc)
    for s in spans:
        tags[s.start] = f"B-{s.label_}"
        for i in range(s.start + 1, s.end):
            tags[i] = f"I-{s.label_}"
    return {"id": row["id"], "split": row["split"], "tokens": [t.text for t in doc], "tags": tags}


def write_writers(directory: Path, *, lang: str = LANGUAGE) -> dict:
    """Write the three forms beside `names.jsonl` in `directory` and add the `writers` key to its manifest."""
    import spacy
    from spacy.tokens import DocBin

    directory = Path(directory)
    rows = [json.loads(line) for line in (directory / "names.jsonl").read_text(encoding="utf-8").splitlines()]
    nlp = spacy.blank(lang)
    aligned, dropped = _align(rows, nlp)
    (directory / "spacy").mkdir(exist_ok=True)
    for split in SPLITS:
        bin_ = DocBin()
        for row, doc, spans in aligned:
            if row["split"] == split:
                doc.ents = spans
                bin_.add(doc)
        (directory / "spacy" / f"{split}.spacy").write_bytes(bin_.to_bytes())
    for name, form in (("chat.jsonl", _chat), ("bio.jsonl", _bio)):
        (directory / name).write_text("".join(json.dumps(form(*a), ensure_ascii=False, sort_keys=True) + "\n"
                                              for a in aligned), encoding="utf-8")
    kept = sum(len(spans) for _r, _d, spans in aligned)
    manifest_file = directory / "manifest.json"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    manifest["writers"] = {"tokenizer": f"spacy.blank({lang})", "spans_written": kept, "spans_dropped": dropped,
                           "chat_prompt_version": "absent", "text_classes": ["page_text"]}
    manifest_file.write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
                             encoding="utf-8")
    return manifest["writers"]
