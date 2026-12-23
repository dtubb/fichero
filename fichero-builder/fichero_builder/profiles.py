"""Worker prompt assembly (agent-profiles.prompt.assembly, #6623): common + role + stack + project from `agents/`, with the run facts.

Common comes first and carries the `[policy]` reasons and the trailer line; a role, stack or project named with no file is a
ProfileError (a question for a person), never a silent skip. A worktree's own CLAUDE.md and the like are never read here.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

AGENTS = Path(__file__).resolve().parents[1] / "agents"
REPO = Path(__file__).resolve().parents[2]
# a task id, a commit sha, a date: a prompt is project-free and timeless
_PRIVATE = (r"#\d{3,}", r"\b[0-9a-f]{9,40}\b", r"\b20\d\d-\d\d-\d\d\b")


class ProfileError(Exception):
    pass


def trailer(model: str, harness: str, root=None) -> str:
    """`Written-By: <MODEL> using <HARNESS> using <[policy].product>`, MODEL the display name `harness.toml` [models.display] gives the
    alias the worker was started with; a name it does not list passes through unchanged."""
    toml = Path(root or REPO) / "harness.toml"
    doc = tomllib.loads(toml.read_text()) if toml.is_file() else {}
    names = doc.get("models", {}).get("display", {})
    base = re.sub(r"\[[^\]]*\]$", "", model)  # 2026-11-27: `claude-fable-5-2[1m]` is claude-fable-5-2 with a 1M context: its name
    return f"Written-By: {names.get(model, names.get(base, model))} using {harness} using {doc.get('policy', {}).get('product', 'Fichero Builder')}"


def private_text(text: str, boundary: list[str]) -> list[str]:
    """Every match of a `[land].boundary` pattern or a task id, sha or date in `text`."""
    return [m.group(0) for pat in (*boundary, *_PRIVATE) for m in re.finditer(pat, text)]


def _part(agents: Path, rel: str) -> str:
    f = agents / rel
    if not f.is_file():
        raise ProfileError(f"no prompt file {rel} in {agents}: a question for a person, not a fallback")
    return f.read_text().rstrip() + "\n"


def role_bound(agents: Path, role: str) -> int:
    """The role's `diff_bound:` (changed lines, generated files excluded); a role file without one is a ProfileError."""
    from fichero_builder import small_worker
    bound = small_worker.diff_bound(_part(agents, f"roles/{role}.md"))
    if bound is None:
        raise ProfileError(f"roles/{role}.md has no `diff_bound: N` line: a role with no bound does not start")
    return bound


NO_INDEX = ("- This session has no code index. Find code with `git grep -n '<name>'`, use the brief's `## Likely code` and `## Where to start` outlines,\n"
            "  and read only the file you edit. Say in your DONE message that you grepped.\n")


def no_index(common: str, docs: bool = False) -> str:
    """The common prompt for a worker without the code index: its index bullets become NO_INDEX (the jdocmunch bullet kept when `docs`);
    the later search hint names git grep."""
    s, d = common.index("- Code: jcodemunch."), common.index("- Docs: jdocmunch")
    e = common.index("\n", common.index("- Without an index,")) + 1
    return (common[:s] + NO_INDEX + (common[d:common.index("\n", d) + 1] if docs else "") + common[e:]).replace("(jcodemunch\nsearch_symbols, find_similar_symbols, search_text)", "(git grep)")


PATHS = "## Where you may read and write"


def assemble(root, *, worktree, scratch, harness: str, model: str, role: str | None = None, stack: str | None = None,
             project: str | None = None, agents_dir: Path | None = None, servers: list[str] | None = None) -> str:
    agents = Path(agents_dir) if agents_dir else AGENTS
    toml = Path(root) / "harness.toml"
    cfg = tomllib.loads(toml.read_text()) if toml.is_file() else {}
    policy = "\n".join(f"  - `{r['re']}`: {r['reason']}" for r in cfg.get("policy", {}).get("rules", []))
    common = (_part(agents, "common/common.md").replace("{{WORKTREE}}", str(worktree)).replace("{{SCRATCH}}", str(scratch))
              .replace("{{POLICY}}", policy).replace("{{TRAILER}}", trailer(model, harness, root)))
    if not project and len(known := sorted(d.name for d in (agents / "projects").glob("*") if (d / "project.md").is_file())) == 1:
        project = known[0]  # the one project profile shipped is every worker's (a new [brief] key would be refused by a loop that has not updated)
    rels = (role and f"roles/{role}.md", stack and f"stacks/{stack}.md", project and f"projects/{project}/project.md")
    if role:
        role_bound(agents, role)
    tail = ""  # the closing section names the worktree and scratch paths: it goes last so all text before it is the same for every worktree
    if (k := common.find(PATHS)) >= 0:
        common, tail = common[:k], common[k:]
    parts = [common, *[_part(agents, rel) for rel in rels if rel]]
    if servers is not None and "jcodemunch" not in servers:  # #8219: never tell a worker to use tools it was not given
        parts[0] = no_index(parts[0], "jdocmunch" in servers)
    if servers is not None:
        parts.append(f"MCP servers you have: {', '.join(servers) or 'none'}.\n")
    return "\n".join(parts + [tail] if tail else parts)
