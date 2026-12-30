"""dev-workflows.builder.cluster (#8732): a cluster of issues run through the real brief path (`milestone.write_briefs` with
`brief_tool.cluster_for`), with a fake issue reader: one brief per step, every issue in it, the rules line, the DONE line, and a
cluster over the line cap cut into chained parts."""
from __future__ import annotations

from fichero_builder import brief_tool, milestone


def _issue(n, body="b", assoc="OWNER", title=None):
    return {"number": n, "title": title or f"issue {n}", "body": body, "authorAssociation": assoc, "comments": []}


def _run(tmp_path, issues, rules="Rule one."):
    (tmp_path / "harness.toml").write_text(f'[brief]\nrules = "{rules}"\n')
    planned = {"clusters": [{"step": "1.1", "title": "t", "issues": [{"number": i["number"]} for i in issues], "waits": []}]}
    by = {i["number"]: i for i in issues}
    written = milestone.write_briefs(planned, out=tmp_path / "out", repo_dir=tmp_path, base="abc1234", rules=rules, fetch=lambda n: by[n],
                                     cluster=brief_tool.cluster_for(tmp_path))
    return planned, written


def test_a_cluster_runs_to_one_brief_with_every_issue_the_rules_and_the_done_line(tmp_path):
    _, written = _run(tmp_path, [_issue(7, "first body"), _issue(8, "second body"), _issue(9, "hidden", assoc="NONE", title="evil title")])
    (p,) = written
    text = p.read_text()
    lines = text.splitlines()
    assert "Branch step-1.1" in lines[0] and "base abc1234" in lines[0]
    assert lines[2] == "Rule one.", "the rules are the third line"
    assert "#7, #8, #9" in text and "first body" in text and "second body" in text
    assert "DONE <short sha of branch head>" in text
    assert "hidden" not in text and "evil title" not in text, "an untrusted author's text is left out"
    assert "gh issue" not in text, "the worker is never told to use gh"


def test_a_cluster_over_the_line_cap_is_cut_into_chained_parts_each_with_its_own_brief(tmp_path):
    big = "\n".join(f"line {i}" for i in range(70))
    planned, written = _run(tmp_path, [_issue(7, big), _issue(8, big)])
    assert [p.name for p in written] == ["brief-step-1.1.p1.txt", "brief-step-1.1.p2.txt"]
    assert [c["step"] for c in planned["clusters"]] == ["1.1.p1", "1.1.p2"] and planned["clusters"][1]["waits"] == ["1.1.p1"]
    assert "#7" in written[0].read_text() and "#8" not in written[0].read_text() and "#8" in written[1].read_text()
