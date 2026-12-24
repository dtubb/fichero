"""The builder walks GitHub's milestones in build order (#8554 piece 1, `dev-workflows.tool.github-walk`): the rank is the
description's `Build order: N of M`, the spec the first specs path in it; a milestone with neither is reported, never guessed;
with no network the last walk is used and says so. The descriptions are real ones, verbatim."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fichero_builder import journal, plan, work_store

TRANSPORT = {"number": 264, "title": "transport-http-uds", "description": "Build order: 2 of 89. Design-led spec: docs/contributor/specs/transport-http-uds.md — engine transport contract (UDS / HTTPS / in-memory)."}
READABLE = {"number": 280, "title": "kg-readable-representation", "description": "Build order: 21 of 89. docs/contributor/specs/kg-readable-representation.md — deterministic, no-LLM, multilingual (language-of-SVO) narrative rendering of the KG (regest/biography/gazetteer) via the Reiter-Dale pipeline; background; cite-to-segment + expose-KG provenance."}
BUILDER = {"number": 282, "title": "Builder", "description": "Build order: 57 of 89. The one harness spec: docs/contributor_manual/specs/harness/building-fichero-locally.md. Absorbs dev-workflows, dev-orchestration-harness, 'Builder: agent profiles and generic workflows', 'Builder app', performance-sweep, spec-pipeline and git-worktree-workflow (Phase 0, 2026-11-18)."}
SOURCE = {"number": 322, "title": "source-model", "description": "Build order: 9 of 89. Spec set: docs/contributor_manual/specs/source/ (foundation: source-model.md). One milestone for the whole set, by the maintainer's ruling of 2026-09-19. Segments and geometry, readings and apparatus, languages scripts and signs, the segment editor, formats in and out, models chains projects and the synced folder, rights and access. All files DRAFT; on branch spec/page-model until the maintainer says the set is ready."}
QUALITY = {"number": 399, "title": "quality", "description": "Build order: 76 of 89. Spec: (no spec: one milestone; bugs, engine bugs, performance and lint tagged by Area)\nPhase: beside every phase\nOrder: 33\nScope: bugs, performance, lint"}


class Store:
    def __init__(self, rows=None, fail=""):
        self.rows, self.fail = rows or [], fail

    def open_milestones(self):
        if self.fail:
            raise work_store.StoreError(self.fail)
        return self.rows


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    specs = tmp_path / "repo" / "docs" / "contributor_manual" / "specs"
    for f in ("harness/building-fichero-locally.md", "harness/transport-http-uds.md", "kg/kg-readable-representation.md", "source/source-model.md"):
        (specs / f).parent.mkdir(parents=True, exist_ok=True)
        (specs / f).write_text("# spec\n")
    return tmp_path / "repo"


def test_milestones_are_walked_by_their_build_order_rank_never_their_number(root):
    walked = plan.walk(root, Store([BUILDER, READABLE, TRANSPORT, SOURCE]))
    assert [m["title"] for m in walked["order"]] == ["transport-http-uds", "source-model", "kg-readable-representation", "Builder"]
    assert [m["rank"] for m in walked["order"]] == [2, 9, 21, 57]
    by = {m["title"]: m["spec"] for m in walked["order"]}
    assert by["Builder"] == "docs/contributor_manual/specs/harness/building-fichero-locally.md"
    assert by["transport-http-uds"] == "docs/contributor_manual/specs/harness/transport-http-uds.md", "a legacy path is its one file of that name"
    assert by["source-model"] == "docs/contributor_manual/specs/source/", "a folder spec stays a folder"
    assert walked["unplaced"] == [] and walked["cached"] == ""


def test_a_milestone_with_no_spec_path_or_no_rank_is_reported_never_guessed(root):
    no_rank = {"number": 1, "title": "loose", "description": "docs/contributor_manual/specs/harness/building-fichero-locally.md"}
    gone = {"number": 2, "title": "moved", "description": "Build order: 3 of 89. docs/contributor/specs/nowhere.md"}
    walked = plan.walk(root, Store([QUALITY, no_rank, gone, BUILDER]))
    assert [m["title"] for m in walked["order"]] == ["Builder"]
    why = dict(walked["unplaced"])
    assert set(why) == {"quality", "loose", "moved"}
    assert "no spec path" in why["quality"] and "no `Build order: N of M`" in why["loose"] and "nowhere.md" in why["moved"]
    rows = [r for r in journal.rows() if r.get("event") == "plan"]
    assert {r["milestone"] for r in rows} == {"quality", "loose", "moved"}, "each one a row for the manager"


def test_with_no_network_the_last_walk_is_used_and_says_so(root):
    first = plan.walk(root, Store([BUILDER, TRANSPORT]))
    again = plan.walk(root, Store(fail="gh api: no network"))
    assert again["order"] == first["order"]
    assert again["cached"] and "no network" in again["cached"]


def test_with_no_network_and_no_earlier_walk_it_refuses(root):
    with pytest.raises(plan.Refused, match="no network"):
        plan.walk(root, Store(fail="gh api: no network"))


def test_the_github_store_reads_only_open_milestones_with_their_descriptions():
    calls = []

    def gh(*args):
        calls.append(args)
        return json.dumps([{"number": 282, "title": "Builder", "description": BUILDER["description"], "open_issues": 3}])

    assert work_store.GithubStore(run=gh).open_milestones() == [BUILDER]
    assert "state=open" in calls[0][1]


def test_triage_walk_prints_the_order_and_what_it_cannot_place(root, capsys, monkeypatch):
    from types import SimpleNamespace

    from fichero_builder import triage
    monkeypatch.setattr(work_store, "open_store", lambda name, **kw: Store([BUILDER, QUALITY]))
    a = SimpleNamespace(close=None, move=None, root=str(root), gh="gh", dry=False, labels=False, specs=False, milestones=False,
                        assignees=False, order=False, walk=True)
    assert triage.main(a) == 0
    out = capsys.readouterr().out
    assert "57. Builder" in out and "docs/contributor_manual/specs/harness/building-fichero-locally.md" in out
    assert "not placed: quality" in out
    assert Path(journal.STATE).is_dir()
