"""local.release.close-after-owner-test: a release labels and lists the issues it carries; the owner's OK closes them (unless the spec
line is still [BROKEN] or [GAP]); a not-OK queues a fix step on the lane that landed it."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import journal, queue, release_issues, review_page

SPEC = "docs/contributor_manual/specs/harness/x.md"


def _git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / "r"
    (r / "docs/contributor_manual/specs/harness").mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(r))
    (r / SPEC).write_text("- `a.one` [OK] (#7)\n- `a.two` [GAP] (#9)\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "base")
    _git(r, "tag", "v1")
    for n, subject in ((7, "fix(a): one"), (8, "fix(a): two")):
        (r / f"f{n}").write_text("x")
        _git(r, "add", "-A")
        _git(r, "commit", "-qm", f"{subject} (#{n})\n\nFixes #{n}\n")
    return r


class GH:
    def __init__(self):
        self.calls = []

    def __call__(self, *a):
        self.calls.append(a)
        return 0, ""


def test_a_release_labels_comments_and_lists_each_issue_it_carries(repo):
    gh = GH()
    out = release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=gh)
    assert len(out) == 2
    assert gh.calls[0] == ("label", "create", "in-release-2026.12.10", "--force"), "the label exists before any issue edit adds it (#7410)"
    assert sum(c[:2] == ("label", "create") for c in gh.calls) == 1
    assert ("issue", "edit", "7", "--add-label", "in-release-2026.12.10") in gh.calls
    assert any(c[:3] == ("issue", "comment", "8") and "In dev release 2026.12.10: " in c[4] and "fix(a): two" in c[4] for c in gh.calls)
    items = {i["id"]: i for i in review_page.load()["items"]}
    assert set(items) == {"rel-2026.12.10-7", "rel-2026.12.10-8"}
    assert items["rel-2026.12.10-7"]["area"] == "x" and items["rel-2026.12.10-7"]["release"] == "2026.12.10" and items["rel-2026.12.10-7"]["how"]
    n = len(gh.calls)
    again = release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=gh)
    assert all("already listed" in x for x in again) and len(gh.calls) == n


def test_a_release_with_no_earlier_tag_is_refused(repo):
    _git(repo, "tag", "-d", "v1")
    with pytest.raises(ValueError, match="no previous release tag"):
        release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=GH())


def _listed(n, release="2026.12.10"):
    review_page.add(f"rel-{release}-{n}", title="t", issue=f"https://github.com/o/r/issues/{n}", release=release)


def test_ok_closes_the_issue_with_a_comment_naming_the_release(repo, monkeypatch):
    gh = GH()
    monkeypatch.setattr(review_page, "_gh", gh)
    monkeypatch.setattr(release_issues, "ROOT", repo)
    _listed(7)
    review_page.set_item("rel-2026.12.10-7", status="works")
    close = next(c for c in gh.calls if c[:2] == ("issue", "close"))
    assert close[2] == "7" and "2026.12.10" in close[4] and "works" in close[4]


def test_ok_on_an_issue_whose_spec_line_is_still_gap_comments_what_is_left_and_stays_open(repo, monkeypatch):
    gh = GH()
    monkeypatch.setattr(review_page, "_gh", gh)
    monkeypatch.setattr(release_issues, "ROOT", repo)
    _listed(9)
    review_page.set_item("rel-2026.12.10-9", status="works")
    assert not any(c[:2] == ("issue", "close") for c in gh.calls)
    assert any(c[:3] == ("issue", "comment", "9") and "a.two [GAP]" in c[4] for c in gh.calls)


def test_not_ok_with_a_note_queues_a_fix_step_on_the_lane_that_landed_the_issue(repo, monkeypatch, tmp_path):
    gh = GH()
    monkeypatch.setattr(review_page, "_gh", gh)
    queue.add("ln", str(tmp_path / "wt"), "1.1", str(tmp_path / "b"), [7])
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][0]["state"] = "landed"
        queue.save(lanes)
    _listed(7)
    review_page.set_item("rel-2026.12.10-7", status="bug", note="the button does nothing")
    steps = {s["step"]: s for s in queue.load()[0]["steps"]}
    assert "fix-7-1" in steps and steps["fix-7-1"]["issues"] == [7]
    from pathlib import Path
    assert "the button does nothing" in Path(steps["fix-7-1"]["brief"]).read_text()


def test_a_failing_gh_on_a_verdict_is_a_journal_row_and_the_verdict_stays_saved(repo, monkeypatch):
    def down(*a):
        return 1, "boom"
    monkeypatch.setattr(release_issues, "ROOT", repo)
    monkeypatch.setattr(review_page, "_gh", down)
    _listed(7)
    assert review_page.set_item("rel-2026.12.10-7", status="works")["status"] == "works"
    assert review_page.load()["items"][0]["status"] == "works"
    assert any("failed:" in r.get("detail", "") for r in journal.read() if r["event"] == "review-verdict")


def test_a_gh_timeout_on_a_verdict_is_a_journal_row_too(repo, monkeypatch):
    def slow(*a):
        raise subprocess.TimeoutExpired("gh", 120)
    monkeypatch.setattr(release_issues, "ROOT", repo)
    monkeypatch.setattr(review_page, "_gh", slow)
    _listed(7)
    review_page.set_item("rel-2026.12.10-7", status="works")
    assert any("failed:" in r.get("detail", "") for r in journal.read() if r["event"] == "review-verdict")


def test_a_second_works_on_the_same_item_makes_no_gh_call(repo, monkeypatch):
    gh = GH()
    monkeypatch.setattr(review_page, "_gh", gh)
    monkeypatch.setattr(release_issues, "ROOT", repo)
    _listed(9)
    review_page.set_item("rel-2026.12.10-9", status="works")
    n = len(gh.calls)
    review_page.set_item("rel-2026.12.10-9", status="works")
    assert len(gh.calls) == n


def test_review_pages_gh_turns_a_timeout_into_a_failure_result_so_act_never_raises(monkeypatch):
    def slow(*a, **k):
        raise subprocess.TimeoutExpired("gh", 120)
    monkeypatch.setattr(subprocess, "run", slow)
    rc, text = review_page._gh("issue", "comment")
    assert rc != 0 and "timed out" in text


def test_a_release_closes_the_issue_the_person_sees_and_lists_it_in_the_notes_as_please_check(repo):
    """#8090 (owner ruling 2026-12-17): an issue labelled `landed` closes with the release that carries it; the release notes list it."""
    class Seen(GH):
        def __call__(self, *a):
            super().__call__(*a)
            if a[:2] == ("issue", "view"):
                return 0, "landed\n" if a[2] == "7" else ""
            return (0, "Old notes\n") if a[:2] == ("release", "view") else (0, "")
    gh = Seen()
    out = release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=gh)
    close = next(c for c in gh.calls if c[:3] == ("issue", "close", "7"))
    assert "2026.12.10" in close[4] and "reopen" in close[4]
    assert not [c for c in gh.calls if c[:3] == ("issue", "close", "8")]
    assert {i["id"] for i in review_page.load()["items"] if i["status"] == "to-test"} == {"rel-2026.12.10-8"}, "the closed one is not queued for a verdict"
    edit = next(c for c in gh.calls if c[:2] == ("release", "edit"))
    assert edit[2] == "v2026.12.10" and edit[4].startswith("Old notes") and "## Please check" in edit[4] and "- #7 fix(a): one" in edit[4]
    assert any("closed (please check)" in x for x in out)
    n = len(gh.calls)
    again = release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=gh)
    assert all("already listed" in x for x in again) and len(gh.calls) == n, "a second pass closes, labels, comments and edits the notes of nothing"


