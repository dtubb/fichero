"""Guardrail over `recipes.start.START_JOBS` (#8267): every job Start runs is either covered by a per-step harness test
below or named in `NOT_YET_COVERED`; a new step kind lands in neither and fails here. `NOT_YET_COVERED` only shrinks."""
from __future__ import annotations

from pathlib import Path

from fichero_server.recipes.start import START_JOBS

PERF = Path(__file__).parent
STEP_HARNESS = "test_recipe_step_harness.py"
EXTRACTION = "test_recipe_steps_extraction_and_output.py"

COVERED = {
    "prepare-the-image": STEP_HARNESS, "split-pages": STEP_HARNESS, "find-regions": STEP_HARNESS,
    "find-lines": STEP_HARNESS, "leave-out": STEP_HARNESS,
    "read-a-line": EXTRACTION, "find-names-tag-words": EXTRACTION, "work-out-dates": EXTRACTION,
    "find-documents-in-a-folder": EXTRACTION, "find-statements": EXTRACTION,
    "describe-for-the-catalogue": EXTRACTION, "make-a-vector": EXTRACTION, "export": EXTRACTION, "publish": EXTRACTION,
}
#: Jobs with no per-step harness test yet (their end-to-end tests live in tests/unit/recipes).
NOT_YET_COVERED = frozenset({
    "check", "check-the-script", "correct", "extract-to-a-table", "find-the-script", "find-where-readers-disagree",
    "read-a-page", "split-into-entries", "tie-text-to-lines", "train-a-model", "transcribe-speech",
    "translate-transliterate-normalise",
})


def test_every_runnable_recipe_job_has_harness_coverage():
    assert not set(COVERED) & NOT_YET_COVERED, "a job is either covered or not yet covered"
    unlisted = START_JOBS - set(COVERED) - NOT_YET_COVERED
    assert not unlisted, f"a new step kind needs a per-step harness test: {sorted(unlisted)}"
    gone = (set(COVERED) | NOT_YET_COVERED) - START_JOBS
    assert not gone, f"jobs Start no longer runs: {sorted(gone)}"
    for job, test in COVERED.items():
        assert (PERF / test).is_file(), (job, test)
