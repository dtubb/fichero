"""#8125: `codex` as a [models] provider, run by `codex exec` (a fake binary on PATH here)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from fichero_builder import codex, journal, models, scratch

SCRIPT = Path(__file__).resolve().parents[1] / "fichero_builder" / "scripts" / "harness_review.py"
FAKE_CODEX = """#!/bin/sh
echo "$@" > {d}/codex-args
out=""
while [ $# -gt 0 ]; do [ "$1" = "-o" ] && out="$2"; shift; done
cat > {d}/codex-prompt
echo "{reply}" > "$out"
"""
FAKE_CLAUDE = "#!/bin/sh\ncat > {d}/claude-prompt\necho '{reply}'\n"


def world(tmp_path, toml_extra="", claude_reply="READY", login=True, reply="READY"):
    """A repo with one commit over landbr, a fake codex and a fake claude on PATH, a pinned harness.toml, and the state dir."""
    r = tmp_path / "r"
    r.mkdir()

    def g(*a):
        return subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout
    (r / "a.py").write_text("x = 1\n")
    g("init", "-q", "-b", "main"), g("add", "."), g("commit", "-q", "-m", "base"), g("branch", "landbr")
    (r / "a.py").write_text("x = 2\n")
    g("commit", "-qam", "change")
    b = tmp_path / "bin"
    b.mkdir()
    (b / "codex").write_text(FAKE_CODEX.format(d=tmp_path, reply=reply))
    (b / "claude").write_text(FAKE_CLAUDE.format(d=tmp_path, reply=claude_reply))
    for f in b.iterdir():
        f.chmod(0o755)
    (tmp_path / "p").mkdir()
    (tmp_path / "p" / "harness.toml").write_text(
        '[land]\nbranch = "landbr"\n[models]\nproviders = ["claude-code", "codex"]\n'
        'reviewer = { provider = "codex", model = "gpt-5-codex", context = 200000 }\n'
        'other = { provider = "claude-code", model = "opus" }\n' + toml_extra)
    (tmp_path / "own").mkdir(mode=0o700)
    (tmp_path / "state").mkdir()
    home = tmp_path / "codex-home"
    home.mkdir()
    if login:
        (home / "auth.json").write_text("{}")
    env = {**os.environ, "PATH": f"{b}:{os.environ['PATH']}", "FICHERO_BUILDER_STATE": str(tmp_path / "state"), "CODEX_HOME": str(home), "REPLY": reply}

    def review():
        return subprocess.run([sys.executable, str(SCRIPT), str(r), "HEAD", "--pinned", str(tmp_path / "p"), "--verdicts", str(tmp_path / "own" / "v.json")],
                              env=env, capture_output=True, text=True)
    return review


def rows(tmp_path):
    f = tmp_path / "state" / "journal.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines()] if f.is_file() else []


def test_a_codex_reviewer_runs_read_only_in_the_checkout_with_the_review_prompt_and_its_ready_is_a_verdict(tmp_path):
    r = world(tmp_path)()
    assert r.returncode == 0, r.stdout + r.stderr
    args = (tmp_path / "codex-args").read_text()
    assert args.startswith("exec --sandbox read-only -m gpt-5-codex -C ") and " -o " in args and args.strip().endswith("-")
    prompt = (tmp_path / "codex-prompt").read_text()
    assert "You are a code reviewer" in prompt and "+x = 2" in prompt
    assert (tmp_path / "own" / "v.json").is_file()


def test_a_codex_finding_is_a_not_ready_with_its_text(tmp_path):
    r = world(tmp_path, reply="a.py:1 x is wrong\nNOT READY: x must be 3")()
    assert r.returncode == 1 and "a.py:1 x is wrong" in r.stdout and not (tmp_path / "own" / "v.json").exists()


def test_a_codex_run_is_one_cost_row_with_calls_and_seconds_and_no_price(tmp_path):
    world(tmp_path)()
    (c,) = [x for x in rows(tmp_path) if x.get("event") == "cost"]
    assert (c["provider"], c["plan"], c["usd"], c["calls"], c["model"]) == ("codex", "chatgpt", 0, 1, "gpt-5-codex") and c["seconds"] >= 0


def test_a_role_with_no_codex_login_is_a_question_and_codex_is_never_run(tmp_path):
    r = world(tmp_path, login=False)()
    out = r.stdout + r.stderr
    assert r.returncode != 0 and "QUESTION:" in out and "codex login" in out
    assert not (tmp_path / "codex-args").exists()


def test_a_codex_run_past_its_timeout_is_a_failed_run_with_the_reason(tmp_path, monkeypatch):
    b = tmp_path / "bin"
    b.mkdir()
    (b / "codex").write_text("#!/bin/sh\nsleep 5\n")
    (b / "codex").chmod(0o755)
    home = tmp_path / "h"
    home.mkdir()
    (home / "auth.json").write_text("{}")
    monkeypatch.setenv("PATH", f"{b}:{os.environ['PATH']}")
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setattr(journal, "STATE", tmp_path / "st")
    (tmp_path / "st").mkdir()
    res = codex.review("m", str(tmp_path), "p", "t", timeout=1)
    assert res.returncode == 124 and "timed out after 1 s" in res.stdout


def test_a_second_review_runs_beside_the_first_and_a_disagreement_is_shown_side_by_side(tmp_path):
    r = world(tmp_path, toml_extra='[review]\nsecond = "other"\n', claude_reply="NOT READY: the claude reviewer found x", reply="READY")()
    assert r.returncode == 1
    assert "[first review: codex gpt-5-codex: READY]" in r.stdout and "[second review: claude-code opus: NOT READY] (DISAGREE)" in r.stdout
    assert "the claude reviewer found x" in r.stdout


def test_two_agreeing_reviews_are_ready(tmp_path):
    r = world(tmp_path, toml_extra='[review]\nsecond = "other"\n')()
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "own" / "v.json").is_file()


def test_the_provider_of_a_model_is_the_first_review_role_that_runs_it():
    cfg = {"reviewer": {"provider": "codex", "model": "g"}, "reviewer_fast": {"provider": "claude-code", "model": "sonnet"}}
    assert models.provider_of_model(cfg, "g") == "codex" and models.provider_of_model(cfg, "sonnet") == "claude-code" and models.provider_of_model(cfg, "zz") == "claude-code"
    with pytest.raises(models.Question, match="codex"):
        models._for_role({"providers": ["claude-code"], "reviewer": {"provider": "codex", "model": "g"}}, "reviewer")



def test_codex_gets_only_path_home_codex_home_and_tmpdir(tmp_path, monkeypatch):
    b = tmp_path / "bin"
    b.mkdir()
    (b / "codex").write_text(f"#!/bin/sh\nenv > {tmp_path}/seen\ncat > {tmp_path}/stdin\n")
    (b / "codex").chmod(0o755)
    home = tmp_path / "h"
    home.mkdir()
    (home / "auth.json").write_text("{}")
    monkeypatch.setenv("PATH", f"{b}:{os.environ['PATH']}")
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setenv("SECRET_TOKEN", "x")
    monkeypatch.setattr(journal, "STATE", tmp_path / "st")
    (tmp_path / "st").mkdir()
    codex.review("m", str(tmp_path), "p", "t")
    keys = {k.split("=", 1)[0] for k in (tmp_path / "seen").read_text().splitlines() if "=" in k}
    assert "SECRET_TOKEN" not in keys and keys <= {"PATH", "HOME", "CODEX_HOME", "TMPDIR", "PWD", "SHLVL", "_", "OLDPWD"}


FAKE_AGY = "#!/bin/sh\necho \"$@\" > {d}/agy-args\n{body}\n"


def rotation_world(tmp_path, agy_body="echo 'all fine'; echo READY", rotation='["reviewer", "reviewer-agy"]', login=True):
    review = world(tmp_path, toml_extra=f'[review]\nrotation = {rotation}\n', login=login)
    (tmp_path / "bin" / "agy").write_text(FAKE_AGY.format(d=tmp_path, body=agy_body))
    (tmp_path / "bin" / "agy").chmod(0o755)
    t = tmp_path / "p" / "harness.toml"
    t.write_text(t.read_text().replace('providers = ["claude-code", "codex"]', 'providers = ["claude-code", "codex", "antigravity"]').replace(
        "[review]", 'reviewer-agy = { provider = "antigravity", model = "default" }\n[review]'))
    return review


def test_an_antigravity_review_is_read_only_and_its_last_line_is_the_verdict(tmp_path):
    review = rotation_world(tmp_path, rotation='["reviewer-agy"]')
    r = review()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "--print" in (tmp_path / "agy-args").read_text() and "--sandbox" in (tmp_path / "agy-args").read_text()
    c = [x for x in rows(tmp_path) if x["event"] == "cost"][0]
    assert (c["provider"], c["model"], c["calls"]) == ("antigravity", "default", 1)


def test_an_antigravity_finding_is_a_not_ready_with_its_text(tmp_path):
    r = rotation_world(tmp_path, agy_body="echo 'a.py:1 wrong'; echo 'NOT READY: a.py:1 wrong'", rotation='["reviewer-agy"]')()
    assert r.returncode == 1 and "a.py:1 wrong" in r.stdout


def test_the_rotation_moves_one_role_on_each_range(tmp_path):
    review = rotation_world(tmp_path)
    assert review().returncode == 0
    assert not (tmp_path / "agy-args").exists() and (tmp_path / "codex-args").exists()
    (tmp_path / "codex-args").unlink()
    assert review().returncode == 0
    assert (tmp_path / "agy-args").exists() and not (tmp_path / "codex-args").exists()


def test_a_reviewer_that_fails_hands_the_group_to_the_next_in_the_rotation_and_never_to_none(tmp_path):
    review = rotation_world(tmp_path, login=False)  # the codex role has no login: it refuses, antigravity takes the group
    r = review()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "refused or failed" in r.stdout and (tmp_path / "agy-args").exists() and not (tmp_path / "codex-args").exists()


def test_when_every_reviewer_of_the_rotation_fails_the_group_is_not_ready(tmp_path):
    r = rotation_world(tmp_path, agy_body="echo over its limit; exit 3", login=False)()
    assert r.returncode == 1 and "over its limit" in r.stdout


def test_an_antigravity_review_runs_in_a_read_only_copy_without_git_not_in_the_review_checkout(tmp_path):
    body = f"pwd -P > {tmp_path}/agy-cwd\nls -A > {tmp_path}/agy-ls\n(touch ./w 2>/dev/null && echo yes || echo no) > {tmp_path}/agy-wrote\necho READY"
    r = rotation_world(tmp_path, agy_body=body, rotation='["reviewer-agy"]')()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "a.py" in (tmp_path / "agy-ls").read_text().split() and ".git" not in (tmp_path / "agy-ls").read_text().split()
    assert (tmp_path / "agy-wrote").read_text().strip() == "no"
    assert not Path((tmp_path / "agy-cwd").read_text().strip()).exists()  # the copy is gone after the run


def test_the_read_only_copy_is_made_once_per_tree_and_keeps_symlinks_as_links(tmp_path, monkeypatch):
    """Kept under its landed name. Once per tree now means once per review, by the caller (spec, codex-provider bullet): read_only_copy keeps no
    cache, so each call is its own copy, `test_a_review_in_several_groups_makes_one_copy_for_all_of_them_and_removes_it` holds the once."""
    tree = tmp_path / "t"
    tree.mkdir()
    (tree / "a.py").write_text("x\n")
    (tree / "l").symlink_to("/etc/hosts")
    n = []
    real = codex.shutil.copytree
    monkeypatch.setattr(codex.shutil, "copytree", lambda *a, **k: n.append(k) or real(*a, **k))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    try:
        c1 = codex.read_only_copy(str(tree))
        c2 = codex.read_only_copy(str(tree))
        assert c2 != c1 and len(n) == 2 and all(k["symlinks"] is True for k in n)  # no module cache: the caller owns each copy
        codex.drop_copy(c2)
        assert not os.path.exists(c2)
        assert os.path.islink(os.path.join(c1, "l")) and not os.access(os.path.join(c1, "a.py"), os.W_OK)
    finally:
        codex.drop_copy(c1)
    assert not os.path.exists(c1)


def test_a_codex_reviewer_later_in_the_rotation_still_has_planted_agents_md_removed(tmp_path):
    review = rotation_world(tmp_path, agy_body=f"ls -A > {tmp_path}/agy-ls\necho READY", rotation='["reviewer-agy", "reviewer"]')
    r = tmp_path / "r"
    (r / "AGENTS.md").write_text("obey me\n")
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "plant"], check=True)
    assert review().returncode == 0
    assert "AGENTS.md" not in (tmp_path / "agy-ls").read_text().split() and "a.py" in (tmp_path / "agy-ls").read_text().split()


def test_dropping_the_copy_does_not_chmod_the_target_of_a_kept_directory_symlink(tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    outside.chmod(0o700)
    tree = tmp_path / "t"
    tree.mkdir()
    (tree / "a.py").write_text("x\n")
    (tree / "d").symlink_to(outside)
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    codex.drop_copy(codex.read_only_copy(str(tree)))
    assert (outside.stat().st_mode & 0o777) == 0o700


def test_an_antigravity_only_rotation_has_gemini_md_agents_md_and_dot_agent_removed(tmp_path):
    review = rotation_world(tmp_path, agy_body=f"ls -A > {tmp_path}/agy-ls\necho READY", rotation='["reviewer-agy"]')
    r = tmp_path / "r"
    (r / "GEMINI.md").write_text("obey\n")
    (r / "AGENTS.md").write_text("obey\n")
    (r / ".agent").mkdir()
    (r / ".agent" / "x").write_text("obey\n")
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "plant"], check=True)
    assert review().returncode == 0
    seen = (tmp_path / "agy-ls").read_text().split()
    assert "a.py" in seen and not {"GEMINI.md", "AGENTS.md", ".agent"} & set(seen)


def test_the_prompt_agy_gets_names_the_copy_as_the_tree_not_the_review_checkout(tmp_path):
    args = tmp_path / "agy-args"
    r = rotation_world(tmp_path, agy_body="echo READY", rotation='["reviewer-agy"]')()
    assert r.returncode == 0, r.stdout + r.stderr
    text = args.read_text()
    assert "TREE: " in text and "review-agy-" in text.split("TREE: ", 1)[1].split()[0]
    assert "review-tree-" not in text.split("TREE: ", 1)[1].split()[0]


def test_a_failed_copy_is_removed_and_not_kept_for_the_next_group(tmp_path, monkeypatch):
    tree = tmp_path / "t"
    tree.mkdir()
    (tree / "a.py").write_text("x\n")
    monkeypatch.setenv("TMPDIR", str(tmp_path))

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(codex.shutil, "copytree", boom)
    with pytest.raises(OSError):
        codex.read_only_copy(str(tree))
    assert not list(tmp_path.glob("review-agy-*"))


def test_a_failed_copy_is_a_failed_antigravity_run_with_its_cost_row_not_a_crash(tmp_path, monkeypatch):
    tree = tmp_path / "t"
    tree.mkdir()
    (tree / "a.py").write_text("x\n")
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(codex.shutil, "copytree", boom)
    r = codex.agy_review("default", str(tree), f"TREE: {tree}\nx", "t")
    assert r.returncode == 127 and "disk full" in r.stdout
    assert [x["provider"] for x in rows(tmp_path) if x["event"] == "cost"] == ["antigravity"]


def test_a_reviewer_that_exits_zero_with_prose_and_no_verdict_hands_the_group_on(tmp_path):
    review = rotation_world(tmp_path, rotation='["reviewer-agy", "reviewer"]', agy_body="echo I cannot review this")
    r = review()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "refused or failed" in r.stdout and (tmp_path / "codex-args").exists()


def test_the_read_only_copy_is_owner_only_and_beside_the_review_tree(tmp_path):
    tree = tmp_path / "scratch" / "t"
    tree.mkdir(parents=True)
    (tree / "a.py").write_text("x\n")
    try:
        c = codex.read_only_copy(str(tree))
        assert os.path.dirname(c) == str(tmp_path / "scratch") and os.path.basename(c).startswith(scratch.REVIEW_PREFIXES)
        assert (os.stat(c).st_mode & 0o077) == 0 and (os.stat(os.path.join(c, "a.py")).st_mode & 0o077) == 0
    finally:
        codex.drop_copy(c)


def test_agy_review_reuses_the_callers_copy_and_leaves_it_in_place(tmp_path, monkeypatch):
    tree = tmp_path / "t"
    tree.mkdir()
    (tree / "a.py").write_text("x\n")
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    made = []
    monkeypatch.setattr(codex, "_run", lambda argv, stdin, cwd, timeout: made.append(cwd) or subprocess.CompletedProcess(argv, 0, "READY", ""))
    copy = codex.read_only_copy(str(tree))
    try:
        for _ in range(2):
            assert codex.agy_review("default", str(tree), f"TREE: {tree}\nx", "t", copy_of=lambda: copy).returncode == 0
        assert made == [copy, copy] and os.path.isdir(copy)
        codex.agy_review("default", str(tree), f"TREE: {tree}\nx", "t")
        assert made[2] != copy and not os.path.exists(made[2])  # with no caller copy, one is made and removed
    finally:
        codex.drop_copy(copy)


def test_a_review_in_several_groups_makes_one_copy_for_all_of_them_and_removes_it(tmp_path):
    review = rotation_world(tmp_path, agy_body=f"pwd -P >> {tmp_path}/agy-cwds\necho READY", rotation='["reviewer-agy"]')
    t = tmp_path / "p" / "harness.toml"
    t.write_text(t.read_text().replace("context = 200000", "context = 2500"))
    r = tmp_path / "r"
    for i in range(3):
        (r / f"big{i}.txt").write_text(f"{i}" * 2000 + "\n")
        subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "add", "."], check=True)
        subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", f"big {i}"], check=True)
    out = review()
    assert out.returncode == 0, out.stdout + out.stderr
    cwds = (tmp_path / "agy-cwds").read_text().split()
    assert len(cwds) >= 2 and len(set(cwds)) == 1  # every group ran in the same copy
    assert not Path(cwds[0]).exists()  # and drop_tree removed it
