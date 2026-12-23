"""local.worker.swift-infra-fallback (#8422): a GitHub Swift run that failed before compiling (runner not acquired, runner disk full,
cancelled) is INFRA, never a red; a worker's Swift test then runs on the builder's own runners and says so; after INFRA_SWITCH_N infra
results in an hour the default dispatch goes to those runners until a GitHub run succeeds."""
from __future__ import annotations

import pytest

from fichero_builder import actions

NOT_ACQUIRED = "The job was not acquired by Runner of type hosted even after multiple attempts"
DISK_FULL = "System.IO.IOException: No space left on device : '_diag/pages/x.log'"
CANCELLED = "The operation was canceled."
COMPILER = "/w/fichero/A.swift:1:1: error: cannot find 'x' in scope"


@pytest.mark.parametrize("text", [NOT_ACQUIRED, DISK_FULL, CANCELLED])
def test_each_of_the_three_failure_texts_classifies_as_infra(text):
    assert actions.infra_text(text)


def test_a_compiler_error_or_an_empty_text_is_not_infra():
    assert not actions.infra_text(COMPILER) and not actions.infra_text("")


class _Run:
    """A host whose one swift.yml run ends `conclusion`; its failed job carries `notes` as annotations and `steps` as steps."""
    def __init__(self, conclusion="failure", notes=(), steps=()):
        self.conclusion, self.notes, self.steps, self.reruns = conclusion, list(notes), list(steps), []

    def push(self, head, ref):
        return ""

    def dispatch(self, ref, inputs, workflow=None):
        self.key = inputs["key"]

    def runs(self, workflow):
        return [{"id": 5, "title": f"swift {self.key}", "status": "completed", "conclusion": self.conclusion}]

    def jobs(self, run_id):
        return [{"id": 9, "name": "swift", "conclusion": "failure", "steps": [{"name": n, "conclusion": c} for n, c in self.steps]}]

    def annotations(self, job_id):
        return self.notes

    def rerun_failed(self, run_id):
        self.reruns.append(run_id)


def _fetch(h):
    return actions.fetch_swift(".", "a" * 40, "lane", "integration", "tests", [], 600, h=h, clock=lambda: 0.0, sleep=lambda s: None)


@pytest.mark.parametrize("conclusion,notes", [("failure", [NOT_ACQUIRED]), ("failure", [DISK_FULL]), ("cancelled", [])])
def test_a_run_that_never_got_to_compile_is_state_none_infra_and_not_a_red(conclusion, notes):
    h = _Run(conclusion, notes)
    got = _fetch(h)
    assert got["state"] == "none" and got["infra"] is True and got["why"].startswith("infra:"), got
    assert h.reruns == []  # a run no runner took is not rerun on GitHub


def test_a_run_with_a_compiler_error_is_still_a_red():
    got = _fetch(_Run("failure", [COMPILER], steps=[("Build for testing", "failure")]))
    assert got["state"] == "red" and not got.get("infra")


@pytest.mark.parametrize("steps", [
    [("DerivedData and SwiftPM cache", "failure"), ("Build", "skipped")],
    [("Start the clock", "success"), ("DerivedData and SwiftPM cache", "success"), ("Build", "skipped")],
])
def test_fetch_swift_marks_cache_step_failure_as_infra(steps):
    """#8489: a job that failed before its Build step started (a cache or set-up fault, no compiler ran) is infra, never the branch's red."""
    got = _fetch(_Run("failure", [], steps=steps))
    assert got["state"] == "none" and got["infra"] is True, got
