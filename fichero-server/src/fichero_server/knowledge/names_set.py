"""The names set (`kg.teach.names-set-from-corrections`, #5536): one file of lines from the pages a person marked
checked for names, and a manifest beside it.

A line is `{"id", "document", "split", "text_class", "text", "spans": [[start, end, kind, entity_id]]}`: the page's
text and its mentions, read through `export_service.record_mentions`. Left out, and counted on the manifest: pages
with no mark (and how many of those hold confirmed names), pages whose text changed since the mark or whose
standing text differs from the text the spans count in, names a person rejected, spans a person took away, and
names with no place on the page. The split is by document (the page's folder), never by page within one, and the
same pages and rulings give the same bytes.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from fichero_server.knowledge.page_checked import checked_state, stored_mark

TEXT_CLASS = "page_text"  # ponytail: the raw reading's class is written beside it by Step 8.4's writers
SPLITS = ("train", "validation", "held_out")


def _split_of(folders: list[str]) -> dict[str, str]:
    """Each folder to a split: ordered by a hash of its id, the last fifth held out, then a tenth to validate;
    one folder alone is all training."""
    order = sorted(folders, key=lambda f: hashlib.sha256(f.encode()).hexdigest())
    n = len(order)
    held = max(1, n // 5) if n >= 2 else 0
    valid = max(1, n // 10) if n >= 3 else 0
    out = {}
    for i, folder in enumerate(order):
        out[folder] = "held_out" if i >= n - held else "validation" if i >= n - held - valid else "train"
    return out


def _longest_first(mentions: list[dict]) -> list[dict]:
    kept: list[dict] = []
    for m in sorted(mentions, key=lambda m: (-(m["char_end"] - m["char_start"]), m["char_start"], m["entity_id"])):
        if not any(m["char_start"] < k["char_end"] and k["char_start"] < m["char_end"] for k in kept):
            kept.append(m)
    return sorted(kept, key=lambda m: (m["char_start"], m["char_end"], m["entity_id"]))


def build_names_set(db: Any) -> tuple[list[dict], dict]:
    from fichero_server.actions.page_text_cache import STANDING_TEXT, _working_pass_id
    from fichero_server.export_service import record_mentions
    from fichero_server.models import Document
    from fichero_server.models.knowledge import KnowledgeEntity
    from fichero_server.workflows.tools.extractors import MENTIONS_REFUSED

    pages = {d.id: d for d in db.query(Document) if d.page_content}
    mentions = record_mentions(db, pages)
    refused = {e.id: {(r.get("document_id"), r.get("char_start"), r.get("char_end"))
                      for r in (e.metadata or {}).get(MENTIONS_REFUSED, [])} for e in db.all(KnowledgeEntity)}
    by_page: dict[str, list[dict]] = {}
    for m in mentions:
        by_page.setdefault(m["document_id"], []).append(m)

    left = {"pages_not_marked": 0, "pages_not_marked_with_confirmed_names": 0, "pages_text_changed_since_mark": 0,
            "pages_standing_text_differs": 0, "rejected_name": 0, "refused_span": 0, "unanchored": 0,
            "outside_text": 0}
    rows: list[dict] = []
    passes: dict[str, int] = {}
    marked = {i for i, d in pages.items() if stored_mark(d, "names") is not None}
    for doc_id in sorted(set(by_page) | marked):  # a marked page with no names is a page of "not a name"
        doc = pages[doc_id]
        state = checked_state(db, doc, "names")
        if stored_mark(doc, "names") is None:
            left["pages_not_marked"] += 1
            left["pages_not_marked_with_confirmed_names"] += any(
                m["curation_state"] == "verified" for m in by_page.get(doc_id, []))
            continue
        text = doc.page_content
        if not state["checked"]:
            left["pages_text_changed_since_mark"] += 1
            continue
        standing = (doc.metadata or {}).get(STANDING_TEXT)
        if standing is not None and standing != text:
            left["pages_standing_text_differs"] += 1  # the spans count in the page text, not the standing text
            continue
        usable = []
        for m in by_page.get(doc_id, []):
            if m["curation_state"] == "rejected":
                left["rejected_name"] += 1
            elif m["char_start"] is None:
                left["unanchored"] += 1
            elif (doc_id, m["char_start"], m["char_end"]) in refused.get(m["entity_id"], ()):
                left["refused_span"] += 1
            elif not 0 <= m["char_start"] < m["char_end"] <= len(text):
                left["outside_text"] += 1
            else:
                usable.append(m)
        pass_id = _working_pass_id(db, doc_id) or "none"
        passes[pass_id] = passes.get(pass_id, 0) + 1
        rows.append({"id": doc_id, "document": doc.parent_id or doc_id, "text_class": TEXT_CLASS, "text": text,
                     "spans": [[m["char_start"], m["char_end"], m["entity_type"], m["entity_id"]]
                               for m in _longest_first(usable)]})
    splits = _split_of(sorted({r["document"] for r in rows}))
    for r in rows:
        r["split"] = splits[r["document"]]
    per_split = {s: {"pages": sum(r["split"] == s for r in rows),
                     "mentions": sum(len(r["spans"]) for r in rows if r["split"] == s)} for s in SPLITS}
    per_kind: dict[str, int] = {}
    for r in rows:
        for _s, _e, kind, _id in r["spans"]:
            per_kind[kind] = per_kind.get(kind, 0) + 1
    manifest = {"version": 1, "pages": len(rows), "text_passes": dict(sorted(passes.items())),
                "per_split": per_split, "per_kind": dict(sorted(per_kind.items())), "left_out": left}
    return rows, manifest


def _jsonl(rows: list[dict]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode("utf-8")


def write_names_set(db: Any, directory: Path) -> dict:
    """Write `names.jsonl` and `manifest.json` into `directory`; returns the manifest, with the file's hash."""
    rows, manifest = build_names_set(db)
    body = _jsonl(rows)
    manifest = {**manifest, "set_sha256": hashlib.sha256(body).hexdigest()}
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "names.jsonl").write_bytes(body)
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
                                             encoding="utf-8")
    return manifest
