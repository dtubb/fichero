"""local.roadmap.check and local.roadmap.questions (master plan 2026-11-28, section 10 step 2)."""
from __future__ import annotations

import builtins
from pathlib import Path

import pytest

pytest.importorskip("yaml")

from fichero_builder import journal, roadmap  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def phases(*ps):
    return {"phases": [{"id": f"p{n}", "exit": "x", "milestones": ms} for n, ms in enumerate(ps)]}


def test_the_check_refuses_each_kind_of_bad_roadmap_and_notes_planned_milestones():
    d = phases(["a", "b"], ["b", "z"])
    d["phases"].append({"id": "p0", "milestones": [], "planned": ["new-one"]})
    bad, notes = roadmap.check(d, in_order=["a", "b", "c"], parked=["z"], on_github={"a", "b"})
    assert "phase id 'p0' is used twice" in bad and "phase p0 has no exit" in bad
    assert "milestone 'b' is in 2 phases: p0, p1" in bad and "milestone 'c' (build-order.md, In order) is in no phase" in bad
    assert "phase p1: milestone 'z' is not on GitHub" in bad and not any("'z' is not in build-order" in b for b in bad), "a Parked one is in build-order"
    assert notes == ["phase p0 plans 'new-one', not yet a milestone in build-order.md or on GitHub"]
    assert roadmap.check(phases(["a", "q"]), ["a"], [], None)[0] == ["phase p0: milestone 'q' is not in build-order.md"]


def test_the_committed_roadmap_passes_against_the_committed_build_order():
    d = roadmap.load(REPO)
    bad, _ = roadmap.check(d, *roadmap.build_order(REPO), on_github=None)
    assert bad == [] and roadmap.groups(d)["phase-1"] >= {"source-model", "activity"}


def test_the_current_phase_is_the_first_not_beside_with_open_issues():
    d = {"phases": [{"id": "b", "beside": True, "milestones": ["Builder"]}, {"id": "p1", "milestones": ["a"]}, {"id": "p2", "milestones": ["c"]}]}
    opened = {"Builder": 9, "a": 0, "c": 3}
    assert roadmap.current(d, opened.get)["id"] == "p2"
    opened["a"] = 1
    assert roadmap.current(d, opened.get)["id"] == "p1"


def test_questions_lists_the_unanswered_ones(tmp_path):
    (tmp_path / roadmap.QUESTIONS).parent.mkdir(parents=True)
    (tmp_path / roadmap.QUESTIONS).write_text("questions:\n  - {id: 1, question: a, answer: yes}\n  - {id: 2, question: b, answer: null}\n  - {id: 3, question: c}\n")
    assert [q["id"] for q in roadmap.questions(tmp_path)] == [2, 3] and len(roadmap.questions(tmp_path, False)) == 3


def test_with_no_pyyaml_the_verbs_refuse_with_a_row_not_a_traceback(tmp_path, monkeypatch, capsys):
    from fichero_builder import __main__ as cli
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda name, *a, **k: (_ for _ in ()).throw(ImportError(name)) if name == "yaml" else real(name, *a, **k))
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr("sys.argv", ["builder", "roadmap", "questions", "--root", str(REPO), "--state", str(tmp_path)])
    assert cli.main() == 2 and "REFUSED: PyYAML is not installed" in capsys.readouterr().out
    assert [r["ok"] for r in journal.read() if r.get("event") == "roadmap"] == [False]
