"""Unit tests for scripts/spec_pipeline.py.

Proves the deterministic hand-off state machine (creative director, 2026-09-18): every
illegal state a-g fires, a clean fixture passes, `queue` orders deterministically, `brief`
renders the behavior + issue + standing rules, `--offline` reports its own blindness rather
than reporting green by absence, and a missing specs dir exits 2. Also proves the four
refinements (creative director, 2026-09-18 follow-up): rule (c) exempts arrow ("→ #N
increment K") citations, the baseline ratchet fails only on NEW illegal states and on a
baselined entry that no longer occurs, rule (g) sees an empty milestone via the dedicated
milestone listing, and `queue --kind retag` lists the doc-fixable (b/d/e) debt grouped by
spec. Runs OFFLINE — GitHub data is always injected via a fixture (env var or monkeypatched
function), never the network.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "spec_pipeline.py"
#: The repo root, so the "every package that ships tests" check reads the real tree
#: rather than whatever directory pytest was started from.
_REPO_ROOT = Path(__file__).resolve().parents[4]
_SPEC = importlib.util.spec_from_file_location("spec_pipeline", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)  # type: ignore[attr-defined]

#: The REAL roots, captured before `_isolate` monkeypatches them per test. A test that
#: asks "does the script look in every package that ships tests" must read the shipped
#: value, not the fixture's two-element stand-in.
_REAL_TEST_ROOTS = [str(root) for root in _mod.TEST_ROOTS]


def _seed_test_file(tmp_path: Path, rel: str, body: str) -> Path:
    # rel is relative to tmp_path itself, matching the TEST_ROOTS the _isolate fixture sets
    # (tmp_path/"fichero"/"Tests" and tmp_path/"fichero-server"/"tests").
    root = tmp_path / rel
    root.parent.mkdir(parents=True, exist_ok=True)
    root.write_text(body, encoding="utf-8")
    return root.parent


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    """Every test gets its own specs dir, test roots, and baseline file; nothing here should
    touch the real repo tree or the network. `get_milestones` is left as the REAL
    implementation unless a test stubs it (via `_fake_issues`'s default or explicitly) — so
    the env-var-injection test for it still exercises real code."""
    specs_dir = tmp_path / "docs" / "contributor_manual" / "specs"
    monkeypatch.setattr(_mod, "SPECS_DIR", specs_dir)
    monkeypatch.setattr(_mod, "TEST_ROOTS", [tmp_path / "fichero" / "Tests", tmp_path / "fichero-server" / "tests"])
    monkeypatch.setattr(_mod, "AGENT_WORK_DIR", tmp_path / "agent-work")
    monkeypatch.setattr(_mod, "BASELINE_PATH", tmp_path / "spec_pipeline_baseline.json")
    monkeypatch.setattr(_mod, "NON_SPEC_MILESTONES_PATH", tmp_path / "does_not_exist_allowlist.json")
    monkeypatch.delenv("SPEC_PIPELINE_FAKE_ISSUES", raising=False)
    monkeypatch.delenv("SPEC_PIPELINE_FAKE_MILESTONES", raising=False)
    return tmp_path


def _seed(tmp_path: Path, body: str, rel: str = "ui/example.md") -> None:
    p = _mod.SPECS_DIR / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")


def _fake_issues(monkeypatch, issues: list[dict]) -> None:
    monkeypatch.setattr(_mod, "get_issues", lambda offline: None if offline else issues)
    # Default milestones view derived from the faked issues' own milestone titles, so a
    # test that doesn't care about rule (g) doesn't need to stub it explicitly. A test that
    # DOES care about rule (g) re-stubs `get_milestones` itself, after calling this.
    titles = sorted({(i.get("milestone") or {}).get("title") for i in issues if i.get("milestone")})
    monkeypatch.setattr(_mod, "get_milestones", lambda offline: None if offline else [{"title": t} for t in titles])


def _capture_json(fn, /, **kwargs) -> list:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn(**kwargs)
    return json.loads(buf.getvalue())


def _check(offline=False, strict=False, update_baseline=False):
    return _mod.cmd_check(offline=offline, strict=strict, update_baseline=update_baseline)


CLEAN_SPEC = """# Example — Design Spec

> Milestone: modes-to-panes
> Manual: TBD — n/a for this fixture

## Behaviors

- `m2p.thing-works` — **[OK]** the thing works. Pinned by `ThingWorksTests`. (#100)
- `m2p.thing-broken` — **[BROKEN]** the thing is broken. (#101)
"""

ISSUES_CLEAN = [
    {"number": 100, "state": "CLOSED", "milestone": {"title": "modes-to-panes"}, "labels": [], "title": "thing works", "assignees": []},
    {"number": 101, "state": "OPEN", "milestone": {"title": "modes-to-panes"}, "labels": [], "title": "thing broken", "assignees": []},
]


def test_clean_fixture_passes(tmp_path, monkeypatch):
    _seed(tmp_path, CLEAN_SPEC)
    _seed_test_file(tmp_path, "fichero/Tests/ThingWorksTests.swift", "struct ThingWorksTests {}")
    _fake_issues(monkeypatch, ISSUES_CLEAN)
    assert _check() == 0


# Rule (a): broken/gap/partial/missing with no cited issue.
RULE_A_SPEC = """# Spec

## Behaviors

- `m2p.no-issue` — **[BROKEN]** this cites nothing.
"""


def test_rule_a_broken_with_no_issue_fails(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_A_SPEC)
    _fake_issues(monkeypatch, [])
    assert _check() == 1


# Rule (b): cites a CLOSED issue while still tagged broken.
RULE_B_SPEC = """# Spec

## Behaviors

- `m2p.stale-tag` — **[BROKEN]** cites a closed issue. (#200)
"""


def test_rule_b_closed_issue_still_broken_fails(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_B_SPEC)
    _fake_issues(monkeypatch, [
        {"number": 200, "state": "CLOSED", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    assert _check() == 1


BRACE_IN_STRING_SPEC = """# Spec

## Behaviors

- `m2p.late-method` — **[OK]** works. Pinned by `BracesTests.testLateMethod`.
"""

# A brace inside a string literal and inside a comment. Counting braces textually
# closes the class at the literal and hides every method below it.
BRACES_SWIFT = """final class BracesTests: XCTestCase {
    func testEarlyMethod() {
        let json = "{\\"a\\": 1}"
        let closing = "}"
        // a brace in a comment: }
        XCTAssertNotNil(json + closing)
    }

    func testLateMethod() {
        XCTAssertTrue(true)
    }
}
"""


def test_a_brace_inside_a_string_does_not_end_the_class(tmp_path, monkeypatch):
    """Methods below a string containing a brace must still be indexed.

    Live case: `SelectAllVisibleSurfaceTests` has braces inside literals, the
    running depth hit zero part-way down, and every method after that was
    invisible — so the spec's citation of a method that genuinely exists was
    reported missing.

    That direction of failure is the dangerous one. A guard saying a real test
    does not exist invites the honest fix of deleting the citation, which loses
    a true pin and leaves the behaviour looking unproven.
    """
    _seed(tmp_path, BRACE_IN_STRING_SPEC)
    _seed_test_file(tmp_path, "fichero/Tests/BracesTests.swift", BRACES_SWIFT)
    _fake_issues(monkeypatch, [])
    assert _check() == 0


RULE_D_PARTIAL_DANGLING_SPEC = """# Spec

## Behaviors

- `m2p.partly` — **[PARTIAL]** half built. Pinned by `GoneTests`. (#310)
"""


def test_rule_d_catches_a_dangling_citation_on_a_PARTIAL(tmp_path, monkeypatch):
    """A cited test must EXIST whatever the tag, not only on [OK].

    Live case: `kg.view.filter-bar-at-bottom` is [PARTIAL] and cited three
    `KGTableFilterBarPlacementTests` methods that had been deleted when that
    file was split into guardrails. Nothing said a word, because rule (d)
    skipped every non-[OK] behaviour.

    A dangling citation is arguably WORSE on a [PARTIAL]: that tag is what
    someone reads to learn how much is already proven, so pointing them at a
    test that does not exist makes the spec claim evidence it does not have.
    """
    _seed(tmp_path, RULE_D_PARTIAL_DANGLING_SPEC)
    _fake_issues(monkeypatch, [
        {"number": 310, "state": "OPEN", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    assert _check() == 1


RULE_D_GAP_NO_TEST_SPEC = """# Spec

## Behaviors

- `m2p.unbuilt` — **[GAP]** not built at all. (#311)
"""


def test_rule_d_does_not_demand_a_test_from_a_GAP(tmp_path, monkeypatch):
    """The other half of rule (d) stays [OK]-only. A [GAP] is unbuilt by
    definition, so requiring it to cite a test would flag every honest one —
    which is how a rule becomes noise and then gets baselined."""
    _seed(tmp_path, RULE_D_GAP_NO_TEST_SPEC)
    _fake_issues(monkeypatch, [
        {"number": 311, "state": "OPEN", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    assert _check() == 0


RULE_E_ARROW_SPEC = """# Spec

## Behaviors

- `m2p.done` — **[OK]** works. Pinned by `SomeTests`. See → #300 for the badge.
"""


def test_rule_e_ignores_an_arrow_citation(tmp_path, monkeypatch):
    """"→ #300" points at related work; it does not claim the issue owns this.

    This project's convention is that an arrow citation is a deliberate pointer
    at another tracked issue. Rule (c) already honours it via `plain_issues`;
    rule (e) read it as "you ticked this while its issue is open" and flagged
    `source.reading.maker-set-by-engine`, which is [OK] with a passing test and
    points at two open defects about the badge that READS its value. One
    convention, understood the same way by both rules.
    """
    _seed(tmp_path, RULE_E_ARROW_SPEC)
    _seed_test_file(tmp_path, "fichero/Tests/SomeTests.swift", "struct SomeTests {}")
    _fake_issues(monkeypatch, [
        {"number": 300, "state": "OPEN", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    assert _check() == 0


RULE_E_PLAIN_SPEC = """# Spec

## Behaviors

- `m2p.ticked-early` — **[OK]** works. Pinned by `SomeTests`. (#301)
"""


def test_rule_e_still_flags_a_plain_citation_of_an_open_issue(tmp_path, monkeypatch):
    """The carve-out must not swallow the case rule (e) exists for: a behaviour
    ticked [OK] whose OWN issue is still open."""
    _seed(tmp_path, RULE_E_PLAIN_SPEC)
    _seed_test_file(tmp_path, "fichero/Tests/SomeTests.swift", "struct SomeTests {}")
    _fake_issues(monkeypatch, [
        {"number": 301, "state": "OPEN", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    assert _check() == 1


RULE_B_PARTIAL_SPEC = """# Spec

## Behaviors

- `m2p.partly-fixed` — **[PARTIAL]** fixed for #200's finding; rest tracked. (#200, #201)
"""


def test_rule_b_passes_when_one_cited_issue_is_still_open(tmp_path, monkeypatch):
    """A broken behaviour needs an OPEN OWNER, not all-open citations.

    The common shape is a `[PARTIAL]` naming the closed issue whose specific
    finding it DID fix alongside the open issue tracking the remainder. That is
    a correct, fully-tracked state with no action available, and flagging it
    was two of this rule's five findings on 2026-09-26.
    """
    _seed(tmp_path, RULE_B_PARTIAL_SPEC)
    _fake_issues(monkeypatch, [
        {"number": 200, "state": "CLOSED", "milestone": None, "labels": [], "title": "x", "assignees": []},
        {"number": 201, "state": "OPEN", "milestone": None, "labels": [], "title": "y", "assignees": []},
    ])
    assert _check() == 0


def test_rule_b_still_fails_when_every_cited_issue_is_closed(tmp_path, monkeypatch):
    """The carve-out above must not widen into "cites more than one issue".

    Two closed issues is still a behaviour tagged broken with nobody owning it.
    """
    _seed(tmp_path, RULE_B_PARTIAL_SPEC)
    _fake_issues(monkeypatch, [
        {"number": 200, "state": "CLOSED", "milestone": None, "labels": [], "title": "x", "assignees": []},
        {"number": 201, "state": "CLOSED", "milestone": None, "labels": [], "title": "y", "assignees": []},
    ])
    assert _check() == 1


# Rule (c): cited issue's milestone != the spec's declared milestone — PLAIN citation only.
RULE_C_SPEC = """# Spec

> Milestone: modes-to-panes

## Behaviors

- `m2p.wrong-milestone` — **[GAP]** cites an issue on the wrong milestone. (#300)
"""

RULE_C_ARROW_SPEC = """# Spec

> Milestone: modes-to-panes

## Behaviors

- `m2p.superseded` — **[GAP]** superseded by an epic increment on another milestone. (→ #300 increment 2)
"""


def test_rule_c_milestone_mismatch_fails(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_C_SPEC)
    _fake_issues(monkeypatch, [
        {"number": 300, "state": "OPEN", "milestone": {"title": "workflows"}, "labels": [], "title": "x", "assignees": []},
    ])
    # The spec's own declared milestone ("modes-to-panes") also exists on GitHub, so this
    # test isolates rule (c) — it shouldn't also trip rule (g). "workflows" itself has no
    # spec, but rule (g) only flags a milestone that HAS ISSUES with no spec, so leaving it
    # off the live-milestones list here (only its issue exists, via get_issues) keeps rule
    # (g) irrelevant to this test.
    monkeypatch.setattr(_mod, "get_milestones", lambda offline: [{"title": "modes-to-panes"}])
    assert _check() == 1


def test_rule_c_arrow_citation_is_exempt(tmp_path, monkeypatch):
    # Same cross-milestone shape as the failing case above, but cited with "→" — a
    # deliberate pointer to another tracked epic, not a milestone-hygiene mistake.
    _seed(tmp_path, RULE_C_ARROW_SPEC)
    _fake_issues(monkeypatch, [
        {"number": 300, "state": "OPEN", "milestone": {"title": "workflows"}, "labels": [], "title": "x", "assignees": []},
    ])
    monkeypatch.setattr(_mod, "get_milestones", lambda offline: [{"title": "modes-to-panes"}])
    assert _check() == 0


# Rule (d): [OK] with no test, and [OK] citing a test that doesn't exist.
RULE_D_NO_TEST = """# Spec

## Behaviors

- `m2p.ok-no-test` — **[OK]** works, cites nothing.
"""

RULE_D_MISSING_TEST = """# Spec

## Behaviors

- `m2p.ok-missing-test` — **[OK]** works. Pinned by `NoSuchTests`.
"""


def test_rule_d_ok_with_no_test_fails(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_NO_TEST)
    _fake_issues(monkeypatch, [])
    assert _check() == 1


def test_rule_d_ok_with_nonexistent_test_fails(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST)
    _fake_issues(monkeypatch, [])
    assert _check() == 1


def test_rule_d_ok_with_real_test_passes(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace("NoSuchTests", "RealThingTests"))
    _seed_test_file(tmp_path, "fichero/Tests/RealThingTests.swift", "struct RealThingTests {}")
    _fake_issues(monkeypatch, [])
    assert _check() == 0


# --- rule (d) recognizer shapes (creative-director, 2026-09-18 follow-up): a spec citing
# `FooTests.method` or a pytest node id is MORE precise than a bare class name, and that
# precision should be verified, not discarded — a cited method that doesn't exist in its
# class IS a real finding, not just a reformatting nuisance.

SWIFT_TEST_CLASS_WITH_METHODS = """struct FooTests {
    func testAlpha() {}
    func testBeta() {}
}
"""

PYTEST_CLASS_WITH_METHODS = """class TestFoo:
    def test_alpha(self):
        pass

    def test_beta(self):
        pass


def test_top_level():
    pass
"""


def test_rule_d_bare_pytest_style_class_resolves(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace("NoSuchTests", "TestFoo"))
    _seed_test_file(tmp_path, "fichero-server/tests/test_foo.py", PYTEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 0


def test_rule_d_class_dot_method_resolves_when_method_exists(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace("Pinned by `NoSuchTests`.", "Pinned by `FooTests.testAlpha`."))
    _seed_test_file(tmp_path, "fichero/Tests/FooTests.swift", SWIFT_TEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 0


def test_rule_d_class_dot_method_fails_when_method_missing(tmp_path, monkeypatch):
    # The class is real; the cited METHOD is not — this must still fail, not silently pass
    # just because the class resolves.
    _seed(tmp_path, RULE_D_MISSING_TEST.replace("Pinned by `NoSuchTests`.", "Pinned by `FooTests.testNoSuchMethod`."))
    _seed_test_file(tmp_path, "fichero/Tests/FooTests.swift", SWIFT_TEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 1


def test_rule_d_class_dot_method_fails_when_class_missing(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace("Pinned by `NoSuchTests`.", "Pinned by `GhostTests.testAlpha`."))
    _fake_issues(monkeypatch, [])
    assert _check() == 1


def test_rule_d_swift_path_ending_in_tests_swift_resolves(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace(
        "Pinned by `NoSuchTests`.",
        "Pinned by `fichero/Tests/Unit/general/FooTests.swift`."))
    _seed_test_file(tmp_path, "fichero/Tests/Unit/general/FooTests.swift", SWIFT_TEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 0


def test_rule_d_swift_path_ending_in_tests_swift_fails_when_missing(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace(
        "Pinned by `NoSuchTests`.",
        "Pinned by `fichero/Tests/Unit/general/GhostTests.swift`."))
    _fake_issues(monkeypatch, [])
    assert _check() == 1


def test_rule_d_bare_swift_filename_is_a_path_not_a_class_dot_method(tmp_path, monkeypatch):
    """`` `BatchServiceTests.swift` `` (a BARE filename, backtick directly before the
    class-shaped name) must resolve as a path citation — CITATION_CLASS_METHOD_RE
    alone would misread this as class=BatchServiceTests, method=swift, which then
    fails to resolve (no method literally named `swift`) even though the file
    genuinely exists."""
    _seed(tmp_path, RULE_D_MISSING_TEST.replace(
        "Pinned by `NoSuchTests`.",
        "Pinned by `BatchServiceTests.swift`."))
    _seed_test_file(tmp_path, "fichero/Tests/Unit/general/BatchServiceTests.swift", "struct BatchServiceTests {}")
    _fake_issues(monkeypatch, [])
    assert _check() == 0


def test_rule_d_pytest_bare_file_resolves(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace("Pinned by `NoSuchTests`.", "Pinned by `test_foo.py`."))
    _seed_test_file(tmp_path, "fichero-server/tests/test_foo.py", PYTEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 0


def test_rule_d_pytest_node_id_class_and_method_resolves(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace(
        "Pinned by `NoSuchTests`.", "Pinned by `test_foo.py::TestFoo::test_alpha`."))
    _seed_test_file(tmp_path, "fichero-server/tests/test_foo.py", PYTEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 0


def test_rule_d_pytest_node_id_fails_when_method_missing(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace(
        "Pinned by `NoSuchTests`.", "Pinned by `test_foo.py::TestFoo::test_no_such_method`."))
    _seed_test_file(tmp_path, "fichero-server/tests/test_foo.py", PYTEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 1


def test_rule_d_pytest_node_id_top_level_function_resolves(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace(
        "Pinned by `NoSuchTests`.", "Pinned by `test_foo.py::test_top_level`."))
    _seed_test_file(tmp_path, "fichero-server/tests/test_foo.py", PYTEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 0


def test_rule_d_pytest_node_id_fails_when_top_level_function_missing(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_D_MISSING_TEST.replace(
        "Pinned by `NoSuchTests`.", "Pinned by `test_foo.py::test_does_not_exist`."))
    _seed_test_file(tmp_path, "fichero-server/tests/test_foo.py", PYTEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 1


def test_rule_d_source_symbol_dot_method_is_not_a_test_citation(tmp_path, monkeypatch):
    # `WorkflowSavePolicy.canAutoSave` is a SOURCE reference, not a test — the class name
    # doesn't look like a test class (no "Tests" suffix / "Test" prefix), so it must not be
    # treated as an (unresolvable) test citation. This behavior cites a real class
    # separately so it still passes overall.
    spec = RULE_D_MISSING_TEST.replace(
        "Pinned by `NoSuchTests`.",
        "See `WorkflowSavePolicy.canAutoSave`. Pinned by `FooTests`.")
    _seed(tmp_path, spec)
    _seed_test_file(tmp_path, "fichero/Tests/FooTests.swift", SWIFT_TEST_CLASS_WITH_METHODS)
    _fake_issues(monkeypatch, [])
    assert _check() == 0


# Rule (e): [OK] citing an issue that is still OPEN.
RULE_E_SPEC = """# Spec

## Behaviors

- `m2p.ok-open-issue` — **[OK]** works. Pinned by `SomeTests`. (#400)
"""


def test_rule_e_ok_cites_open_issue_fails(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_E_SPEC)
    _seed_test_file(tmp_path, "fichero/Tests/SomeTests.swift", "struct SomeTests {}")
    _fake_issues(monkeypatch, [
        {"number": 400, "state": "OPEN", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    assert _check() == 1


def test_rule_e_ok_cites_closed_issue_passes(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_E_SPEC)
    _seed_test_file(tmp_path, "fichero/Tests/SomeTests.swift", "struct SomeTests {}")
    _fake_issues(monkeypatch, [
        {"number": 400, "state": "CLOSED", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    assert _check() == 0


# Rule (g): a live GitHub milestone with no spec — including one with ZERO issues, which
# `gh issue list` alone would never surface (the blind spot the second fetch closes).
def test_rule_g_empty_milestone_with_no_spec_fails(tmp_path, monkeypatch):
    _seed(tmp_path, CLEAN_SPEC)  # declares Milestone: modes-to-panes, nothing else
    _fake_issues(monkeypatch, ISSUES_CLEAN)
    monkeypatch.setattr(_mod, "get_milestones", lambda offline: [
        {"title": "modes-to-panes"},
        {"title": "some-orphan-surface"},  # no spec declares this milestone; zero issues
    ])
    assert _check() == 1


def test_rule_g_workstream_bucket_milestone_is_exempt(tmp_path, monkeypatch):
    _seed(tmp_path, CLEAN_SPEC)
    _seed_test_file(tmp_path, "fichero/Tests/ThingWorksTests.swift", "struct ThingWorksTests {}")
    _fake_issues(monkeypatch, ISSUES_CLEAN)
    monkeypatch.setattr(_mod, "get_milestones", lambda offline: [
        {"title": "modes-to-panes"},
        {"title": "Bugs"},
    ])
    assert _check() == 0


# --- Rule (g) scope (creative-director cross-check, 2026-09-18): a milestone's state and
# open-issue count decide whether it's a finding at all, and which message it gets. Four
# combinations, all against a milestone with no spec and not a workstream bucket.

def _check_with_milestones(tmp_path, monkeypatch, extra_milestones):
    _seed(tmp_path, CLEAN_SPEC)
    _seed_test_file(tmp_path, "fichero/Tests/ThingWorksTests.swift", "struct ThingWorksTests {}")
    _fake_issues(monkeypatch, ISSUES_CLEAN)
    monkeypatch.setattr(_mod, "get_milestones", lambda offline: [{"title": "modes-to-panes"}] + extra_milestones)


def test_rule_g_closed_milestone_with_zero_open_issues_is_not_a_finding(tmp_path, monkeypatch):
    # Dead — GitHub already keeps it out of the way. Not process debt.
    _check_with_milestones(tmp_path, monkeypatch, [
        {"number": 900, "title": "some-dead-surface", "state": "closed", "open_issues": 0},
    ])
    assert _check() == 0


def test_rule_g_closed_milestone_with_open_issues_still_fails(tmp_path, monkeypatch, capsys):
    _check_with_milestones(tmp_path, monkeypatch, [
        {"number": 901, "title": "some-closed-but-not-dead", "state": "closed", "open_issues": 3},
    ])
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1
    assert "CLOSED but holds 3 open issue" in out


def test_rule_g_open_milestone_with_zero_open_issues_fails_suggesting_close(tmp_path, monkeypatch, capsys):
    _check_with_milestones(tmp_path, monkeypatch, [
        {"number": 902, "title": "some-empty-open-surface", "state": "open", "open_issues": 0},
    ])
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1
    assert "zero open issues and no spec — consider closing it" in out


def test_rule_g_open_milestone_with_open_issues_fails_asking_for_a_spec(tmp_path, monkeypatch, capsys):
    _check_with_milestones(tmp_path, monkeypatch, [
        {"number": 903, "title": "some-live-surface", "state": "open", "open_issues": 5},
    ])
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1
    assert "has no spec declaring" in out


# --- The non-spec-milestone allowlist: shrink-only, same contract as
# check_spec_broken_has_issue.py's GRANDFATHERED_FILES.

def test_rule_g_allowlisted_milestone_is_exempt(tmp_path, monkeypatch):
    monkeypatch.setattr(_mod, "NON_SPEC_MILESTONES_PATH", tmp_path / "allowlist.json")
    _mod.NON_SPEC_MILESTONES_PATH.write_text(json.dumps([
        {"number": 904, "title": "a-real-program-bucket", "reason": "release/hygiene bucket, not a surface"},
    ]), encoding="utf-8")
    _check_with_milestones(tmp_path, monkeypatch, [
        {"number": 904, "title": "a-real-program-bucket", "state": "open", "open_issues": 7},
    ])
    assert _check() == 0


def test_rule_g_allowlist_stale_entry_fails_when_milestone_gone(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(_mod, "NON_SPEC_MILESTONES_PATH", tmp_path / "allowlist.json")
    _mod.NON_SPEC_MILESTONES_PATH.write_text(json.dumps([
        {"number": 905, "title": "a-milestone-that-no-longer-exists", "reason": "was a bucket"},
    ]), encoding="utf-8")
    _check_with_milestones(tmp_path, monkeypatch, [])  # #905 is not among the live milestones
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1
    assert "no longer exists on GitHub" in out


def test_rule_g_allowlist_entry_now_specced_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(_mod, "NON_SPEC_MILESTONES_PATH", tmp_path / "allowlist.json")
    _mod.NON_SPEC_MILESTONES_PATH.write_text(json.dumps([
        {"number": 906, "title": "modes-to-panes", "reason": "stale — this now has a spec"},
    ]), encoding="utf-8")
    _check_with_milestones(tmp_path, monkeypatch, [
        {"number": 906, "title": "modes-to-panes", "state": "open", "open_issues": 2},
    ])
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1
    assert "now has a spec declaring it" in out


def test_rule_g_allowlist_entry_without_reason_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(_mod, "NON_SPEC_MILESTONES_PATH", tmp_path / "allowlist.json")
    _mod.NON_SPEC_MILESTONES_PATH.write_text(json.dumps([
        {"number": 907, "title": "a-bucket-with-no-reason", "reason": ""},
    ]), encoding="utf-8")
    _check_with_milestones(tmp_path, monkeypatch, [
        {"number": 907, "title": "a-bucket-with-no-reason", "state": "open", "open_issues": 1},
    ])
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1
    assert "has no `reason`" in out


# --- rule (h): [CONVENTION] governance --------------------------------------------------

CONVENTION_SPEC_HARNESS_OK = """# Spec

## Behaviors

- `h.thing` — **[CONVENTION]** a human discipline, not a code path — no test can pin it.
"""

CONVENTION_SPEC_NO_REASON = """# Spec

## Behaviors

- `h.thing` — **[CONVENTION]** a bare tag with nothing explaining itself.
"""


def test_rule_h_convention_in_harness_with_reason_is_registered_only(tmp_path, monkeypatch, capsys):
    _seed(tmp_path, CONVENTION_SPEC_HARNESS_OK, rel="harness/example.md")
    _fake_issues(monkeypatch, [])
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1  # not yet baselined
    assert "`h.thing` [CONVENTION] — registered" in out
    assert "outside" not in out
    assert "no reason clause" not in out


def test_rule_h_convention_outside_harness_fails(tmp_path, monkeypatch, capsys):
    _seed(tmp_path, CONVENTION_SPEC_HARNESS_OK, rel="ui/example.md")
    _fake_issues(monkeypatch, [])
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1
    assert "used outside a specs/harness/ process spec" in out


def test_rule_h_convention_with_no_reason_fails(tmp_path, monkeypatch, capsys):
    _seed(tmp_path, CONVENTION_SPEC_NO_REASON, rel="harness/example.md")
    _fake_issues(monkeypatch, [])
    rc = _check()
    out = capsys.readouterr().out
    assert rc == 1
    assert "carries no reason clause" in out


def test_rule_h_compliant_convention_can_be_baselined_and_stays_green(tmp_path, monkeypatch):
    _seed(tmp_path, CONVENTION_SPEC_HARNESS_OK, rel="harness/example.md")
    _fake_issues(monkeypatch, [])
    assert _check(update_baseline=True) == 0
    assert _check() == 0  # registered, baselined, no location/reason problems


def test_rule_h_new_convention_fails_the_shrink_only_ceiling(tmp_path, monkeypatch):
    _seed(tmp_path, CONVENTION_SPEC_HARNESS_OK, rel="harness/example.md")
    _fake_issues(monkeypatch, [])
    assert _check(update_baseline=True) == 0
    # A second convention appears, unbaselined — the ceiling must not silently absorb it.
    second = CONVENTION_SPEC_HARNESS_OK.replace("h.thing", "h.another-thing")
    _seed(tmp_path, second, rel="harness/second.md")
    assert _check() == 1


def test_rule_h_does_not_count_convention_as_a_tagged_ok_behavior(tmp_path, monkeypatch):
    # CONVENTION is excluded from rule (d)'s test-citation requirement (only [OK] triggers it).
    _seed(tmp_path, CONVENTION_SPEC_HARNESS_OK, rel="harness/example.md")
    _fake_issues(monkeypatch, [])
    behaviors = _mod.load_behaviors()
    assert behaviors[0].tag == "CONVENTION"
    assert not any(f.rule == "d" for f in _mod._collect_findings(offline=False, strict=False)[0])


# --offline: never green-by-absence.
def test_offline_reports_blindness_and_only_runs_offline_rules(tmp_path, monkeypatch, capsys):
    _seed(tmp_path, RULE_B_SPEC)  # would fail rule (b) online; offline can't see it
    rc = _check(offline=True)
    out = capsys.readouterr().out
    assert "OFFLINE" in out
    assert rc == 0  # rule (a) is satisfied (it cites #200); rule (b) is invisible offline


def test_offline_still_catches_offline_rule_a(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_A_SPEC)
    assert _check(offline=True) == 1


# Missing specs dir -> exit 2 (via main(), which gates on SPECS_DIR.exists()).
def test_missing_specs_dir_exits_2(tmp_path, monkeypatch):
    monkeypatch.setattr(_mod, "SPECS_DIR", tmp_path / "does_not_exist")
    assert _mod.main(["check"]) == 2
    assert _mod.main(["queue"]) == 2
    assert _mod.main(["brief", "whatever"]) == 2


def test_status_exits_0_even_with_missing_specs_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(_mod, "SPECS_DIR", tmp_path / "does_not_exist")
    assert _mod.main(["status"]) == 0


# --- baseline ratchet ------------------------------------------------------------------

def test_update_baseline_writes_sorted_and_idempotent(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_A_SPEC)  # one rule-a illegal state
    _fake_issues(monkeypatch, [])
    assert _check(update_baseline=True) == 0
    assert _mod.BASELINE_PATH.exists()
    first = _mod.BASELINE_PATH.read_text(encoding="utf-8")
    data = json.loads(first)
    assert data == [{"rule": "a", "spec": str(_mod.SPECS_DIR / "ui/example.md").replace("\\", "/"), "key": "m2p.no-issue"}]
    # Re-running --update-baseline with nothing changed is a byte-for-byte no-op.
    assert _check(update_baseline=True) == 0
    assert _mod.BASELINE_PATH.read_text(encoding="utf-8") == first


def test_check_passes_against_its_own_baseline(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_A_SPEC)
    _fake_issues(monkeypatch, [])
    assert _check(update_baseline=True) == 0
    assert _check() == 0  # same illegal state, now baselined debt, not a fresh failure


def test_check_fails_on_new_illegal_state_not_in_baseline(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_A_SPEC)
    _fake_issues(monkeypatch, [])
    assert _check(update_baseline=True) == 0
    # A second, un-baselined illegal state appears.
    _seed(tmp_path, RULE_B_SPEC, "ui/second.md")
    _fake_issues(monkeypatch, [
        {"number": 200, "state": "CLOSED", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    assert _check() == 1


def test_check_fails_when_baselined_entry_no_longer_occurs(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_A_SPEC)
    _fake_issues(monkeypatch, [])
    assert _check(update_baseline=True) == 0
    # Fixed at the source, but nobody re-ran --update-baseline to shrink the list.
    _seed(tmp_path, CLEAN_SPEC.replace("m2p.thing-broken", "m2p.no-issue-renamed"))
    _fake_issues(monkeypatch, ISSUES_CLEAN)
    _seed_test_file(tmp_path, "fichero/Tests/ThingWorksTests.swift", "struct ThingWorksTests {}")
    assert _check() == 1


# --- queue ordering: deterministic by (milestone priority, tag severity, spec order) -----

QUEUE_SPEC = """# Spec

> Milestone: workflows

## Behaviors

- `q.gap-workflows` — **[GAP]** a gap on workflows. (#501)
- `q.broken-workflows` — **[BROKEN]** a broken on workflows. (#502)
"""

QUEUE_SPEC_2 = """# Spec 2

> Milestone: modes-to-panes

## Behaviors

- `q.partial-m2p` — **[PARTIAL]** a partial on modes-to-panes. (#503)
"""


def test_queue_orders_by_milestone_priority_then_tag_severity(tmp_path, monkeypatch):
    _seed(tmp_path, QUEUE_SPEC, "ui/workflows.md")
    _seed(tmp_path, QUEUE_SPEC_2, "ui/modes-to-panes.md")
    issues = [
        {"number": 501, "state": "OPEN", "milestone": {"title": "workflows"}, "labels": [], "title": "gap", "assignees": []},
        {"number": 502, "state": "OPEN", "milestone": {"title": "workflows"}, "labels": [], "title": "broken", "assignees": []},
        {"number": 503, "state": "OPEN", "milestone": {"title": "modes-to-panes"}, "labels": [], "title": "partial", "assignees": []},
    ]
    monkeypatch.setattr(_mod, "get_issues", lambda offline: issues)
    items = _capture_json(_mod.cmd_queue, milestone_filter=None, limit=None, as_json=True, offline=False)
    ids = [it["id"] for it in items]
    # modes-to-panes outranks workflows (priority list); within workflows, BROKEN before GAP.
    assert ids == ["q.partial-m2p", "q.broken-workflows", "q.gap-workflows"]


def test_queue_excludes_claimed_and_closed_issues(tmp_path, monkeypatch):
    _seed(tmp_path, QUEUE_SPEC, "ui/workflows.md")
    issues = [
        {"number": 501, "state": "CLOSED", "milestone": {"title": "workflows"}, "labels": [], "title": "gap", "assignees": []},
        {"number": 502, "state": "OPEN", "milestone": {"title": "workflows"}, "labels": [], "title": "broken", "assignees": [{"login": "someone"}]},
    ]
    monkeypatch.setattr(_mod, "get_issues", lambda offline: issues)
    items = _capture_json(_mod.cmd_queue, milestone_filter=None, limit=None, as_json=True, offline=False)
    assert items == []


def test_queue_limit_truncates_after_sorting(tmp_path, monkeypatch):
    _seed(tmp_path, QUEUE_SPEC, "ui/workflows.md")
    _seed(tmp_path, QUEUE_SPEC_2, "ui/modes-to-panes.md")
    issues = [
        {"number": 501, "state": "OPEN", "milestone": {"title": "workflows"}, "labels": [], "title": "gap", "assignees": []},
        {"number": 502, "state": "OPEN", "milestone": {"title": "workflows"}, "labels": [], "title": "broken", "assignees": []},
        {"number": 503, "state": "OPEN", "milestone": {"title": "modes-to-panes"}, "labels": [], "title": "partial", "assignees": []},
    ]
    monkeypatch.setattr(_mod, "get_issues", lambda offline: issues)
    items = _capture_json(_mod.cmd_queue, milestone_filter=None, limit=1, as_json=True, offline=False)
    assert [it["id"] for it in items] == ["q.partial-m2p"]


# --- queue --kind retag: the doc-fixable (b/d/e) debt, grouped by spec -------------------

RETAG_SPEC = """# Spec

## Behaviors

- `retag.stale` — **[BROKEN]** cites a closed issue. (#600)
- `retag.no-test` — **[OK]** works, cites nothing.
"""


def test_queue_retag_lists_rule_b_and_d_grouped_by_spec(tmp_path, monkeypatch):
    _seed(tmp_path, RETAG_SPEC, "ui/retag.md")
    _fake_issues(monkeypatch, [
        {"number": 600, "state": "CLOSED", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    items = _capture_json(_mod.cmd_queue, milestone_filter=None, limit=None, as_json=True, offline=False, kind="retag")
    rules = {it["rule"] for it in items}
    assert rules == {"b", "d"}
    assert all(it["spec"].endswith("ui/retag.md") for it in items)


def test_queue_default_kind_is_code(tmp_path, monkeypatch):
    _seed(tmp_path, RETAG_SPEC, "ui/retag.md")
    _fake_issues(monkeypatch, [
        {"number": 600, "state": "CLOSED", "milestone": None, "labels": [], "title": "x", "assignees": []},
    ])
    # Default queue (code work) excludes the rule-b/d debt entirely: #600 is CLOSED so
    # retag.stale isn't dispatchable code work either — the default queue is empty here.
    items = _capture_json(_mod.cmd_queue, milestone_filter=None, limit=None, as_json=True, offline=False)
    assert items == []


# --- brief ---------------------------------------------------------------------------

def test_brief_renders_behavior_issue_and_rules(tmp_path, monkeypatch, capsys):
    _seed(tmp_path, RULE_A_SPEC)
    monkeypatch.setattr(_mod, "get_issues", lambda offline: [
        {"number": 999, "state": "OPEN", "milestone": None, "labels": [], "title": "the issue title", "assignees": []},
    ])
    # RULE_A_SPEC's behavior cites no issue; use a spec that does for a fuller render.
    _seed(tmp_path, """# Spec

## Behaviors

- `m2p.briefable` — **[GAP]** something to brief. (#999)
""", "ui/briefable.md")
    rc = _mod.cmd_brief("m2p.briefable", offline=False)
    out = capsys.readouterr().out
    assert rc == 0
    assert "m2p.briefable" in out
    assert "#999" in out
    assert "the issue title" in out
    assert "git stash" in out  # standing rules present
    assert "swiftc -parse" in out
    assert "status:in-progress" in out


def test_brief_unknown_behavior_fails(tmp_path, monkeypatch):
    _seed(tmp_path, RULE_A_SPEC)
    assert _mod.cmd_brief("no.such.behavior", offline=True) == 1


# --- status: always exits 0 -----------------------------------------------------------

def test_status_counts_by_tag(tmp_path, monkeypatch, capsys):
    _seed(tmp_path, CLEAN_SPEC)
    rc = _mod.cmd_status()
    out = capsys.readouterr().out
    assert rc == 0
    assert "OK spec_pipeline status" in out


# --- agent-work ------------------------------------------------------------------------

def test_agent_work_triages_folded_historical_untriaged(tmp_path, monkeypatch, capsys):
    agent_work = tmp_path / "agent-work"
    agent_work.mkdir()
    (agent_work / "folded.md").write_text("some review notes", encoding="utf-8")
    (agent_work / "historical.md").write_text("HISTORICAL\n\nold stuff", encoding="utf-8")
    (agent_work / "untriaged.md").write_text("nobody has looked at this", encoding="utf-8")
    monkeypatch.setattr(_mod, "AGENT_WORK_DIR", agent_work)
    _seed(tmp_path, f"# Spec\n\nSources folded in: {agent_work / 'folded.md'}\n")
    rc = _mod.cmd_agent_work()
    out = capsys.readouterr().out
    assert rc == 0
    assert "1 FOLDED" in out
    assert "1 HISTORICAL" in out
    assert "1 UNTRIAGED" in out
    assert "untriaged.md" in out


def test_agent_work_missing_dir_is_info_only(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(_mod, "AGENT_WORK_DIR", tmp_path / "no-such-dir")
    rc = _mod.cmd_agent_work()
    out = capsys.readouterr().out
    assert rc == 0
    assert "INFO" in out


# --- env-var fake-data injection (the other supported fixture path) --------------------

def test_env_var_fake_issues_injection(tmp_path, monkeypatch):
    fake_path = tmp_path / "fake_issues.json"
    fake_path.write_text(json.dumps(ISSUES_CLEAN), encoding="utf-8")
    monkeypatch.setenv("SPEC_PIPELINE_FAKE_ISSUES", str(fake_path))
    result = _mod.get_issues(offline=False)
    assert result == ISSUES_CLEAN


def test_env_var_fake_milestones_injection(tmp_path, monkeypatch):
    fake = [{"title": "modes-to-panes", "state": "open"}]
    fake_path = tmp_path / "fake_milestones.json"
    fake_path.write_text(json.dumps(fake), encoding="utf-8")
    monkeypatch.setenv("SPEC_PIPELINE_FAKE_MILESTONES", str(fake_path))
    result = _mod.get_milestones(offline=False)
    assert result == fake


# --- truncation guard (2026-09-18 bug): `gh issue list --limit N` returning exactly N
# results proves nothing about what comes after — a low limit against a large repo (4139
# issues here, limit was 1000) made rules c/e/f/g silently blind to everything older than
# the fetch window while `check` still reported green. `_check_not_truncated` must fail
# loud, and `get_issues` must actually call it.

def test_check_not_truncated_raises_when_result_count_equals_limit():
    with pytest.raises(SystemExit) as exc_info:
        _mod._check_not_truncated([{"n": 1}, {"n": 2}, {"n": 3}], limit=3, source="test fetch")
    assert exc_info.value.code == 2


def test_check_not_truncated_raises_when_result_count_exceeds_limit():
    # Shouldn't happen with a real `--limit`, but the check is a >= guard, not a ==
    # coincidence check — prove it doesn't require an exact match.
    with pytest.raises(SystemExit) as exc_info:
        _mod._check_not_truncated([{"n": 1}, {"n": 2}, {"n": 3}, {"n": 4}], limit=3, source="test fetch")
    assert exc_info.value.code == 2


def test_check_not_truncated_passes_when_below_limit():
    _mod._check_not_truncated([{"n": 1}, {"n": 2}], limit=3, source="test fetch")  # no raise


def _fake_gh_process(stdout: str, returncode: int = 0):
    class _FakeCompletedProcess:
        pass

    proc = _FakeCompletedProcess()
    proc.returncode = returncode
    proc.stdout = stdout
    proc.stderr = ""
    return proc


def test_get_issues_fails_when_fetch_hits_the_limit(monkeypatch):
    monkeypatch.setattr(_mod, "GH_ISSUE_FETCH_LIMIT", 2)
    monkeypatch.setattr(_mod.shutil, "which", lambda name: "/usr/bin/gh")
    fake_issues = [{"number": 1, "state": "OPEN"}, {"number": 2, "state": "OPEN"}]
    monkeypatch.setattr(_mod.subprocess, "run", lambda *a, **k: _fake_gh_process(json.dumps(fake_issues)))
    with pytest.raises(SystemExit) as exc_info:
        _mod.get_issues(offline=False)
    assert exc_info.value.code == 2


def test_get_issues_passes_when_fetch_is_below_the_limit(monkeypatch):
    monkeypatch.setattr(_mod, "GH_ISSUE_FETCH_LIMIT", 3)
    monkeypatch.setattr(_mod.shutil, "which", lambda name: "/usr/bin/gh")
    fake_issues = [{"number": 1, "state": "OPEN"}, {"number": 2, "state": "OPEN"}]
    monkeypatch.setattr(_mod.subprocess, "run", lambda *a, **k: _fake_gh_process(json.dumps(fake_issues)))
    result = _mod.get_issues(offline=False)
    assert result == fake_issues


# --- pipeline.check.gh-failure-exits-2: without --offline, a missing `gh` exits 2 rather
# than silently skipping every GitHub-dependent rule (2026-09-18, spec-pipeline.md's own
# rule-d burn-down).

def test_get_issues_fails_when_gh_is_missing(monkeypatch):
    monkeypatch.setattr(_mod.shutil, "which", lambda name: None)
    with pytest.raises(SystemExit) as exc_info:
        _mod.get_issues(offline=False)
    assert exc_info.value.code == 2


# --- pipeline.not-in-gate: the script's name must never match verify_all.sh's `check_*.py`
# auto-discovery glob (`scripts/verify_all.sh`'s `for guardrail in scripts/check_*.py`) — a
# rename back to that pattern would silently pull a network-dependent check into the offline
# gate.

def test_script_name_does_not_match_verify_all_check_glob():
    import fnmatch
    assert not fnmatch.fnmatch(_SCRIPT.name, "check_*.py")


# Rule (i): tagged GAP/BROKEN while the tests already mention the node id. An INFO, never a
# failure — see `_stale_gap_infos` for why, and `test_rule_i_is_never_a_failure` for the proof.
RULE_I_SPEC = """# Spec

> Milestone: modes-to-panes
> Manual: TBD — n/a for this fixture

## Behaviors

- `m2p.built-but-tagged-gap` — **[GAP]** somebody built this and never moved the tag. (#101)
- `m2p.genuinely-absent` — **[GAP]** nothing anywhere mentions this one. (#101)
"""


def _infos(tmp_path, monkeypatch) -> list[str]:
    _fake_issues(monkeypatch, ISSUES_CLEAN)
    _failures, infos, _n, _s = _mod._collect_findings(offline=False, strict=False)
    return infos


def test_rule_i_names_a_gap_the_tests_already_mention(tmp_path, monkeypatch):
    """The stale tag `languages-scripts-signs.md` carried for weeks, made detectable.

    Six behaviours there had been built by slice 9 and pinned end to end, and stayed [GAP]
    because nothing looked in the other direction: rule (d) catches an [OK] with no test, and
    until 2026-09-26 nothing caught a [GAP] with one.
    """
    _seed(tmp_path, RULE_I_SPEC)
    _seed_test_file(
        tmp_path,
        "fichero-server/tests/test_it_is_built.py",
        "def test_it_works():\n    '''Pins `m2p.built-but-tagged-gap`.'''\n",
    )
    lines = [i for i in _infos(tmp_path, monkeypatch) if "rule i" in i]
    assert len(lines) == 1, lines
    assert "m2p.built-but-tagged-gap" in lines[0]
    assert "test_it_is_built.py" in lines[0], "it must say WHERE to look, not only that it should"


def test_rule_i_says_nothing_about_a_gap_nothing_mentions(tmp_path, monkeypatch):
    """The negative case, which is the one that decides whether the rule is usable.

    A rule that fired on every [GAP] would be 300 info lines nobody reads, and `m2p.genuinely-
    absent` in the fixture above is there to prove the rule distinguishes the two. This is the
    same shape as the other lane's implicit-parent fix: the test that matters is the one
    asserting nothing happened.
    """
    _seed(tmp_path, RULE_I_SPEC)
    _seed_test_file(tmp_path, "fichero-server/tests/test_unrelated.py", "def test_other():\n    pass\n")
    lines = [i for i in _infos(tmp_path, monkeypatch) if "rule i" in i]
    assert lines == []


def test_rule_i_is_never_a_failure(tmp_path, monkeypatch):
    """A strict-xfail sensor cites the node id it is WAITING for, so "the tests mention it"
    cannot mean "it is built". If rule (i) failed the check, every such sensor would have to be
    deleted to get the suite green — which would remove the one thing that announces the fix
    when it lands. So the check must still exit 0 with a rule (i) line outstanding."""
    _seed(tmp_path, RULE_I_SPEC)
    _seed_test_file(
        tmp_path,
        "fichero-server/tests/test_sensor.py",
        "import pytest\n\n@pytest.mark.xfail(strict=True, reason='m2p.built-but-tagged-gap is not built')\ndef test_sensor():\n    assert False\n",
    )
    _fake_issues(monkeypatch, ISSUES_CLEAN)
    assert _check() == 0


def test_rule_i_applies_to_every_spec_family_not_only_source(tmp_path, monkeypatch):
    """It is written against the node id's SHAPE, not against a `source.` prefix.

    A rule that read as general and quietly covered one family would skip precisely the specs
    nobody thought to check. The fixture ids here are `m2p.*`, so this test failing means the
    rule narrowed.
    """
    _seed(tmp_path, RULE_I_SPEC)
    _seed_test_file(tmp_path, "fichero-server/tests/test_it_is_built.py", "# m2p.built-but-tagged-gap\n")
    assert any("m2p.built-but-tagged-gap" in i for i in _infos(tmp_path, monkeypatch) if "rule i" in i)


def test_every_package_that_ships_tests_is_a_test_root(tmp_path, monkeypatch):
    """The general form of the two defects below, so the third one fails here first.

    `fichero-cli/tests` was missing until 2026-09-26 and `fichero-mcp/tests` until
    2026-09-27, each found only when a behaviour's ONLY evidence lived in the missing
    root. A per-root test catches the root somebody remembered; this catches the one
    nobody did.
    """
    roots = set(_REAL_TEST_ROOTS)
    shipped = {
        str((d.parent / "tests").relative_to(_REPO_ROOT))
        for d in _REPO_ROOT.glob("fichero-*/src")
        if (d.parent / "tests").is_dir()
    }
    missing = sorted(shipped - roots)
    assert not missing, (
        "these packages ship tests that spec_pipeline cannot see, so a behaviour pinned "
        f"only there cannot be tagged [OK]: {missing}"
    )


def test_rule_i_reads_the_mcp_test_root_too(tmp_path, monkeypatch):
    """The MCP half of the same defect: a behaviour whose only evidence is an MCP test."""
    monkeypatch.setattr(_mod, "TEST_ROOTS", [*_mod.TEST_ROOTS, tmp_path / "fichero-mcp" / "tests"])
    _seed(tmp_path, RULE_I_SPEC)
    _seed_test_file(tmp_path, "fichero-mcp/tests/test_mcp_thing.py", "# pins m2p.built-but-tagged-gap\n")
    assert any("m2p.built-but-tagged-gap" in i for i in _infos(tmp_path, monkeypatch) if "rule i" in i)


def test_rule_i_reads_the_cli_test_root_too(tmp_path, monkeypatch):
    """`fichero-cli/tests` was not in TEST_ROOTS until 2026-09-27, so a spec pinned only by a
    CLI test could not resolve its citation and rule (i) could not see it either. Found because
    `source.format.export-choices` is pinned by a CLI test and by nothing else — the one root
    left out was the one holding the evidence."""
    monkeypatch.setattr(_mod, "TEST_ROOTS", [*_mod.TEST_ROOTS, tmp_path / "fichero-cli" / "tests"])
    _seed(tmp_path, RULE_I_SPEC)
    _seed_test_file(tmp_path, "fichero-cli/tests/test_cli_thing.py", "# pins m2p.built-but-tagged-gap\n")
    assert any("m2p.built-but-tagged-gap" in i for i in _infos(tmp_path, monkeypatch) if "rule i" in i)


class TestOfflineCannotJudgeWhatItDidNotRun:
    """WHY: `check --offline` does not evaluate the rules that need `gh` -- (b), (c), (e), (f),
    (g). Until 2026-09-27 it still compared the whole baseline against its partial findings,
    so every baselined network-rule entry read as "fixed but not removed" and the check
    FAILED, instructing whoever ran it to delete 32 entries of real debt. Online, all 36
    were still present. Absence under a rule that was never run means "not looked at"."""

    def test_offline_never_calls_a_network_rule_entry_stale(self):
        baseline = {("g", "-", "Client - Web"), ("c", "x.md", "a.b:1"), ("h", "y.md", "c.d")}
        assert _mod.stale_baseline_entries(baseline, set(), offline=True) == [("h", "y.md", "c.d")]

    def test_online_still_reports_every_stale_entry(self):
        """The fix must not blunt the shrink-only contract when the rules DID run."""
        baseline = {("g", "-", "Client - Web"), ("h", "y.md", "c.d")}
        assert _mod.stale_baseline_entries(baseline, set(), offline=False) == [
            ("g", "-", "Client - Web"),
            ("h", "y.md", "c.d"),
        ]

    def test_an_offline_rule_that_did_run_still_goes_stale(self):
        """Rule (h) runs offline; a fixed (h) entry must still fail the check."""
        baseline = {("h", "y.md", "c.d")}
        assert _mod.stale_baseline_entries(baseline, set(), offline=True) == [("h", "y.md", "c.d")]

    def test_the_network_rules_match_the_offline_notice(self):
        """Two lists of the same fact drift. The notice names the blind rules; this pins that
        the filter uses the same set."""
        assert _mod.NETWORK_RULES == frozenset({"b", "c", "e", "f", "g"})

    def test_updating_the_baseline_offline_is_refused(self, capsys):
        """Writing the baseline offline would silently drop every network-rule entry --
        the same deletion of real debt, made permanent in one command."""
        assert _mod.cmd_check(offline=True, strict=False, update_baseline=True) == 2
        assert "refused" in capsys.readouterr().out


class TestAsyncTestsResolveByName:
    """WHY: the test index matched `def test_…` but not `async def test_…`, so a spec citing
    an async test by name could not resolve it (rule d) and the maps spec had to cite a whole
    file instead of the tests that pin its behaviours. Only names pytest COLLECTS count: a
    helper or fixture is not a test, and citing one must not read as pinned."""

    BODY = (
        "import pytest\n\n"
        "async def test_top_level_async():\n    pass\n\n"
        "async def _make_doc():\n    pass\n\n"
        "class TestGeoref:\n"
        "    async def test_method_async(self):\n        pass\n\n"
        "    async def helper(self):\n        pass\n"
    )

    def _problem(self, tmp_path, cls, method):
        _seed_test_file(tmp_path, "fichero-server/tests/unit/test_geo.py", self.BODY)
        idx = _mod._build_test_index()
        c = _mod.TestCitation(raw="x", kind="pytest_node", file="tests/unit/test_geo.py",
                              cls=cls, method=method)
        return _mod._resolve_test_citation(c, idx)

    def test_an_async_top_level_test_resolves(self, tmp_path):
        assert self._problem(tmp_path, None, "test_top_level_async") is None

    def test_an_async_test_method_resolves(self, tmp_path):
        assert self._problem(tmp_path, "TestGeoref", "test_method_async") is None

    def test_an_async_helper_is_not_a_test(self, tmp_path):
        assert self._problem(tmp_path, None, "_make_doc") is not None

    def test_an_async_helper_method_is_not_a_test(self, tmp_path):
        assert self._problem(tmp_path, "TestGeoref", "helper") is not None


def test_a_numbered_issue_milestone_is_the_plain_milestone_the_spec_declares():
    """#8649: an issue on `13 source-model` is on the milestone a spec declares as `source-model`."""
    assert _mod._issue_milestone_title({"milestone": {"title": "13 source-model"}}) == "source-model"
    assert _mod._issue_milestone_title({"milestone": {"title": "source-model"}}) == "source-model"
    assert _mod._issue_milestone_title({"milestone": None}) is None
