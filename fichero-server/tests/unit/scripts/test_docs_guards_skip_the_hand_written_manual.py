"""`docs/user_manual/` is written by hand and is not guarded (ruled 2026-09-27).

The distinction is who writes it, and it is the right distinction. `reference_manual` and
`contributor_manual` are AI-written about code the writer can read, and holding those to
what the code does is exactly what the docs guards are for. A user manual is a person
describing what the software is FOR, at their own pace and in their own order — and a
guard that fails on a half-written chapter is telling the author to stop writing.

It was also, by then, the ONLY remaining reason `check_docs_paths` and
`check_docs_publication` were red. So guarding it cost two real signals in order to
enforce a rule nobody wanted: every other unlinked page and every other dead path was
hidden behind it.

These tests pin both halves, because the exclusion is only correct if it is narrow. A
`user_manual` prefix match that also swallowed `contributor_manual` would turn two guards
off while reporting PASS, which is worse than the red it replaced.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load(name: str, relative: str):
    root = Path(__file__).resolve().parents[4]
    path = root / relative
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


docs_paths = _load("check_docs_paths", "scripts/check_docs_paths.py")
docs_publication = _load("check_docs_publication", "scripts/check_docs_publication.py")
ROOT = Path(__file__).resolve().parents[4]


class TestTheHandWrittenManualIsNotScanned:
    def test_docs_paths_scans_no_user_manual_page(self):
        leaked = [p for p in docs_paths.doc_files() if "user_manual" in p.parts]
        assert leaked == [], leaked

    def test_docs_publication_builds_no_user_manual_page(self):
        pages = docs_publication.built_pages((ROOT / "mkdocs.yml").read_text())
        leaked = sorted(p for p in pages if p.startswith("user_manual/"))
        assert leaked == [], leaked

    def test_a_path_naming_the_hand_written_manual_is_not_reported_absent(self):
        """A spec citing `docs/user_manual/whatever.md` is citing a chapter that may not
        be written yet, which is the author's business and not a docs defect."""
        absent = docs_paths.missing()
        leaked = sorted(p for p in absent if p.split("/")[:2] == ["docs", "user_manual"])
        assert leaked == [], leaked


class TestTheAiWrittenManualsAreStillGuarded:
    """The half that keeps the exclusion honest. If these ever read zero, the guards are
    off and saying PASS — the failure mode that is worse than being red."""

    def test_the_reference_manual_is_still_scanned(self):
        pages = [p for p in docs_paths.doc_files() if "reference_manual" in p.parts]
        assert len(pages) > 50, len(pages)

    def test_the_contributor_manual_is_still_scanned(self):
        pages = [p for p in docs_paths.doc_files() if "contributor_manual" in p.parts]
        assert len(pages) > 50, len(pages)

    def test_the_reference_manual_is_still_subject_to_the_nav_check(self):
        pages = docs_publication.built_pages((ROOT / "mkdocs.yml").read_text())
        assert any(p.startswith("reference_manual/") for p in pages)

    def test_the_exclusion_matches_a_whole_path_segment(self):
        """`user_manual` and not a prefix: a directory called `user_manual_drafts` is a
        different thing, and `contributor_manual` must never match."""
        assert docs_paths.HAND_WRITTEN_MANUAL == "user_manual"
        assert docs_publication.HAND_WRITTEN_MANUAL == "user_manual"
        docs = ROOT / "docs"
        assert docs_paths.is_hand_written(docs / "user_manual" / "a.md", docs)
        assert not docs_paths.is_hand_written(docs / "contributor_manual" / "a.md", docs)
        assert not docs_paths.is_hand_written(docs / "user_manual_drafts" / "a.md", docs)


