import re
from pathlib import Path

import pytest

from fichero_builder import closure


def test_needs_your_test_holds_even_when_everything_is_done():
    assert closure.decide(labels=["needs-your-test"], sha="abc").action == "hold"
    assert closure.decide(labels=["needs-your-test"], visible=True, behaviours=[("a.b", "[OK]")]).action == "hold"


def test_what_remains_is_one_comment_not_repeated():
    d = closure.decide(labels=["residue"], behaviours=[("a.b", "[GAP]")])
    assert d.action == "comment" and "residue" in d.comment and "a.b is [GAP]" in d.comment
    assert closure.decide(labels=["residue"], behaviours=[("a.b", "[GAP]")], said=d.comment).action == "hold"
    for gone in ("on_integration", "checks_green", "remaining"):  # #8414 review: never passed by a closer; the landing gate holds them
        with pytest.raises(TypeError):
            closure.decide(labels=[], **{gone: False})


def test_internal_closes_with_evidence_and_complete_visible_work_only_gets_the_needs_your_test_label():
    kw = dict(labels=[], sha="0123456789abc", behaviours=[("x.y", "[OK]")], test="t.py::t", train="tr1")
    d = closure.decide(**kw)
    assert d.action == "close" and all(w in d.comment for w in ("012345678", "x.y", "t.py::t", "tr1"))
    assert closure.decide(**kw, visible=True) == closure.Decision("label-test"), "visible work: the label, no comment, never closed"
    assert closure.decide(**{**kw, "behaviours": [("x.y", "[GAP]")]}, visible=True).action == "hold", "unfinished visible work is not commented"
    assert closure.decide(labels=[], closing=False, visible=True).action == "hold"


def test_when_a_bullet_owns_the_issue_its_tags_decide():
    """#8414 (manager ruling 2026-12-23): an explicit Fixes line closes an issue no bullet owns; an owning bullet's tags decide
    otherwise: every one [OK]/[BUILT] closes, anything else stays open."""
    assert closure.decide(labels=[], sha="abc").action == "close"
    assert closure.decide(labels=[], behaviours=[("a.b", "[OK]"), ("a.c", "[PARTIAL]")]).action == "comment"
    assert closure.decide(labels=[], behaviours=[("a.b", "[OK]"), ("a.c", "[BUILT]")]).action == "close"
    assert closure.decide(labels=[], why="not planned").action == "close", "a not-planned close is not a claim the work is done"
    assert closure.decide(labels=["needs-your-test"], why="not planned").action == "hold"
    assert closure.decide(labels=["needs-your-test"], why="owner").action == "close", "only the owner's tick closes it"


def test_a_non_done_close_holds_while_an_owning_bullet_is_open():
    """plan.close.not-done-needs-no-open-bullet (#8622, finding 5): a duplicate or not-planned close of an issue an open bullet
    owns would break the spec's rule that an open bullet keeps an open issue, so it holds; with every owning bullet done, or none, it closes."""
    assert closure.decide(labels=[], why="duplicate", behaviours=[("a.b", "[GAP]")]).action == "hold"
    assert closure.decide(labels=[], why="not planned", behaviours=[("a.b", "[OK]"), ("a.c", "[PARTIAL]")]).action == "hold"
    assert closure.decide(labels=[], why="not planned", behaviours=[("a.b", "[OK]")]).action == "close"
    assert closure.decide(labels=[], why="duplicate").action == "close", "no owning bullet: the caller's reason stands"


def test_owning_reads_the_primary_bullets_and_a_trailer_flip_reads_ok(tmp_path):
    d = tmp_path / "docs" / "contributor_manual" / "specs" / "h"
    d.mkdir(parents=True)
    (d / "x.md").write_text("# X\n- `x.one` **[GAP]** (#7) — a\n- `x.two` [OK] (#7, #8) — b\n- `x.three` [OK] (#9) — cites #8 in passing\n")
    own = closure.owning(tmp_path)
    assert own[7] == [("x.one", "[GAP]"), ("x.two", "[OK]")] and own[8] == [("x.two", "[OK]")]
    assert closure.owning(tmp_path, flipped={"x.one"})[7][0] == ("x.one", "[OK]")


