"""Unit tests for scripts/check_spec_milestones.py.

Proves the spec<->milestone rule: every spec declares `Milestone: <name>` from the target list (#8513, owner 2026-12-23:
DRAFT specs too); grandfathered specs are exempt. Runs OFFLINE (the live GitHub check is stubbed out).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_spec_milestones.py"
_SPEC = importlib.util.spec_from_file_location("check_spec_milestones", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)  # type: ignore[attr-defined]

APPROVED_WITH = """# X — Design Spec

> Milestone: my-surface

> Design-led. **Status: APPROVED — 2026-09-09.**
"""
APPROVED_WITHOUT = """# Y — Design Spec

> Design-led. **Status: APPROVED — 2026-09-09.**
"""
DRAFT_WITHOUT = """# Z — Design Spec

> Design-led. **Status: DRAFT — awaiting approval.**
"""


def _seed(tmp_path: Path, name: str, body: str) -> None:
    (tmp_path / name).write_text(body, encoding="utf-8")


def _run(tmp_path: Path, monkeypatch) -> int:
    """#8513: the fixture repo carries its target list (naming `my-surface`) and no known lists."""
    (tmp_path / "docs" / "contributor_manual" / "specs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs" / "contributor_manual" / "specs" / "milestones.txt").write_text("my-surface\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_mod, "ROOT", Path("."))
    monkeypatch.setattr(_mod, "SPECS_DIR", tmp_path)
    monkeypatch.setattr(_mod, "_known", lambda: {"plans": [], "no_milestone": [], "off_list": {}, "build_orders": {}})
    monkeypatch.setattr(_mod, "_live_milestones", lambda: None)  # offline
    return _mod.main()


def test_approved_with_milestone_passes(tmp_path, monkeypatch):
    _seed(tmp_path, "a.md", APPROVED_WITH)
    assert _run(tmp_path, monkeypatch) == 0


def test_approved_without_milestone_fails(tmp_path, monkeypatch):
    _seed(tmp_path, "b.md", APPROVED_WITHOUT)
    assert _run(tmp_path, monkeypatch) == 1


def test_a_draft_without_milestone_fails_too(tmp_path, monkeypatch):
    """#8513 (owner 2026-12-23: every spec tied to a listed milestone): a DRAFT is no longer exempt."""
    _seed(tmp_path, "c.md", DRAFT_WITHOUT)
    assert _run(tmp_path, monkeypatch) == 1


def test_grandfathered_without_milestone_passes(tmp_path, monkeypatch):
    # A grandfathered stem is exempt even though APPROVED + no milestone.
    stem = next(iter(_mod.MILESTONE_GRANDFATHERED))
    _seed(tmp_path, f"{stem}.md", APPROVED_WITHOUT)
    assert _run(tmp_path, monkeypatch) == 0


def test_scaffold_is_ignored(tmp_path, monkeypatch):
    _seed(tmp_path, "_TEMPLATE.md", APPROVED_WITHOUT)  # underscore = scaffold
    assert _run(tmp_path, monkeypatch) == 0


def test_real_specs_pass_offline(monkeypatch):
    # The real specs dir, offline, must be green (grandfathered + declared).
    monkeypatch.setattr(_mod, "_live_milestones", lambda: None)
    monkeypatch.chdir(Path(__file__).resolve().parents[4])  # the guard reads specs from the repo root; pytest may run from fichero-server/
    assert _mod.main() == 0


# --- #8513: one plan. A fixture repo per rule, red and green. ---

_SPECS = Path("docs/contributor_manual/specs")
_REPO = Path(__file__).resolve().parents[4]


def _tree(tmp_path, monkeypatch, known=None, targets="area-one\n"):
    """A scratch repo root: the guard reads `docs/` and `agents/` from the working directory."""
    (tmp_path / _SPECS).mkdir(parents=True)
    (tmp_path / _SPECS / "milestones.txt").write_text("# the target list\n" + targets, encoding="utf-8")
    (tmp_path / _SPECS / "area.md").write_text("# Area\n\n> Milestone: area-one\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_mod, "SPECS_DIR", _SPECS)
    monkeypatch.setattr(_mod, "ROOT", Path("."))
    monkeypatch.setattr(_mod, "_live_milestones", lambda: None)
    monkeypatch.setattr(_mod, "_known", lambda: {"plans": [], "no_milestone": [], "off_list": {}, "build_orders": {}, **(known or {})})
    return tmp_path


def _out(capsys) -> str:
    return capsys.readouterr().out


def test_a_new_plan_document_fails_naming_the_file_and_a_known_one_passes(tmp_path, monkeypatch, capsys):
    t = _tree(tmp_path, monkeypatch)
    assert _mod.main() == 0
    (t / "docs" / "notes").mkdir()
    (t / "docs" / "notes" / "q1-roadmap.md").write_text("# Notes\n", encoding="utf-8")
    (t / "docs" / "notes" / "ideas.md").write_text("# The master plan for the new year\n", encoding="utf-8")
    assert _mod.main() == 1
    out = _out(capsys)
    assert "docs/notes/q1-roadmap.md: a new plan document" in out and "docs/notes/ideas.md: a new plan document" in out
    monkeypatch.setattr(_mod, "_known", lambda: {"plans": ["docs/notes/ideas.md", "docs/notes/q1-roadmap.md"], "no_milestone": [], "off_list": {}, "build_orders": {}})
    assert _mod.main() == 0, "the existing plan files, by path, are allowed"


def test_a_known_plan_file_that_is_gone_must_leave_the_list(tmp_path, monkeypatch, capsys):
    _tree(tmp_path, monkeypatch, {"plans": ["docs/old-plan.md"]})
    assert _mod.main() == 1 and "docs/old-plan.md: listed as a known plan file but no longer one" in _out(capsys)


def test_a_spec_with_no_milestone_or_an_unknown_one_fails_and_a_listed_one_passes(tmp_path, monkeypatch, capsys):
    t = _tree(tmp_path, monkeypatch)
    (t / _SPECS / "new.md").write_text("# New\n\n> Status: DRAFT\n", encoding="utf-8")
    assert _mod.main() == 1 and "new.md: a spec must declare `Milestone: <name>`" in _out(capsys)
    (t / _SPECS / "new.md").write_text("# New\n\n> Milestone: made-up\n", encoding="utf-8")
    assert _mod.main() == 1 and "new.md: `Milestone: made-up` is not on the target list" in _out(capsys)
    (t / _SPECS / "new.md").write_text("# New\n\n> Milestone: area-one\n", encoding="utf-8")
    assert _mod.main() == 0


def test_a_multi_word_milestone_is_read_whole_and_a_trailing_note_is_cut(tmp_path, monkeypatch, capsys):
    """#8514 review: the title runs to the end of the line, so `Security and dependencies` is not read as `Security`."""
    t = _tree(tmp_path, monkeypatch, targets="area-one\nSecurity and dependencies\n")
    (t / _SPECS / "sec.md").write_text("# Sec\n\n> Milestone: Security and dependencies\n", encoding="utf-8")
    assert _mod.main() == 0, _out(capsys)
    assert _mod._declared_milestone(t / _SPECS / "sec.md") == "Security and dependencies"
    for line, want in (("> Milestone: area-one (GitHub #316; the notes)", "area-one"), ("> Milestone: area-one. Companion to `x.md`", "area-one"),
                       ("> **Milestone:** `Security and dependencies`", "Security and dependencies")):
        (t / _SPECS / "sec.md").write_text(f"# Sec\n\n{line}\n", encoding="utf-8")
        assert _mod._declared_milestone(t / _SPECS / "sec.md") == want, line
    assert _mod.main() == 0, _out(capsys)
    (t / _SPECS / "sec.md").write_text("# Sec\n\n> Milestone: Security\n", encoding="utf-8")
    assert _mod.main() == 1 and "`Milestone: Security` is not on the target list" in _out(capsys)


def test_a_known_spec_without_a_milestone_passes_until_it_declares_one(tmp_path, monkeypatch, capsys):
    t = _tree(tmp_path, monkeypatch, {"no_milestone": ["old.md"]})
    (t / _SPECS / "old.md").write_text("# Old\n", encoding="utf-8")
    assert _mod.main() == 0
    (t / _SPECS / "old.md").write_text("# Old\n\n> Milestone: area-one\n", encoding="utf-8")
    assert _mod.main() == 1 and "old.md: declares a milestone now: remove it from no_milestone" in _out(capsys)


def test_a_new_build_order_section_in_a_spec_fails_and_the_known_ones_shrink_only(tmp_path, monkeypatch, capsys):
    t = _tree(tmp_path, monkeypatch, {"build_orders": {"area.md": 1}})
    (t / _SPECS / "area.md").write_text("# Area\n\n> Milestone: area-one\n\n## Build order\n", encoding="utf-8")
    assert _mod.main() == 0
    (t / _SPECS / "area.md").write_text("# Area\n\n> Milestone: area-one\n\n## Build order\n\n## Order of work\n", encoding="utf-8")
    assert _mod.main() == 1 and "area.md: a new build-order or step-order section (2, known 1)" in _out(capsys)
    (t / _SPECS / "area.md").write_text("# Area\n\n> Milestone: area-one\n", encoding="utf-8")
    assert _mod.main() == 1 and "area.md: 1 known build-order section(s) gone" in _out(capsys)


def test_file_issue_refuses_a_milestone_not_on_the_target_list(tmp_path):
    """#8513: no ad-hoc milestone: the filing script refuses before it asks GitHub anything."""
    import subprocess
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\necho open\n")
    gh.chmod(0o755)
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin"}
    run = lambda m: subprocess.run(["bash", str(_REPO / "scripts" / "file_issue.sh"), "--title", "t", "--type", "task", "--lane", "docs",  # noqa: E731
                                    "--milestone", m, "--dry-run"], capture_output=True, text=True, env=env)
    bad = run("made-up-milestone")
    assert bad.returncode == 3 and "not on the target list" in bad.stderr
    good = run("Builder")
    assert good.returncode == 0 and "DRY-RUN: gh issue create" in good.stdout, good.stderr


def test_a_known_spec_off_the_target_list_passes_until_it_is_retagged(tmp_path, monkeypatch, capsys):
    t = _tree(tmp_path, monkeypatch, {"off_list": {"old.md": "Library"}})
    (t / _SPECS / "old.md").write_text("# Old\n\n> Milestone: Library\n", encoding="utf-8")
    assert _mod.main() == 0
    (t / _SPECS / "old.md").write_text("# Old\n\n> Milestone: area-one\n", encoding="utf-8")
    assert _mod.main() == 1 and "old.md: now declares `area-one`: remove it from off_list" in _out(capsys)


def test_a_spec_built_from_the_one_template_passes_and_one_with_a_build_order_or_no_milestone_fails(tmp_path, monkeypatch, capsys):
    """#8514: the one template has Milestone, Phase, Manual and Status lines and no Build order; a spec made from it passes."""
    template = (_REPO / _SPECS / "_TEMPLATE.md").read_text(encoding="utf-8")
    assert not (_REPO / _SPECS / "_MILESTONE_TEMPLATE.md").exists(), "one template"
    for line in ("> Milestone: <surface>", "> Phase: <1-7>", "> Manual: ", "**Status: DRAFT", "## Decisions", "## Behaviours"):
        assert line in template, line
    t = _tree(tmp_path, monkeypatch)
    (t / _SPECS / "made.md").write_text(template.replace("<surface>", "area-one"), encoding="utf-8")
    assert _mod.main() == 0, _out(capsys)
    (t / _SPECS / "made.md").write_text(template.replace("<surface>", "area-one") + "\n## Build order\n", encoding="utf-8")
    assert _mod.main() == 1 and "made.md: a new build-order or step-order section" in _out(capsys)
    (t / _SPECS / "made.md").write_text(template.replace("> Milestone: <surface>\n", ""), encoding="utf-8")
    assert _mod.main() == 1 and "made.md: a spec must declare `Milestone: <name>`" in _out(capsys)


# #8514: the plan moved to the GitHub Project (owner 2026-12-23); the old plan files are gone and nothing points at them.
_REPO = Path(__file__).resolve().parents[4]
# Joined from parts: a literal path to a spec file here would read as a spec citation to check_specs_have_tests.
_SPECS_DIR, _ROADMAP_DIR = "docs/contributor_manual/" + "specs", "docs/contributor_manual/" + "roadmap"
_DELETED = (f"{_ROADMAP_DIR}/master-plan-2026-11-28.md", f"{_SPECS_DIR}/build-order.md", f"{_SPECS_DIR}/roadmap.yaml",
            f"{_ROADMAP_DIR}/questions.yaml", "agents/ROADMAP.md", f"{_SPECS_DIR}/kg/entities-things-and-places-4-build-order.md")
# Records of what happened are left as they were: release notes, changelogs and recorded journals/verdict logs.
_HISTORY = ("CHANGELOG.md", "RELEASE_NOTES.md", "docs/_releases.md")


def test_the_old_plan_files_are_gone_and_no_file_names_them():
    import subprocess

    for rel in _DELETED:
        assert not (_REPO / rel).exists(), rel
    assert [p.name for p in (_REPO / "docs/contributor_manual/roadmap").iterdir()] == ["README.md"]
    names = sorted({Path(rel).name for rel in _DELETED})
    me = Path(__file__).resolve().relative_to(_REPO).as_posix()
    found = subprocess.run(["git", "-C", str(_REPO), "grep", "-l", "-I", "-F", *sum((["-e", n] for n in names), []), "--", ".",
                            *(f":!{p}" for p in (*_HISTORY, me, "*.jsonl"))], capture_output=True, text=True)
    assert found.returncode in (0, 1), found.stderr  # 1: no file names one
    hits = found.stdout.split()
    assert hits == [], hits


def test_a_numbered_target_list_line_matches_the_plain_declared_name(tmp_path, monkeypatch):
    """#8649: milestones.txt may say `13 my-surface` while the spec declares `my-surface`, and the other way round."""
    _seed(tmp_path, "a.md", APPROVED_WITH)
    monkeypatch.setattr(_mod.target_milestones, "names", lambda root=None: ["13 my-surface"])
    assert _mod._targets() == {"my-surface"}
    _seed(tmp_path, "a.md", APPROVED_WITH.replace("my-surface", "02 my-surface"))
    assert _run(tmp_path, monkeypatch) == 0