class TestTheContributorManualIsNotPublished:
    """Owner 2026-12-01: the site is for people who use the app. The contributor manual
    and the Contributors page stay in the repository and are never built or linked."""

    def test_the_site_builds_no_contributor_page(self):
        text = (ROOT / "mkdocs.yml").read_text()
        assert docs_publication.internal_published(text) == set()
        pages = docs_publication.built_pages(text)
        assert not any(p.startswith("contributor_manual/") for p in pages)
        assert "contributors.md" not in pages

    def test_a_config_that_does_not_exclude_them_is_reported(self):
        leaked = docs_publication.internal_published("docs_dir: docs\n\nnav:\n  - Home: index.md\n")
        assert "contributors.md" in leaked
        assert sum(p.startswith("contributor_manual/") for p in leaked) > 50

    def test_a_nav_line_for_an_excluded_contributor_page_is_reported(self):
        text = (
            "docs_dir: docs\nexclude_docs: |\n  contributor_manual/\n  /contributors.md\n\n"
            "nav:\n  - Testing: contributor_manual/TESTING.md\n"
        )
        assert docs_publication.internal_published(text) == {"contributor_manual/TESTING.md"}

    def test_the_rule_matches_a_whole_path_segment(self):
        assert not docs_publication.is_internal("contributor_manual_notes/a.md")
        assert not docs_publication.is_internal("guide/contributors.md")
        assert docs_publication.is_internal("contributor_manual/a.md")
        assert docs_publication.is_internal("contributors.md")


class TestSpecFiguresAreNotPublished:
    """Website review 2026-12-01, finding 15: `docs/assets/<surface>/` holds a spec's figures, and
    mkdocs copies every file under `docs/` that `exclude_docs` does not name. The site's own
    pictures live in `assets/screens/` and `assets/users/`."""

    def test_no_spec_figure_folder_is_built_now(self):
        assert docs_publication.published_figure_folders((ROOT / "mkdocs.yml").read_text()) == []

    def test_an_asset_folder_the_config_does_not_exclude_is_reported(self, tmp_path, monkeypatch):
        for name in ("screens", "users", "activity-pane", "about"):
            (tmp_path / "docs" / "assets" / name).mkdir(parents=True)
        monkeypatch.setattr(docs_publication, "ROOT", tmp_path)
        text = "docs_dir: docs\nexclude_docs: |\n  /assets/about/\n\nnav:\n  - Home: index.md\n"
        assert docs_publication.published_figure_folders(text) == ["assets/activity-pane"]


class TestTheSiteScreenshots:
    """Owner 2026-12-03: the site's screenshots are stored under `docs/assets/screens/`, each
    under 400 KB. A page that names one that is not there shows a broken picture."""

    def _site(self, tmp_path, monkeypatch, page: str, shots: dict[str, int]):
        screens = tmp_path / "docs" / "assets" / "screens"
        screens.mkdir(parents=True)
        for name, size in shots.items():
            (screens / name).write_bytes(b"\0" * size)
        (tmp_path / "docs" / "index.md").write_text(page)
        monkeypatch.setattr(docs_publication, "ROOT", tmp_path)
        return "docs_dir: docs\n\nnav:\n  - Home: index.md\n"

    def test_the_site_as_committed_has_no_screenshot_fault(self):
        assert docs_publication.screenshot_faults((ROOT / "mkdocs.yml").read_text()) == []

    def test_a_screenshot_of_400_kb_or_more_is_reported(self, tmp_path, monkeypatch):
        text = self._site(tmp_path, monkeypatch, "# Home\n", {"hero.png": 400 * 1024, "reader.png": 400 * 1024 - 1})
        assert docs_publication.screenshot_faults(text) == ["assets/screens/hero.png is 400 KB; the limit is under 400 KB"]

    def test_a_page_naming_a_screenshot_that_is_not_there_is_reported(self, tmp_path, monkeypatch):
        page = '![The Reader](assets/screens/reader.png)\n<img src="assets/screens/gone.png" alt="x">\n'
        text = self._site(tmp_path, monkeypatch, page, {"reader.png": 10})
        assert docs_publication.screenshot_faults(text) == ["index.md names assets/screens/gone.png, which is not there"]

    def test_a_slot_inside_a_comment_is_not_a_reference(self, tmp_path, monkeypatch):
        text = self._site(tmp_path, monkeypatch, '<!-- <img src="assets/screens/later.png"> -->\n', {})
        assert docs_publication.screenshot_faults(text) == []

    def test_a_site_with_no_screens_folder_and_no_reference_has_no_fault(self, tmp_path, monkeypatch):
        (tmp_path / "docs").mkdir()
        (tmp_path / "docs" / "index.md").write_text("# Home\n")
        monkeypatch.setattr(docs_publication, "ROOT", tmp_path)
        assert docs_publication.screenshot_faults("docs_dir: docs\n\nnav:\n  - Home: index.md\n") == []


