"""`training.eval.names-precision-recall`, `kg.teach.names-scorer` (#8125): the names tagger that lands on this Mac
is scored on the held-out pages by the shared names scorer, not spaCy's aggregate evaluator: a mention is right
when start, end and kind all match; a kind with fewer than 20 checked mentions reads "too few to judge"."""
from __future__ import annotations

from pathlib import Path

import spacy
from spacy.tokens import DocBin

from fichero_server.knowledge.names_scorer import MIN_CHECKED, TOO_FEW
from fichero_server.training import spacy_names_local as trainer

TEXT = "Pedro Ruiz vive en Lima."


def _held_out_dir(tmp_path: Path) -> Path:
    nlp = spacy.blank("xx")
    doc = nlp.make_doc(TEXT)
    doc.ents = [doc.char_span(0, 10, label="person"), doc.char_span(19, 23, label="location")]
    (tmp_path / "set" / "spacy").mkdir(parents=True)
    (tmp_path / "set" / "spacy" / "held_out.spacy").write_bytes(DocBin(docs=[doc]).to_bytes())
    return tmp_path / "set"


def _pipeline(tmp_path: Path) -> Path:
    nlp = spacy.blank("xx")
    ruler = nlp.add_pipe("entity_ruler")
    # "Pedro" alone is a boundary error; "Lima" tagged as a person is a wrong kind.
    ruler.add_patterns([{"label": "person", "pattern": "Pedro"}, {"label": "person", "pattern": "Lima"}])
    nlp.to_disk(tmp_path / "pipe")
    return tmp_path / "pipe"


def test_the_held_out_score_is_the_shared_strict_score_with_too_few_to_judge(tmp_path):
    scores = trainer._held_out(_pipeline(tmp_path), _held_out_dir(tmp_path))

    assert scores is not None
    strict = scores["overall"]["strict"]
    assert (strict["precision"], strict["recall"], strict["f1"]) == (0.0, 0.0, 0.0)
    assert scores["overall"]["checked"] == 2 and scores["overall"]["predicted"] == 2
    assert scores["per_kind"]["person"]["checked"] < MIN_CHECKED
    assert scores["per_kind"]["person"]["reading"] == TOO_FEW
    assert scores["ranking_f1"] is None
    assert {r["error"] for r in scores["errors"]["table"]} == {"wrong_boundary", "wrong_kind"}
