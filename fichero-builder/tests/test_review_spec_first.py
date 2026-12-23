"""local.review.pre-review-spec-check (#8481): a commit with a `Behaviour: <id>` trailer whose spec bullet the range leaves unchanged is
refused before the paid review; edited, it goes to review; no trailer, nothing to check. project.md never says allowlist growth is fine."""
from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

from fichero_builder import work

SPEC = "docs/contributor_manual/specs/x.md"
BULLET = "- `a.b-c` [GAP] (#1) — does the thing\n"


def _git(r, *a):
    return subprocess.run(["git", "-C", str(r), "-c", "user.email=a@b", "-c", "user.name=n", *a], capture_output=True, text=True, check=True).stdout.strip()


def _repo(tmp_path, monkeypatch, edit_spec: bool | str, trailer: bool, wrapped: bool = False):
    r = tmp_path / "r"
    (r / "docs/contributor_manual/specs").mkdir(parents=True)
    (r / SPEC).write_text(BULLET + ("  continues here\n- `z.other` [GAP] x\n" if wrapped else ""))
    _git(r.parent, "init", "-q", "-b", "integration", str(r))
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "base")
    _git(r, "update-ref", "refs/remotes/origin/integration", "HEAD")
    (r / "code.py").write_text("x = 1\n")
    if edit_spec == "continuation":
        (r / SPEC).write_text(BULLET + "  continues here Built: x\n- `z.other` [GAP] x\n")
    elif edit_spec:
        (r / SPEC).write_text(BULLET.replace("[GAP]", "[OK]") + ("  continues here\n- `z.other` [GAP] x\n" if wrapped else ""))
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "feat: x (#1)" + ("\n\nBehaviour: a.b-c" if trailer else ""))
    monkeypatch.setattr(work.client, "land_branch", lambda *a, **k: "integration")
    ran = []
    real = subprocess.Popen

    def popen(argv, *a, **k):
        if any("harness_review" in str(x) for x in argv):
            ran.append(argv)
            raise RuntimeError("the reviewer was called")
        return real(argv, *a, **k)
    monkeypatch.setattr(work.subprocess, "Popen", popen)
    monkeypatch.setattr(work.journal, "append", lambda *a, **k: None)
    return r, ran


def _review(r):
    return work.do_review(SimpleNamespace(name="l", pinned=str(r)), str(r), _git(r, "rev-parse", "HEAD"), "ladder", "verdicts", "m")


def test_a_behaviour_trailer_with_an_untouched_spec_bullet_is_refused_with_zero_reviewer_calls(tmp_path, monkeypatch):
    r, ran = _repo(tmp_path, monkeypatch, edit_spec=False, trailer=True)
    ok, text = _review(r)
    assert not ok and "a.b-c" in text and "spec" in text.lower() and ran == []


def test_an_edited_bullet_goes_on_to_the_review(tmp_path, monkeypatch):
    r, ran = _repo(tmp_path, monkeypatch, edit_spec=True, trailer=True)
    try:
        _review(r)
    except RuntimeError as e:
        assert "reviewer was called" in str(e)
    assert len(ran) == 1


def test_a_built_note_on_a_continuation_line_counts_as_an_edit(tmp_path, monkeypatch):
    r, ran = _repo(tmp_path, monkeypatch, edit_spec="continuation", trailer=True, wrapped=True)
    try:
        _review(r)
    except RuntimeError:
        pass
    assert len(ran) == 1


def test_an_edit_to_the_next_bullet_does_not_count_for_this_one(tmp_path, monkeypatch):
    r, ran = _repo(tmp_path, monkeypatch, edit_spec=False, trailer=True, wrapped=True)
    (r / SPEC).write_text(BULLET + "  continues here\n- `z.other` [OK] x\n")
    _git(r, "commit", "-qam", "touch z")
    ok, text = _review(r)
    assert not ok and "a.b-c" in text and ran == []


def test_an_edit_to_a_paragraph_after_the_list_does_not_count_for_the_last_bullet(tmp_path, monkeypatch):
    r, ran = _repo(tmp_path, monkeypatch, edit_spec=False, trailer=True)
    (r / SPEC).write_text(BULLET + "\nA paragraph after the list.\n")
    _git(r, "commit", "-qam", "prose")
    ok, text = _review(r)
    assert not ok and "a.b-c" in text and ran == []


def test_deleting_a_line_of_the_bullet_counts_as_an_edit(tmp_path, monkeypatch):
    r, ran = _repo(tmp_path, monkeypatch, edit_spec=False, trailer=True)
    (r / SPEC).write_text(BULLET + "  one\n  two\n")
    _git(r, "commit", "-qam", "more")
    _git(r, "update-ref", "refs/remotes/origin/integration", "HEAD")
    (r / SPEC).write_text(BULLET + "  one\n")
    _git(r, "commit", "-qam", "drop two\n\nBehaviour: a.b-c")
    try:
        _review(r)
    except RuntimeError:
        pass
    assert len(ran) == 1


def test_a_maintenance_change_with_no_behaviour_trailer_goes_on_to_the_review(tmp_path, monkeypatch):
    r, ran = _repo(tmp_path, monkeypatch, edit_spec=False, trailer=False)
    try:
        _review(r)
    except RuntimeError:
        pass
    assert len(ran) == 1


def test_project_md_no_longer_says_allowlist_growth_is_fine_and_names_the_spec_edit():
    t = (Path(__file__).resolve().parents[1] / "agents/projects/fichero/project.md").read_text()
    assert "allowlist or baseline the step needs is fine" not in t
    assert "known-gaps lists never grow" in t
    assert "edit the spec bullet in the step" in t
    assert "search for an existing implementation before writing one" in t
