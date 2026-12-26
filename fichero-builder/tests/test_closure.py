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


def test_a_duplicate_close_holds_while_an_open_bullet_owns_the_issue(monkeypatch):
    """plan.close.not-done-needs-no-open-bullet (#8622): a duplicate or not-planned close of an issue an open bullet owns would
    leave the bullet with no open owned issue; it holds until the bullet's `(#N)` is re-pointed (then no bullet owns it)."""
    for why in ("duplicate", "not planned", "measured", "release", "work store"):
        assert closure.decide(labels=[], why=why, behaviours=[("plan.x", "[GAP]")]).action == "hold", why
        assert closure.decide(labels=[], why=why, behaviours=[("plan.x", "[OK]")]).action == "close", why
        assert closure.decide(labels=[], why=why).action == "close", f"{why}: re-pointed, no bullet owns it"
    from fichero_builder import bulk_triage
    monkeypatch.setattr(bulk_triage, "_gh", lambda gh, root, *a: "")
    d = bulk_triage.decision("gh", ".", {"issue": 7}, "duplicate", {7: [("plan.x", "[PARTIAL]")]})
    assert d.action == "hold", "the bulk triage's duplicate close goes through the same rule"


def test_every_hold_says_why_and_an_open_bullet_hold_names_the_bullet_not_the_label(monkeypatch):
    """Review of the #8622 stack: an open-bullet hold came back with no reason, and burn, bulk triage and apply_triage logged it as
    "labelled needs-your-test". Every hold carries its `reason`; the callers say that reason."""
    d = closure.decide(labels=[], why="not planned", behaviours=[("plan.x", "[GAP]")])
    assert d.action == "hold" and "plan.x" in d.reason and "needs-your-test" not in d.reason and d.comment == ""
    assert "needs-your-test" in closure.decide(labels=["needs-your-test"], why="duplicate").reason
    assert closure.decide(labels=[], behaviours=[("plan.x", "[GAP]")], visible=True).reason, "a visible partial hold says what remains"
    from fichero_builder import burn
    monkeypatch.setattr(burn, "_state", lambda gh, cwd, n: {"state": "OPEN", "labels": []})
    ok, why = burn.apply_one({"issue": 7, "verdict": "duplicate", "of": 8, "evidence": "same"}, gh="gh", cwd=".", own={7: [("plan.x", "[PARTIAL]")]})
    assert not ok and "plan.x" in why and "needs-your-test" not in why
