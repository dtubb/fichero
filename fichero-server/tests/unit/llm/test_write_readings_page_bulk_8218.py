"""`write_readings` writes a page's readings as one action (#8218): one transaction, one derived refresh and one audit
row for the page, each reading still carrying its own provenance; a retry writes nothing twice; a failure halfway
writes none."""
from __future__ import annotations

import pytest

from fichero_server.actions import page_text_cache
from fichero_server.db import Database
from fichero_server.llm.working_lines import cut_words_after_read, write_readings
from fichero_server.models import ActionAudit, Artifact, ContentRepresentation
from tests.unit.api.test_compare_pick_5900 import _lines
from tests.unit.training.test_kraken_training_set import _page, notebook  # noqa: F401  (the fixture)


def _setup(db, tmp_path, notebook):  # noqa: F811
    page = _page(db, tmp_path, "SM_NPQ_C09_001", notebook)
    lines = _lines(db, page)
    assert len(lines) >= 5
    art = Artifact(document_id=page.id, artifact_type="transcription", content="x", model="m", provider="p")
    db.save(art)
    return page, lines, art


def _live(db, page, art):
    return [r for r in db.query(ContentRepresentation, document_id=page.id, derived_from_artifact_id=art.id)
            if not r.retracted_at]


def _write(db, page, art, lines, **kw):
    return write_readings(db, document_id=page.id, readings=[(s.id, f"texto {i}", 0.9) for i, s in enumerate(lines)],
                          artifact_id=art.id, run_id="run-1", level="as_written", tool="step", **kw)


def test_a_page_is_one_transaction_one_refresh_and_one_audit_row(db, tmp_path, notebook, monkeypatch):  # noqa: F811
    page, lines, art = _setup(db, tmp_path, notebook)
    refreshes, transactions = [], []
    real_refresh, real_tx = page_text_cache.refresh_in_transaction, Database.transaction
    monkeypatch.setattr(page_text_cache, "refresh_in_transaction",
                        lambda *a, **k: refreshes.append(1) or real_refresh(*a, **k))
    monkeypatch.setattr(Database, "transaction", lambda self: transactions.append(1) or real_tx(self))
    before = len(db.query(ActionAudit))

    made = _write(db, page, art, lines)

    assert len(made) == len(lines) and len(set(made)) == len(lines)
    assert (len(refreshes), len(transactions), len(db.query(ActionAudit)) - before) == (1, 1, 1)
    rows = {r.segment_id: r for r in _live(db, page, art)}
    assert {s.id: rows[s.id].content for s in lines} == {s.id: f"texto {i}" for i, s in enumerate(lines)}
    assert {(r.producer_model, r.producer_tool, r.producer_run_id, r.machine_confidence) for r in rows.values()} == {
        ("p/m", "step", "run-1", 0.9)}


def test_a_retry_writes_nothing_twice_and_a_retracted_line_is_written_again(db, tmp_path, notebook):  # noqa: F811
    from fichero_server.actions.registry import ActionContext, registry

    page, lines, art = _setup(db, tmp_path, notebook)
    first = _write(db, page, art, lines)
    assert _write(db, page, art, lines) == []
    assert len(_live(db, page, art)) == len(lines)

    registry.invoke(db, "representation.retract", {"representation_id": first[0]},
                    ActionContext(actor="system", is_bootstrap=True))
    again = _write(db, page, art, lines)
    assert len(again) == 1 and len(_live(db, page, art)) == len(lines)


def test_a_failure_halfway_writes_none_of_the_page(db, tmp_path, notebook, monkeypatch):  # noqa: F811
    from fichero_server.api.routes.document import content_representations as module

    page, lines, art = _setup(db, tmp_path, notebook)
    real, calls = module._write_reading, []

    def flaky(db_, params, ctx):
        calls.append(1)
        if len(calls) == 3:
            raise RuntimeError("halfway")
        return real(db_, params, ctx)

    monkeypatch.setattr(module, "_write_reading", flaky)
    with pytest.raises(RuntimeError, match="halfway"):
        _write(db, page, art, lines)
    monkeypatch.setattr(module, "_write_reading", real)
    assert _live(db, page, art) == []
    assert len(_write(db, page, art, lines)) == len(lines)


def test_cut_words_reads_the_segments_and_their_versions_in_one_query(db, tmp_path, notebook, monkeypatch):  # noqa: F811
    from fichero_server.actions.registry import registry

    page, lines, _art = _setup(db, tmp_path, notebook)
    queries, asked = [], {}
    real_query_in = Database.query_in
    monkeypatch.setattr(Database, "query_in",
                        lambda self, model, column, values: queries.append(column) or real_query_in(self, model, column, values))

    def invoke(self, db_, name, raw, ctx, **kw):
        asked.update(raw.get("expected_versions", {}))
        raise RuntimeError("stop before the cut")

    monkeypatch.setattr(type(registry), "invoke", invoke)
    cut_words_after_read(db, page.id, [s.id for s in lines])
    assert queries == ["id"] and asked == {s.id: s.version for s in lines}


def test_a_page_costs_far_fewer_sql_statements_than_one_create_per_line(db, tmp_path, notebook, monkeypatch):  # noqa: F811
    from fichero_server.actions.registry import ActionContext, registry

    page, lines, art = _setup(db, tmp_path, notebook)
    other = Artifact(document_id=page.id, artifact_type="transcription", content="y", model="m", provider="p")
    db.save(other)
    statements = []
    real = Database._execute
    monkeypatch.setattr(Database, "_execute", lambda self, sql, *a, **k: statements.append(sql) or real(self, sql, *a, **k))

    _write(db, page, art, lines)
    bulk, statements[:] = len(statements), []
    ctx = ActionContext(actor="system", is_bootstrap=True)
    for i, s in enumerate(lines):  # what write_readings did before: one `representation.create` per line
        registry.invoke(db, "representation.create", {
            "document_id": page.id, "segment_id": s.id, "kind": "transcription", "content": f"texto {i}",
            "derived_from_artifact_id": other.id, "level": "as_written"}, ctx)
    per_line = len(statements)

    print(f"SQL statements for {len(lines)} readings: one action {bulk}, one create per line {per_line}")
    assert bulk < per_line / 2
