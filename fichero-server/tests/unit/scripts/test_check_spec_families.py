"""scripts/check_spec_families.py (plan.family.one-index-spec, plan.family.index-lists-members, gate item 6): one index spec per
milestone family, members listed, no same topic twice, cursor-scoped (strict at or before the build cursor, report-only after
it), report-only until the strict day. Offline, text only; each fixture is a scratch tree."""
from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_spec_families.py"
_SPEC = importlib.util.spec_from_file_location("check_spec_families", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)  # type: ignore[attr-defined]

SPECS = "docs/contributor_manual/specs"


def _tree(tmp_path, names=("alpha", "beta"), cursor="alpha", specs=None):
    (tmp_path / "docs/contributor_manual/specs").mkdir(parents=True)
    (tmp_path / "docs/contributor_manual/specs/milestones.txt").write_text(
        f"# cursor: {cursor}\n" + "".join(f"{n}\n" for n in names)
    )
    for rel, text in (specs or {}).items():
        p = tmp_path / SPECS / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return tmp_path


def _index(milestone="alpha", members=("harness/member.md",), extra=""):
    listed = "".join(f"- {m}\n" for m in members)
    return f"# Alpha — Design Spec (#1)\n\n> Milestone: {milestone}\n> **Status: APPROVED**\n\n## Family\n\n{listed}\n{extra}"


def _member(milestone="alpha", bullet="alpha.one", title="Member — Design Spec (#2)", extra=""):
    return (
        f"# {title}\n\n> Milestone: {milestone}\n> **Status: APPROVED**\n\n"
        f"- `{bullet}` [OK] (#2) — does the thing.\n{extra}"
    )


def _clean(tmp_path):
    return _tree(tmp_path, specs={"harness/alpha.md": _index(), "harness/member.md": _member()})


def test_a_clean_family_passes(tmp_path):
    fails, reports = _mod.problems(_clean(tmp_path))
    assert fails == [] and reports == []


def test_an_open_milestone_with_members_and_no_index_spec_fails(tmp_path):
    root = _tree(tmp_path, specs={"harness/member.md": _member()})
    fails, _ = _mod.problems(root)
    assert any("no index spec" in f and "alpha" in f for f in fails), fails


def test_a_member_not_listed_in_the_family_section_fails(tmp_path):
    root = _tree(tmp_path, specs={"harness/alpha.md": _index(members=()), "harness/member.md": _member()})
    fails, _ = _mod.problems(root)
    assert any("harness/member.md" in f and "not listed" in f for f in fails), fails


def test_a_listed_path_that_does_not_exist_fails(tmp_path):
    root = _tree(tmp_path, specs={"harness/alpha.md": _index(members=("harness/gone.md",))})
    fails, _ = _mod.problems(root)
    assert any("harness/gone.md" in f and "does not exist" in f for f in fails), fails


def test_an_index_without_a_family_section_fails(tmp_path):
    root = _tree(tmp_path, specs={"harness/alpha.md": "# Alpha\n\n> Milestone: alpha\n", "harness/member.md": _member()})
    fails, _ = _mod.problems(root)
    assert any("## Family" in f for f in fails), fails


def test_a_bullet_id_defined_in_two_spec_files_fails(tmp_path):
    root = _tree(
        tmp_path,
        specs={
            "harness/alpha.md": _index(),
            "harness/member.md": _member(bullet="alpha.one"),
            "harness/other.md": _member(bullet="alpha.one", title="Other — Design Spec (#3)"),
        },
    )
    fails, _ = _mod.problems(root)
    assert any("alpha.one" in f and "defined" in f for f in fails), fails


def test_two_specs_on_one_topic_by_title_or_suffixed_stem_fail(tmp_path):
    by_suffix = _tree(
        tmp_path / "a",
        specs={
            "harness/alpha.md": _index(members=("harness/member.md", "harness/member-v2.md")),
            "harness/member.md": _member(),
            "harness/member-v2.md": _member(bullet="alpha.two", title="Member two — Design Spec (#4)"),
        },
    )
    fails, _ = _mod.problems(by_suffix)
    assert any("same topic" in f and "member" in f for f in fails), fails

    by_title = _tree(
        tmp_path / "b",
        specs={
            "harness/alpha.md": _index(members=("harness/member.md", "harness/twin.md")),
            "harness/member.md": _member(),
            "harness/twin.md": _member(bullet="alpha.two", title="Member — Design Spec (#2)"),
        },
    )
    fails, _ = _mod.problems(by_title)
    assert any("same topic" in f for f in fails), fails


def test_a_build_order_section_in_a_member_spec_fails(tmp_path):
    root = _tree(tmp_path, specs={"harness/alpha.md": _index(), "harness/member.md": _member(extra="\n## Build order\n")})
    fails, _ = _mod.problems(root)
    assert any("harness/member.md" in f and "Build order" in f for f in fails), fails


def test_a_violation_after_the_cursor_is_reported_and_never_failed(tmp_path):
    root = _tree(
        tmp_path,
        specs={"harness/alpha.md": _index(), "harness/member.md": _member(), "harness/later.md": _member(milestone="beta", bullet="beta.one")},
    )
    fails, reports = _mod.problems(root)
    assert fails == [], fails
    assert any("beta" in r and "no index spec" in r for r in reports), reports


def test_a_spec_that_names_no_milestone_is_reported_not_failed(tmp_path):
    root = _tree(tmp_path, specs={"harness/alpha.md": _index(), "harness/member.md": _member(), "harness/loose.md": "# Loose\n\nno header\n"})
    fails, reports = _mod.problems(root)
    assert fails == [], fails
    assert any("harness/loose.md" in r for r in reports), reports


def test_report_only_before_the_strict_day_and_strict_from_it():
    failure = ["harness/alpha.md: no index spec"]
    assert _mod.verdict(failure, [], date(2026, 12, 27)) == 0
    assert _mod.verdict(failure, [], date(2026, 12, 28)) == 1
    assert _mod.verdict([], [], date(2026, 12, 30)) == 0


def test_a_numbered_milestone_list_and_cursor_match_plain_spec_names(tmp_path):
    """#8649: `13 alpha` in milestones.txt (and as the cursor) is the milestone a spec's `> Milestone: alpha` names."""
    root = _tree(tmp_path, names=("01 alpha", "02 beta"), cursor="01 alpha",
                 specs={"harness/member.md": _member()})
    fails, _ = _mod.problems(root)
    assert any("no index spec" in f and "alpha" in f for f in fails), fails  # alpha is recognised as listed and at the cursor
    root2 = _tree(tmp_path / "b", names=("01 alpha",), cursor="alpha",
                  specs={"harness/alpha.md": _index(milestone="01 alpha"), "harness/member.md": _member()})
    assert _mod.problems(root2) == ([], [])