def test_visible_numbers_need_the_heading_and_an_owning_behaviour_not_the_phrase_in_text(tmp_path):
    """#8090: the phrase in ordinary text, or a bare citation, does not make an issue visible; a heading plus an owning behaviour does."""
    d = tmp_path / release_issues.SPECS
    d.mkdir(parents=True)
    (d / "harness.md").write_text("# H\n\nThe rule is about What the person sees in a window.\n\n- `h.a` [OK] (#11) a behaviour.\n")
    (d / "ui.md").write_text("# U\n\n## What the person sees\n\n- `u.a` [OK] (#12) a behaviour.\n\nSee also #13 in text.\n")
    assert 11 not in release_issues.visible_numbers(tmp_path)
    assert 12 in release_issues.visible_numbers(tmp_path)
    assert 13 not in release_issues.visible_numbers(tmp_path)


def test_a_release_neither_labels_nor_comments_a_needs_your_test_issue(repo):
    """#8414 review: only the owner's tick closes or comments a needs-your-test issue; the release leaves it alone."""
    class Held(GH):
        def __call__(self, *a):
            super().__call__(*a)
            return (0, "needs-your-test\n" if a[2] == "7" else "") if a[:2] == ("issue", "view") else (0, "")
    gh = Held()
    out = release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=gh)
    assert not [c for c in gh.calls if c[:3] in (("issue", "edit", "7"), ("issue", "comment", "7"), ("issue", "close", "7"))], gh.calls
    assert any(c[:3] == ("issue", "comment", "8") for c in gh.calls)
    assert any(x.startswith("#7 held") for x in out)


