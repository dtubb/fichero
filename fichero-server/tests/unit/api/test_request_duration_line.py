"""speed.engine.every-route-logs-its-duration (#6549, #6896): every request writes one PERF line with its route template,
status, duration and answer bytes."""

from __future__ import annotations

import logging


LOGGER = "fichero_server.api.request_duration"


def _lines(caplog):
    return [r.getMessage() for r in caplog.records if r.name == LOGGER]


def test_a_request_writes_one_line_with_the_route_template_status_duration_and_bytes(client, db, caplog):
    from fichero_server.models import DocType, Document

    doc = Document(name="Line", doc_type=DocType.folder)
    db.save(doc)
    with caplog.at_level(logging.INFO, logger=LOGGER):
        response = client.get(f"/api/documents/{doc.id}")
    assert response.status_code == 200
    mine = [m for m in _lines(caplog) if "route=/api/documents/{doc_id} " in m]
    assert len(mine) == 1, _lines(caplog)
    line = mine[0]
    assert line.startswith("PERF http.request ") and "method=GET" in line and "status=200" in line
    assert "duration_ms=" in line and f"bytes={len(response.content)}" in line
    assert doc.id not in line  # the template, not the id


def test_health_polling_writes_no_line(client, caplog):
    with caplog.at_level(logging.INFO, logger=LOGGER):
        client.get("/api/health")
    assert not [m for m in _lines(caplog) if "route=/api/health" in m]


def test_a_short_id_that_matches_an_earlier_segment_still_logs_the_template(client, caplog):
    with caplog.at_level(logging.INFO, logger=LOGGER):
        client.get("/api/documents/a")
    mine = [m for m in _lines(caplog) if "route=/api/documents/{doc_id} " in m]
    assert len(mine) == 1, _lines(caplog)
    assert "route=/api/documents/a " not in mine[0]
