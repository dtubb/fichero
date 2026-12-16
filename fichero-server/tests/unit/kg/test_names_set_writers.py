"""`kg.teach.one-set-three-writers` (#5536): the spaCy, chat and tag forms of one set agree on every span that
survives, and the spans that do not fall on token edges are counted on the manifest."""
from __future__ import annotations

import json

import spacy
from spacy.tokens import DocBin

from fichero_server.knowledge.names_writers import write_writers

TEXT = "Pedro Ruiz vive en Quibdó. Ruiz firmó."
#           0         1         2         3
# "Pedro Ruiz" 0-10, "Quibdó" 19-25, "Ruiz" 27-31; 2-6 ("dro ") starts inside a token.


def _set(tmp_path):
    rows = [
        {"id": "a", "document": "A", "split": "train", "text_class": "page_text", "text": TEXT,
         "spans": [[0, 10, "person", "e1"], [19, 25, "location", "e2"], [27, 31, "person", "e1"]]},
        {"id": "b", "document": "B", "split": "validation", "text_class": "page_text", "text": TEXT,
         "spans": [[2, 6, "person", "e3"], [0, 10, "person", "e1"]]},
        {"id": "c", "document": "C", "split": "held_out", "text_class": "page_text", "text": "Nada aquí.",
         "spans": []},
    ]
    (tmp_path / "names.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (tmp_path / "manifest.json").write_text(json.dumps({"version": 1, "pages": 3}), encoding="utf-8")


def test_the_three_forms_agree_on_every_surviving_span_and_the_rest_are_counted(tmp_path):
    _set(tmp_path)
    writers = write_writers(tmp_path)

    nlp = spacy.blank("xx")
    from_spacy = {}
    for split in ("train", "validation", "held_out"):
        docs = DocBin().from_bytes((tmp_path / "spacy" / f"{split}.spacy").read_bytes()).get_docs(nlp.vocab)
        for doc in docs:
            from_spacy[doc.text, split] = [(e.text, e.label_) for e in doc.ents]
    chat = {json.loads(ln)["id"]: json.loads(ln) for ln in (tmp_path / "chat.jsonl").read_text().splitlines()}
    bio = {json.loads(ln)["id"]: json.loads(ln) for ln in (tmp_path / "bio.jsonl").read_text().splitlines()}

    expected = {"a": [("Pedro Ruiz", "person"), ("Quibdó", "location"), ("Ruiz", "person")],
                "b": [("Pedro Ruiz", "person")], "c": []}
    assert from_spacy[TEXT, "train"] == expected["a"] and from_spacy[TEXT, "validation"] == expected["b"]
    for page, names in expected.items():
        answer = json.loads(chat[page]["messages"][1]["content"])
        assert [(n["text"], n["kind"]) for n in answer] == names
        assert chat[page]["prompt_version"] is None
        tokens, tags = bio[page]["tokens"], bio[page]["tags"]
        read, i = [], 0
        while i < len(tags):
            if tags[i].startswith("B-"):
                j = i + 1
                while j < len(tags) and tags[j].startswith("I-"):
                    j += 1
                read.append((" ".join(tokens[i:j]), tags[i][2:]))
                i = j
            else:
                i += 1
        assert [(t.replace(" ", ""), k) for t, k in read] == [(t.replace(" ", ""), k) for t, k in names]
    assert chat["a"]["messages"][0]["content"] == TEXT

    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest["pages"] == 3
    assert writers == manifest["writers"]
    assert (writers["spans_written"], writers["spans_dropped"]) == (4, 1)
    assert writers["chat_prompt_version"] == "absent"
