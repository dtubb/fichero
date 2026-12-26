"""Sign-sequence counts against a shuffled corpus (`decipher.seq.counts`, `decipher.seq.baselines`; #5333).

The real page is eScriptorium's ALTO of Clm 13027 fol. 38r: its lines are the sign sequences.
"""

from __future__ import annotations

from collections import Counter

import pytest

import fichero_server.api.routes.document.format_import  # noqa: F401
import fichero_server.api.routes.document.signs  # noqa: F401
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.routes.document.sign_sequences import count_signs
from fichero_server.models import ContentRepresentation, DocType, Document, FileType, Status
from tests.unit.api.test_declared_signs import MUFI_PAGE

pytestmark = pytest.mark.source_model

CTX = ActionContext(actor="palaeographer", library_path=None, is_bootstrap=True)


@pytest.fixture
def page(db):
    doc = Document(name="clm13027-38r.jpg", doc_type=DocType.file, file_type=FileType.image,
                   path="/p/clm13027-38r.jpg", status=Status.completed)
    db.save(doc)
    registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(MUFI_PAGE)}, CTX)
    return doc


class TestCounts:
    def test_frequency_rank_hapaxes_and_line_position(self):
        rows = count_signs(["ab c", "ba", "ab"], shuffles=0)
        by = {r["sign"]: r for r in rows}
        assert by["a"]["frequency"] == 3 and by["b"]["frequency"] == 3 and by["c"]["frequency"] == 1
        assert by["c"]["hapax"] is True and by["a"]["hapax"] is False
        assert by["a"]["rank"] == 1 and by["c"]["rank"] == 2  # dense: signs tied on frequency share a rank
        # Spaces separate nothing here: a sign is a non-space character; first/last are per line.
        assert (by["a"]["first"], by["a"]["last"]) == (2, 1)
        assert (by["c"]["first"], by["c"]["last"]) == (0, 1)

    def test_a_position_that_the_shuffled_corpus_does_not_reproduce_stands_clear(self):
        rows = count_signs(["ab"] * 30, shuffles=200)
        a = next(r for r in rows if r["sign"] == "a")
        assert a["baseline"]["first_mean"] < 20 and a["first"] == 30
        assert a["baseline"]["stands_clear"] is True

    def test_a_count_a_shuffle_reproduces_says_it_does_not_stand_clear(self):
        rows = count_signs(["a"] * 5, shuffles=50)
        assert rows[0]["baseline"]["stands_clear"] is False

    def test_the_same_seed_gives_the_same_baseline(self):
        lines = ["abcab", "cabba", "bcacb"]
        assert count_signs(lines, shuffles=40, seed=3) == count_signs(lines, shuffles=40, seed=3)


class TestTheRoute:
    def test_counts_over_a_real_page_match_its_readings(self, db, client, page):
        body = client.get("/api/signs/sequences/counts", params={"document_ids": page.id, "shuffles": 20}).json()
        lines = [r.content for r in db.all(ContentRepresentation)
                 if r.document_id == page.id and r.segment_id and r.producer_tool != "line-from-its-words"]
        expected = Counter(ch for line in lines for ch in line if not ch.isspace())
        assert {s["sign"]: s["frequency"] for s in body["signs"]} == dict(expected)
        assert body["lines"] == len(lines) and body["withheld"] == 0
        assert body["shuffles"] == 20 and body["signs"][0]["rank"] == 1
