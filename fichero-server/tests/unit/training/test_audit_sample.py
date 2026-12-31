"""A seeded random audit sample over all read lines is the scoring reference (#9406, `trust.app.spot-check-three-lines`)."""
from __future__ import annotations

from fichero_server.training import evaluation

LINES = [{"id": f"l{i}", "text": f"line {i}"} for i in range(40)]
CORRECTED = {"l3", "l9", "l17", "l25", "l31"}


def test_audit_sample_draws_from_all_read_lines_seeded():
    got = evaluation.with_audit(LINES, CORRECTED, seed="page-1")
    audit = [ln["id"] for ln in got if ln["source"] == "audit"]
    assert len(audit) == evaluation.AUDIT_LINES and not set(audit) & CORRECTED  # uncorrected lines are drawn
    assert {ln["id"] for ln in got if ln["source"] == "corrected"} == CORRECTED
    assert got == evaluation.with_audit(LINES, CORRECTED, seed="page-1")  # repeats from its seed
    assert audit != [ln["id"] for ln in evaluation.with_audit(LINES, CORRECTED, seed="page-2") if ln["source"] == "audit"]


def test_audit_and_corrected_error_are_reported_apart():
    lines = evaluation.with_audit(LINES, CORRECTED, seed="page-1")
    reads = [ln["text"] if ln["source"] == "corrected" else ln["text"] + "xx" for ln in lines]
    got = evaluation.scores_by_source(lines, reads)
    assert set(got) == {"audit", "corrected"}
    assert got["corrected"]["diplomatic"]["cer"] == 0
    assert got["audit"]["diplomatic"]["cer"] > 0