class TestBothGuardsPassNow:
    def test_docs_paths_exits_zero(self):
        import subprocess

        result = subprocess.run(
            [sys.executable, "scripts/check_docs_paths.py"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    def test_docs_publication_exits_zero(self):
        import subprocess

        result = subprocess.run(
            [sys.executable, "scripts/check_docs_publication.py"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr


class TestACopyWithoutGitReportsNoStaleEntryForAPathOnDisk:
    """A check runner's copy of the tree has no git, so `git_ignored` answers nothing and a
    gitignored path that is on that disk (`build`, `.claude`) is not in `absent`. Whether its
    allowlist entry is stale cannot be told there, and it was reported as stale (2026-12-01)."""

    def test_without_git_an_entry_on_disk_is_not_stale(self, tmp_path, monkeypatch):
        (tmp_path / "build").mkdir()
        monkeypatch.setattr(docs_paths, "ROOT", tmp_path)
        stale = docs_paths.stale_entries({"build", "gone"}, {"old/": "why", "also-gone": "why"}, {}, git_ok=False)
        assert stale == ["also-gone", "gone"]

    def test_with_git_an_entry_no_doc_names_is_stale_whether_or_not_it_is_on_disk(self, tmp_path, monkeypatch):
        (tmp_path / "build").mkdir()
        monkeypatch.setattr(docs_paths, "ROOT", tmp_path)
        stale = docs_paths.stale_entries({"build", "gone"}, {"old/": "why"}, {"gone": ["a.md"]}, git_ok=True)
        assert stale == ["build"]

    def test_a_tree_that_is_not_a_git_checkout_says_so(self, tmp_path, monkeypatch):
        monkeypatch.setattr(docs_paths, "ROOT", tmp_path)
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
        assert docs_paths.git_ok() is False

    def test_a_work_tree_whose_index_git_cannot_read_says_so(self, monkeypatch):
        """`rev-parse` succeeds there and `ls-files` and `check-ignore` fail (the runner, 2026-12-01)."""
        import subprocess
        import types

        def run(argv, **kw):
            code = 0 if "rev-parse" in argv else 128
            return types.SimpleNamespace(returncode=code, stdout="true\n" if code == 0 else "", stderr="")

        monkeypatch.setattr(subprocess, "run", run)
        assert docs_paths.git_ok() is False

    def test_a_copy_nested_in_another_repository_says_so(self, tmp_path, monkeypatch):
        """git answers there, for the outer repository: this file is not tracked in it."""
        import subprocess

        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        inner = tmp_path / "run-1"
        inner.mkdir()
        monkeypatch.setattr(docs_paths, "ROOT", inner)
        assert docs_paths.git_ok() is False


    def test_a_gitignored_path_that_is_tracked_in_this_tree_is_still_reported_ignored(self, tmp_path, monkeypatch):
        """`check-ignore` says nothing about a tracked path unless asked by pattern alone, so a
        tree that tracks `build/` read it as present and its allowlist entry as stale."""
        import subprocess

        git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        (tmp_path / ".gitignore").write_text("build/\n")
        (tmp_path / "build").mkdir()
        (tmp_path / "build" / "report.json").write_text("{}")
        subprocess.run([*git, "add", "-f", ".gitignore", "build/report.json"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "x"], check=True)
        monkeypatch.setattr(docs_paths, "ROOT", tmp_path)
        assert docs_paths.git_ignored(["build", "build/report.json", "docs"]) == {"build", "build/report.json"}

    def test_without_git_the_top_level_names_still_include_the_ones_gitignore_declares(self, tmp_path, monkeypatch):
        """The shipped copy holds no gitignored directory, so `build/releases` was not a path
        there, never reached the absent set, and its allowlist entry read as stale."""
        (tmp_path / ".gitignore").write_text("build/\n.claude/\n*.pyc\n")
        (tmp_path / "docs").mkdir()
        monkeypatch.setattr(docs_paths, "ROOT", tmp_path)
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
        assert docs_paths.top_level() == {".gitignore", "docs", "build", ".claude"}
