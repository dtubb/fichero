"""The benchmark corpus is the same bytes every time, public-only, and every page has truth (#8263)."""
from __future__ import annotations

import importlib.util
import json
import re
import sys

import pytest
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("bench_corpus", Path(__file__).parents[3] / "scripts" / "bench_corpus.py")
corpus = importlib.util.module_from_spec(_SPEC)
sys.modules["bench_corpus"] = corpus  # a dataclass in the module looks itself up here
_SPEC.loader.exec_module(corpus)

DPI = 40  # small pages keep the test quick; the generator's logic does not depend on the size


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """The corpus generated twice, once into each of two folders."""
    root = tmp_path_factory.mktemp("corpus")
    return root, corpus.generate(root / "a", 100, DPI), corpus.generate(root / "b", 100, DPI)


def test_two_generations_are_byte_identical(made):
    root, a, b = made
    assert a == b
    assert len(a["files"]) == 300
    for name in a["files"]:
        assert (root / "a" / name).read_bytes() == (root / "b" / name).read_bytes()


def test_the_hundred_pages_have_the_composition(made, tmp_path):
    root, manifest, _ = made
    tmp_path = root / "a"
    kinds = [json.loads((tmp_path / "pages" / f"{n:03d}.json").read_text())["kind"] for n in range(1, 101)]
    assert {k: kinds.count(k) for k in set(kinds)} == {"print1": 20, "print2": 20, "hand": 30, "table": 15, "syriac": 15}
    assert manifest["corpus_sha256"] != corpus.generate(tmp_path / "other", 4, DPI)["corpus_sha256"]


def test_every_page_has_non_empty_truth(made):
    tmp_path = made[0] / "a"
    for n in range(1, 101):
        folder = tmp_path / "pages"
        truth = json.loads((folder / f"{n:03d}.json").read_text())
        assert truth["text"].strip(), n
        assert truth["queries"], n
        assert "<Unicode>" in (folder / f"{n:03d}.xml").read_text(), n
        if truth["kind"] != "syriac":
            assert truth["entities"], n
        for e in truth["entities"]:
            if "start" in e:
                assert truth["text"][e["start"]:e["end"]] == e["text"]


def test_the_corpus_is_public_only(made):
    tmp_path = made[0] / "a"
    allowed = set(corpus.FIRST) | set(corpus.LAST) | set(corpus.PLACES)
    assert (tmp_path / "manifest.json").read_text().count("private_material") == 1
    for n in range(1, 101):
        truth = json.loads((tmp_path / "pages" / f"{n:03d}.json").read_text())
        for e in truth["entities"]:
            if e["label"] == "PERSON":
                assert set(e["text"].split()) <= allowed
            if e["label"] == "PLACE":
                assert e["text"] in allowed
        assert not re.search(r"/Users/|~/Fichero|\.fichero", json.dumps(truth))
    assert "none" == corpus.PROVENANCE["private_material"]
