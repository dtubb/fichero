"""`plan.guard.one-spec-per-topic` (docs/contributor_manual/specs/harness/building-fichero-locally.md): scripts/check_spec_families.py
judges the spec families of the milestones at or before the build cursor and only reports the ones after it. Each test builds a
fixture repo (milestones.txt and spec files) and runs the guard's `run` as `main` does. Invented milestone names only."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_spec_families.py"
_SPEC = importlib.util.spec_from_file_location("check_spec_families", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)  # type: ignore[attr-defined]

SPECS = Path("docs/contributor_manual/specs")


def _spec(title, milestone, ids=(), body=""):
    bullets = "".join(f"- `{i}` [GAP] (#1) a behaviour.\n" for i in ids)
    return f"# {title}\n\n> Milestone: {milestone}\n> **Status: DRAFT**\n\n{body}\n## Behaviours\n\n{bullets}"


def _repo(tmp_path, files, order="alpha-area\nbeta-area\n"):
    (tmp_path / SPECS).mkdir(parents=True)
    (tmp_path / SPECS / "milestones.txt").write_text(order, encoding="utf-8")
    for rel, text in files.items():
        (tmp_path / SPECS / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / SPECS / rel).write_text(text, encoding="utf-8")
    return tmp_path


def _run(tmp_path, files, order="alpha-area\nbeta-area\n", strict=True):
    return _mod.run(_repo(tmp_path, files, order), strict=strict)


INDEX = _spec("Alpha area", "alpha-area", ["alpha.one"], "## Family\n\n- `area/alpha-more.md`\n")
MEMBER = _spec("More of alpha", "alpha-area", ["alpha.two"])


def test_a_clean_family_passes(tmp_path):
    code, lines = _run(tmp_path, {"area/alpha-area.md": INDEX, "area/alpha-more.md": MEMBER})
    assert code == 0, lines
    assert not [ln for ln in lines if ln.startswith("FAIL")]


def test_a_family_of_several_specs_needs_exactly_one_index(tmp_path):
    code, lines = _run(tmp_path / "none", {"area/alpha-one.md": MEMBER, "area/alpha-more.md": _spec("Other", "alpha-area")})
    assert code == 1 and any("alpha-area" in ln and "no index spec" in ln for ln in lines), lines
    two = _spec("Also an index", "alpha-area", body="## Family\n\n- `area/alpha-more.md`\n")
    code, lines = _run(tmp_path / "two", {"area/alpha-area.md": INDEX, "area/alpha-index.md": two, "area/alpha-more.md": MEMBER})
    assert code == 1 and any("two index specs" in ln for ln in lines), lines


def test_the_index_lists_every_member_and_only_files_that_exist(tmp_path):
    files = {"area/alpha-area.md": INDEX, "area/alpha-more.md": MEMBER, "area/alpha-extra.md": _spec("Extra", "alpha-area")}
    code, lines = _run(tmp_path / "unlisted", files)
    assert code == 1 and any("area/alpha-extra.md" in ln and "not listed" in ln for ln in lines), lines
    far = {"area/alpha-area.md": INDEX, "area/alpha-more.md": MEMBER, "other/alpha-far.md": _spec("Far", "alpha-area")}
    code, lines = _run(tmp_path / "far", far)
    assert code == 1 and any("other/alpha-far.md" in ln and "not listed" in ln for ln in lines), "a member in another folder"
    gone = _spec("Alpha area", "alpha-area", body="## Family\n\n- `area/alpha-more.md`\n- `area/alpha-gone.md`\n")
    code, lines = _run(tmp_path / "gone", {"area/alpha-area.md": gone, "area/alpha-more.md": MEMBER})
    assert code == 1 and any("area/alpha-gone.md" in ln and "does not exist" in ln for ln in lines), lines


def test_one_id_defined_in_two_files_fails(tmp_path):
    code, lines = _run(tmp_path, {"area/alpha-area.md": INDEX, "area/alpha-more.md": _spec("More of alpha", "alpha-area", ["alpha.one"])})
    assert code == 1 and any("alpha.one" in ln and "two spec files" in ln for ln in lines), lines


def test_two_specs_on_one_topic_fail(tmp_path):
    index = _spec("Alpha area", "alpha-area", body="## Family\n\n- `area/alpha-more.md`\n- `area/alpha-more-v2.md`\n")
    files = {"area/alpha-area.md": index, "area/alpha-more.md": MEMBER, "area/alpha-more-v2.md": _spec("Something else", "alpha-area")}
    code, lines = _run(tmp_path / "stem", files)
    assert code == 1 and any("one topic" in ln and "alpha-more-v2.md" in ln for ln in lines), lines
    files = {"area/alpha-area.md": index, "area/alpha-more.md": MEMBER,
             "area/alpha-more-v2.md": _spec("More of alpha — notes 2026-12-01", "alpha-area")}
    code, lines = _run(tmp_path / "title", files)
    assert code == 1 and any("one topic" in ln for ln in lines), lines


def test_a_build_order_outside_the_index_fails(tmp_path):
    member = _spec("More of alpha", "alpha-area", ["alpha.two"], "## Build order\n\n#### Step 1.1 — a step\n")
    code, lines = _run(tmp_path / "member", {"area/alpha-area.md": INDEX, "area/alpha-more.md": member})
    assert code == 1 and any("area/alpha-more.md" in ln and "build order" in ln.lower() for ln in lines), lines
    index = INDEX + "\n## Build order\n\n#### Step 1.1 — a step\n"
    code, lines = _run(tmp_path / "index", {"area/alpha-area.md": index, "area/alpha-more.md": MEMBER})
    assert code == 0, lines


def test_a_violation_after_the_cursor_is_a_report_line_and_at_or_before_it_fails(tmp_path):
    files = {"area/beta-one.md": _spec("Beta one", "beta-area"), "area/beta-two.md": _spec("Beta two", "beta-area")}
    code, lines = _run(tmp_path / "after", files)
    assert code == 0, lines
    assert any(ln.startswith("REPORT") and "beta-area" in ln for ln in lines), lines
    code, lines = _run(tmp_path / "at", files, order="# cursor: beta-area\nalpha-area\nbeta-area\n")
    assert code == 1 and any(ln.startswith("FAIL") and "beta-area" in ln for ln in lines), lines


def test_report_only_exits_zero_until_strict(tmp_path):
    files = {"area/alpha-one.md": MEMBER, "area/alpha-more.md": _spec("Other", "alpha-area")}
    code, lines = _run(tmp_path, files, strict=False)
    assert code == 0 and any("no index spec" in ln for ln in lines), lines
    assert _mod.STRICT is False, "report-only for its first 48 hours (review G2): a later commit sets it"


def test_a_spec_copy_in_a_hidden_directory_is_not_read(tmp_path):
    """The shared `scan_rglob` (scripts/_scan_files.py): a hidden worktree copy under the specs dir is never a second spec."""
    hidden = {".claude/worktrees/x/area/alpha-area.md": INDEX, ".claude/worktrees/x/area/alpha-more.md": MEMBER}
    code, lines = _run(tmp_path, {"area/alpha-area.md": INDEX, "area/alpha-more.md": MEMBER, **hidden})
    assert code == 0 and not [ln for ln in lines if ln.startswith("FAIL")], lines
