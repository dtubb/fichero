"""#8220: `failed_reads` reads a run of pages in two queries, not two a page, and sorting does not open a page it
already called blank under the current rule."""
from __future__ import annotations

from fichero_server.models import Document
from fichero_server.recipes import sorting
from fichero_server.recipes.done import NOTHING_FOR_PAGE, failed_reads
from tests.unit.recipes.test_blank_page_is_not_a_failed_read_6130 import _empty_read_page


def test_failed_reads_reads_the_database_the_same_number_of_times_for_one_page_or_ten(db, tmp_path, monkeypatch):
    pages = [_empty_read_page(db, tmp_path, f"p{i}", inked=True) for i in range(10)]
    calls = {"n": 0}
    for name in ("query", "query_fields", "query_fields_in"):
        real = getattr(type(db), name)

        def counted(self, *a, _real=real, **k):
            calls["n"] += 1
            return _real(self, *a, **k)

        monkeypatch.setattr(type(db), name, counted)

    assert failed_reads(db, pages[:1]) == [(pages[0], NOTHING_FOR_PAGE)]
    one = calls["n"]
    calls["n"] = 0
    assert failed_reads(db, pages) == [(page, NOTHING_FOR_PAGE) for page in pages]
    assert calls["n"] == one, "the reads do not grow with the pages"


def test_a_blank_page_set_by_the_current_rule_is_not_looked_at_again(db, tmp_path, monkeypatch):
    page = _empty_read_page(db, tmp_path, "cover", inked=False)
    assert sorting.kinds(db, [page], []) == {page: sorting.BLANK}
    assert db.get(Document, page).attributes[sorting.RULE] == sorting.BLANK_RULE

    import fichero_server.finddocs.job as finddocs_job

    def looked(*_a, **_k):
        raise AssertionError("a blank under the current rule must not be looked at again")

    monkeypatch.setattr(finddocs_job, "blank_versos", looked)
    assert sorting.kinds(db, [page], []) == {page: sorting.BLANK}


def test_a_blank_without_the_rule_stamp_is_looked_at_once_more(db, tmp_path):
    page = _empty_read_page(db, tmp_path, "old", inked=True)
    doc = db.get(Document, page)
    doc.attributes = {sorting.KIND: sorting.BLANK, sorting.SET_BY: sorting.BY_SORTING}  # an older rule's blank
    db.save(doc)

    assert sorting.kinds(db, [page], []) == {}
    assert sorting.KIND not in (db.get(Document, page).attributes or {})