def test_a_release_whose_label_read_fails_stops_and_touches_nothing(repo):
    """#8414: an unread label list is never read as no labels: the pass stops before any edit, comment or close."""
    class Failing(GH):
        def __call__(self, *a):
            self.calls.append(a)
            return (1, "HTTP 502") if a[:2] == ("issue", "view") else (0, "")
    gh = Failing()
    with pytest.raises(RuntimeError, match="labels"):
        release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=gh)
    assert not [c for c in gh.calls if c[:2] in (("issue", "edit"), ("issue", "comment"), ("issue", "close"))]


def test_the_owners_works_tick_reads_the_labels_and_a_residue_keeps_the_issue_open(repo, monkeypatch):
    class Residue(GH):
        def __call__(self, *a):
            self.calls.append(a)
            return (0, "residue") if a[:2] == ("issue", "view") else (0, "")
    gh = Residue()
    monkeypatch.setattr(review_page, "_gh", gh)
    monkeypatch.setattr(release_issues, "ROOT", repo)
    _listed(7)
    review_page.set_item("rel-2026.12.10-7", status="works")
    assert not any(c[:2] == ("issue", "close") for c in gh.calls)
    assert any(c[:3] == ("issue", "comment", "7") and "residue" in c[4] for c in gh.calls)


def test_a_release_lists_a_needs_your_test_issue_for_the_owners_tick_which_then_closes_it(repo, monkeypatch):
    """#8414 review: the owner's `works` tick is the only close of a needs-your-test issue, so the release gives it the review row that
    tick acts on and a line under "Please check" (still no label, no comment, no close); a second pass leaves it alone."""
    class Held(GH):
        def __call__(self, *a):
            super().__call__(*a)
            if a[:2] == ("issue", "view"):
                return 0, "needs-your-test\n" if a[2] == "7" else ""
            return (0, "Old notes\n") if a[:2] == ("release", "view") else (0, "")
    gh = Held()
    release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=gh)
    assert not [c for c in gh.calls if c[:3] in (("issue", "edit", "7"), ("issue", "comment", "7"), ("issue", "close", "7"))], gh.calls
    assert "rel-2026.12.10-7" in {i["id"] for i in review_page.load()["items"] if i["status"] == "to-test"}, "the owner's tick has its row"
    edit = next(c for c in gh.calls if c[:2] == ("release", "edit"))
    assert "## Please check" in edit[4] and "- #7 fix(a): one" in edit[4]
    n = len(gh.calls)
    assert all("already listed" in x for x in release_issues.tag_release(repo, "HEAD", "2026.12.10", gh=gh)) and len(gh.calls) == n
    monkeypatch.setattr(review_page, "_gh", gh)
    monkeypatch.setattr(release_issues, "ROOT", repo)
    review_page.set_item("rel-2026.12.10-7", status="works")
    assert any(c[:3] == ("issue", "close", "7") for c in gh.calls), "the owner's tick closes it"
