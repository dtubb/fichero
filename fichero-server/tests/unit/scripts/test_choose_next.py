from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[4]
MODULE_PATH = ROOT / "scripts" / "choose_next.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("choose_next_under_test", MODULE_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _milestones_root(tmp_path: Path, names: list[str]) -> Path:
    f = tmp_path / "docs/contributor_manual/specs/milestones.txt"
    f.parent.mkdir(parents=True)
    f.write_text("# a comment line is not a milestone\n" + "\n".join(names) + "\n", encoding="utf-8")
    return tmp_path


def test_plan_tiers_are_the_milestones_file_in_order(tmp_path: Path) -> None:
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt, not the old agents roadmap's tiers.
    choose_next = _load_module()
    tiers = choose_next.plan_tiers(_milestones_root(tmp_path, ["Dev & Build Harness", "Developer Experience"]))

    assert [tier.key for tier in tiers] == ["1", "2"]
    assert tiers[0].milestones == ("Dev & Build Harness",)
    assert tiers[1].milestones == ("Developer Experience",)


def test_select_batch_prefers_dev_build_harness_before_developer_experience(tmp_path: Path) -> None:
    choose_next = _load_module()

    tiers = choose_next.plan_tiers(_milestones_root(tmp_path, ["Dev & Build Harness", "Developer Experience"]))

    issues = [
        choose_next.Issue(2871, "verify_all planner", ("backend",), (), "Dev & Build Harness"),
        choose_next.Issue(2888, "CLI keystone", ("backend",), (), "Developer Experience"),
    ]

    selection = choose_next.select_batch(tiers, issues)

    assert selection["milestone"] == "Dev & Build Harness"
    assert [issue["number"] for issue in selection["issues"]] == [2871]


def test_cli_picks_the_first_open_milestones_first_issue_from_a_fixture(tmp_path: Path) -> None:
    # #8514: the first milestone in milestones.txt with open, ready work; inside it, the Project's issue order (the fixture's order).
    root = _milestones_root(tmp_path, ["done-milestone", "second", "third"])
    fixture = tmp_path / "issues.json"
    fixture.write_text(json.dumps([
        {"number": 5, "title": "third's issue", "milestone": {"title": "third"}, "labels": [], "assignees": []},
        {"number": 9, "title": "first in the Project", "milestone": {"title": "second"}, "labels": [], "assignees": []},
        {"number": 7, "title": "second in the Project", "milestone": {"title": "second"}, "labels": [], "assignees": []},
        {"number": 3, "title": "claimed", "milestone": {"title": "done-milestone"}, "labels": [], "assignees": [{"login": "x"}]},
    ]), encoding="utf-8")
    out = subprocess.run([sys.executable, str(MODULE_PATH), "--root", str(root), "--issues-json", str(fixture), "--json"],
                         capture_output=True, text=True, check=True)
    selection = json.loads(out.stdout)

    assert selection["milestone"] == "second"
    assert selection["issues"][0]["number"] == 9


def test_offline_falls_back_to_the_milestones_file_alone(tmp_path: Path) -> None:
    choose_next = _load_module()
    tiers = choose_next.plan_tiers(_milestones_root(tmp_path, ["first", "second"]))

    selection = choose_next.offline_selection(tiers, "no token")

    assert selection["milestone"] == "first"
    assert selection["mode"] == "offline"
    assert selection["issues"] == []
    assert "Milestone 1: first" in choose_next.render_text(selection)


def test_self_test_passes() -> None:
    assert subprocess.run([sys.executable, str(MODULE_PATH), "--self-test"], capture_output=True, text=True).returncode == 0


def test_numbered_milestone_titles_match_the_plain_names_in_the_list(tmp_path: Path) -> None:
    """#8649: GitHub's `02 Developer Experience` is the milestone milestones.txt names `Developer Experience`."""
    choose_next = _load_module()
    tiers = choose_next.plan_tiers(_milestones_root(tmp_path, ["Dev & Build Harness", "Developer Experience"]))
    issues = [choose_next.Issue(2888, "CLI keystone", ("backend",), (), "02 Developer Experience")]

    selection = choose_next.select_batch(tiers, issues)

    assert [i["number"] for i in selection["issues"]] == [2888]
    assert choose_next.target_milestones.same("02 Developer Experience", "Developer Experience")
