"""plan.close.journal-row (#8622, docs/contributor_manual/specs/harness/spec-to-close.md): every close, hold, comment and label of a
landing is one `issue-close` journal row: issue, action, bullets, sha, train."""
from __future__ import annotations

from fichero_builder import journal, landed
from test_landed_verb import _ghv


def test_each_issue_a_landing_acts_on_is_one_issue_close_row(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    spec = tmp_path / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# X\n- `x.one` [GAP] (#7) — a\n- `x.two` [OK] (#8) — b\n")
    gh, _ = _ghv(tmp_path, {5: "needs-your-test"})
    c = {"sha": "abcdef1234", "subject": "fix: x", "tests": ["t.py"], "files": ["a.py"], "message": "fix: x\n"}
    cited = [{"kind": "fixes", "number": n, "rest": "", "commit": c} for n in (5, 7, 8)]
    landed.update_issues(gh, cited, "integration", "abcdef1234", {5, 7, 8}, set(), "t-1", root=tmp_path)
    rows = {r["issue"]: r for r in journal.read() if r["event"] == "issue-close"}
    assert {n: r["action"] for n, r in rows.items()} == {5: "hold", 7: "comment", 8: "close"}
    assert rows[7]["bullets"] == ["x.one [GAP]"] and rows[8]["bullets"] == ["x.two [OK]"] and rows[5]["bullets"] == []
    assert all(r["sha"] == "abcdef1234" and r["train"] == "t-1" for r in rows.values())
