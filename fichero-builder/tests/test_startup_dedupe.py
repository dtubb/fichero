"""#8216 startup-dedupe: each standing rule once at session start, stable prompt text before the worktree paths, older comments in a file."""
import tomllib
from pathlib import Path

from fichero_builder import brief_tool, profiles

ROOT = Path(__file__).resolve().parents[2]
RULES = tomllib.loads((ROOT / "harness.toml").read_text())["brief"]["rules"]
PROMPT = dict(worktree="/wt/abc", scratch="/scratch/abc", harness="Claude Code", model="Claude Sonnet 5.5")


def _issue(n_comments=5):
    return {"number": 7, "title": "t", "body": "b", "authorAssociation": "OWNER", "comments": [
        {"body": f"first line {i}\n" + "detail " * 80, "createdAt": f"2026-12-0{i}", "authorAssociation": "OWNER", "author": {"login": "mgr"}} for i in range(1, n_comments + 1)]}


def test_a_rule_the_common_prompt_carries_is_not_in_the_brief_rules_too():
    prompt = profiles.assemble(ROOT, **PROMPT)
    for rule in ("No reassuring", '"decided"', "re-pin it in the SAME commit", "lane_ready_check.sh", "BLOCKED:", "never skip on a guess", "Co-Authored-By"):
        assert rule not in RULES, rule
    for rule in ("No reassuring", "re-pin it in the SAME commit", "lane_ready_check.sh", "BLOCKED:", "Co-Authored-By"):
        assert prompt.count(rule) == 1, rule
    assert RULES.count("`Behaviour: <id>`") == 1 and "Behaviour: <id>" not in prompt, "the Behaviour trailer rule lives in [brief].rules only"


def test_a_cluster_brief_carries_the_task_rules_once_and_is_shorter_than_before():
    text = brief_tool.cluster([_issue(0)], repo=str(ROOT), branch="b", base="abc", rules=RULES)
    assert len(RULES) < 1200 and text.count("Python is [check].python") == 1 and text.count("LOAD: the machine is loaded") == 1
    assert text.count("Find code with the jcodemunch tools") == 1


def test_the_prompt_text_before_the_first_worktree_path_is_the_same_for_two_worktrees():
    a = profiles.assemble(ROOT, **PROMPT)
    b = profiles.assemble(ROOT, **{**PROMPT, "worktree": "/other/wt", "scratch": "/other/scratch"})
    cut = a.index("/wt/abc")
    assert a[:cut] == b[:cut] and cut > 0.8 * len(a), "only the closing section names the paths"


def test_older_comments_go_to_a_file_and_the_brief_names_it(tmp_path):
    full = brief_tool.build(_issue(), repo=str(tmp_path))
    text = brief_tool.build(_issue(), repo=str(tmp_path), refs=tmp_path / "refs")
    ref = tmp_path / "refs" / brief_tool.REFS_DIR / "issue-7-comments.md"
    assert len(text) < len(full) * 0.6 and f"{brief_tool.REFS_DIR}/issue-7-comments.md" in text and str(tmp_path) not in text
    assert text.count("### mgr") == brief_tool.KEEP_COMMENTS and "first line 4\ndetail" in text, "the newest stay whole"
    body = ref.read_text()
    assert all(f"first line {i}\n" in body for i in (1, 2, 3)) and "first line 5" not in body
    assert "- mgr 2026-12-03: first line 3" in text


def test_a_short_thread_writes_no_file_and_no_refs_leaves_the_brief_as_before(tmp_path):
    short = brief_tool.build(_issue(2), repo=str(tmp_path), refs=tmp_path / "refs")
    assert "Older comments" not in short and not (tmp_path / "refs").exists()
    assert "Older comments" not in brief_tool.build(_issue(), repo=str(tmp_path))



def test_write_briefs_puts_the_older_comments_beside_the_brief_files(tmp_path):
    from fichero_builder import milestone
    written = milestone.write_briefs({"clusters": [{"step": "1.1", "issues": [{"number": 7}]}]}, out=tmp_path / "out", repo_dir=str(tmp_path), base="b", rules="",
                                     fetch=lambda n: _issue(), cluster=brief_tool.cluster, lane="l")
    assert f"{brief_tool.REFS_DIR}/issue-7-comments.md in the worktree" in written[0].read_text()
    assert (tmp_path / "out" / brief_tool.REFS_DIR / "issue-7-comments.md").is_file()
