"""A seeded random audit sample over all read lines is the scoring reference (#9406, `trust.app.spot-check-three-lines`)."""
from __future__ import annotations

from fichero_server.training import evaluation

LINES = [{"id": f"l{i}", "text": f"line {i}"} for i in range(40)]
CORRECTED = {"l3", "l9", "l17", "l25", "l31"}


def test_audit_sample_draws_from_all_read_lines_seeded():
    ids = [ln["id"] for ln in evaluation.audit_sample(LINES, CORRECTED, seed="page-1")]
    assert len(ids) == evaluation.AUDIT_LINES and not set(ids) & CORRECTED
    for seed in ("a", "b", "c", "d", "e", "f"):  # always three uncorrected lines, whatever the seed
        drawn = evaluation.audit_sample(LINES, CORRECTED, seed=seed)
        assert len(drawn) == evaluation.AUDIT_LINES and not {ln["id"] for ln in drawn} & CORRECTED
    assert ids == [ln["id"] for ln in evaluation.audit_sample(LINES, CORRECTED, seed="page-1")]  # repeats from its seed
    assert ids != [ln["id"] for ln in evaluation.audit_sample(LINES, CORRECTED, seed="page-2")]


def test_audit_and_corrected_error_are_reported_apart():
    page = {"lines": [ln for ln in LINES if ln["id"] in CORRECTED],
            "audit_lines": evaluation.audit_sample(LINES, CORRECTED, seed="page-1")}
    reads = [ln["text"] for ln in page["lines"]]
    got = evaluation.audit_scores(page, reads, lambda lines: [ln["text"] + "xx" for ln in lines])
    assert got["corrected"]["diplomatic"]["cer"] == 0
    assert got["audit"]["diplomatic"]["cer"] > 0
    assert "audit" not in evaluation.audit_scores({**page, "audit_lines": []}, reads, lambda lines: [])