def test_close_argv_takes_only_a_close_decision():
    with pytest.raises(ValueError):
        closure.close_argv(7, closure.Decision("hold"))
    assert closure.close_argv(7, closure.Decision("close", "Closed: e."), comment="c", reason="completed", extra=("-R", "o/r")) == \
        ["issue", "close", "7", "-R", "o/r", "--reason", "completed", "--comment", "c | Closed: e."]


# Shrink-only: a close outside the builder that cannot import it yet; an entry goes when its site is routed, never added.
KNOWN_CLOSE_SITES = {
    "pipeline/core.py": "the engine's closer cannot import fichero_builder; it already applies close_fixed_issues.py's rules",
    ".github/workflows/swift-packages-behind.yml": "a shell step on GitHub's runner closing its own tracking issue when every pin is current",
}


def test_there_is_one_gh_issue_close_call_site():
    """#8414: every closer builds its command with `closure.close_argv`; a second literal `"issue", "close"` (or `gh issue close`
    in a workflow) fails here, and a known site that no longer closes must leave the list."""
    root = Path(__file__).resolve().parents[2]
    files = sorted((root / "fichero-builder" / "fichero_builder").glob("*.py")) + sorted((root / "scripts").glob("*.py")) + \
        sorted((root / "pipeline").glob("*.py")) + sorted((root / ".github" / "workflows").glob("*.yml"))
    lit = re.compile(r"""["']issue["']\s*,\s*["']close["']|gh issue close\s+["$]""")
    found = {str(p.relative_to(root)) for p in files if p.name != "closure.py" and lit.search(p.read_text())}
    assert found - set(KNOWN_CLOSE_SITES) == set(), "close through closure.close_argv"
    assert set(KNOWN_CLOSE_SITES) - found == set(), "a known site that no longer closes leaves the list"


def test_a_manager_check_issue_is_held_and_needs_your_test_is_retired():
    """#8649: manager-check and owner-test hold exactly as needs-your-test did; only the owner's tick closes; writers add manager-check."""
    assert closure.HOLD_LABEL == "manager-check" and closure.HOLD_LABEL != closure.OLD_LABEL, "the writers' label is manager-check"
    assert set(closure.HOLD_LABELS) == {"manager-check", "owner-test", "needs-your-test"}, "readers still hold on the old label"
    for lab in closure.HOLD_LABELS:
        assert closure.decide(labels=[lab], sha="abc").action == "hold"
        assert closure.decide(labels=[lab], visible=True, behaviours=[("a.b", "[OK]")]).action == "hold"
        assert closure.decide(labels=[lab], why="not planned").action == "hold"
        assert closure.decide(labels=[lab], why="owner").action == "close"


def test_a_builder_only_issue_closes_with_its_shas_and_one_with_an_unchecked_box_gets_a_whats_left_comment():
    """#9180: builder-only diffs are not visible work; an unchecked body item is one comment, not a close."""
    assert closure.builder_only(["fichero-builder/x.py", "scripts/a.py", "harness.toml", "docs/contributor_manual/specs/harness/s.md"]) and not closure.builder_only(["fichero-builder/x.py", "docs/contributor_manual/specs/app/s.md"])
    assert not closure.builder_only(["fichero-builder/x.py", "fichero/App.swift"]) and not closure.builder_only([])
    kw = dict(labels=[], sha="0123456789abc", visible=True)
    assert closure.decide(**kw, builder=True).action == "close" and "012345678" in closure.decide(**kw, builder=True).comment
    assert closure.decide(**kw).action == "label-test", "an app change keeps the manager-check path"
    d = closure.decide(**kw, builder=True, unchecked=closure.unchecked_items("- [x] a\n- [ ] b\n  - [ ] c"))
    assert d.action == "comment" and "2 item(s)" in d.comment


def test_a_direct_landing_of_a_bug_with_no_test_stays_open_with_one_comment():
    """#8750: reconcile never closes a type:bug without a test; the landing closer holds the same line."""
    kw = dict(labels=["type:bug"], sha="0123456789abc", bug=True)
    d = closure.decide(**kw)
    assert d.action == "comment" and "test" in d.comment
    assert closure.decide(**kw, said=d.comment).action == "hold", "said once, not repeated"
    assert closure.decide(**kw, test="t.py::t").action == "close"
    assert closure.decide(labels=[], sha="0123456789abc").action == "close", "not a bug: unchanged"
