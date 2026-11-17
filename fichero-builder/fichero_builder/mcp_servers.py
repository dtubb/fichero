"""The worker's MCP servers (agent-profiles.mcp.required, #6624): the two index servers are required, the rest is the
intersection of what role x stack ask and what the project provides.

Prompt files carry a `tools:` line (comma list) or a `tools:` line followed by `- item` lines. Role and stack items are
`kind:name`; a stack item replaces the role's items of the same kind. A project item is `name=command`, a server the project provides.
"""
from __future__ import annotations

import json
import shlex
import subprocess
from pathlib import Path

from fichero_builder import adapters, codemap, journal, profiles

REQUIRED = ("jcodemunch", "jdocmunch")


class McpRefused(adapters.AdapterRefused):
    pass


def tools_list(text: str) -> list[str]:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("tools:"):
            inline = [x.strip() for x in line[6:].split(",") if x.strip()]
            block = []
            for nxt in lines[i + 1:]:
                if not nxt.strip().startswith("- "):
                    break
                block.append(nxt.strip()[2:].strip())
            return inline + block
    return []


def _items(agents: Path, rel: str | None) -> list[str]:
    return tools_list(profiles._part(agents, rel)) if rel else []


def wanted(role=None, stack=None, project=None, agents_dir=None) -> tuple[list[str], dict[str, str]]:
    """(`kind:name` asked by role x stack, {name: command} the project provides)."""
    agents = Path(agents_dir) if agents_dir else profiles.AGENTS
    asked = {i.split(":", 1)[0]: [] for i in _items(agents, role and f"roles/{role}.md")}
    for i in _items(agents, role and f"roles/{role}.md"):
        asked[i.split(":", 1)[0]].append(i)
    stack_items = _items(agents, stack and f"stacks/{stack}.md")
    for kind in {i.split(":", 1)[0] for i in stack_items}:
        asked[kind] = [i for i in stack_items if i.split(":", 1)[0] == kind]
    provided = dict(i.split("=", 1) for i in _items(agents, project and f"projects/{project}/project.md"))
    return [i for items in asked.values() for i in items], provided


def doc_wrapper(root) -> str:
    t = codemap._jail_table(root)
    w = Path(t["workroot"]) / "bin" / "jdocmunch-mcp" if t.get("workroot") else None
    return str(w) if w and w.is_file() else ""


def servers(root, *, role=None, stack=None, project=None, agents_dir=None, row=None) -> dict:
    """The mcpServers table: the two required servers plus asked-and-provided ones. A required server with no command
    refuses; an asked server the project lacks is a journal row."""
    row = row or (lambda **f: journal.append("mcp", **f))
    out = {}
    for name, cmd in (("jcodemunch", codemap.wrapper(root)), ("jdocmunch", doc_wrapper(root))):
        if not cmd:
            raise McpRefused(f"{name} has no command the worker user can run: a lane never starts without the index")
        out[name] = {"type": "stdio", "command": cmd, "args": [], "env": {}}
    asked, provided = wanted(role, stack, project, agents_dir)
    for item in asked:
        name = item.split(":", 1)[1]
        if name not in provided:
            row(missing=name, role=role, stack=stack, project=project, why="asked by role or stack, not provided by the project")
            continue
        cmd, *args = shlex.split(provided[name])
        out[name] = {"type": "stdio", "command": cmd, "args": args, "env": {}}
    return out


def build_index(servers_table: dict, worktree, run=subprocess.run) -> None:
    """As the worker user, before the first prompt: index the worktree with each required server; a failure refuses the lane."""
    for name in REQUIRED:
        cmd = servers_table[name]["command"]
        sub = "index" if name == "jcodemunch" else "index-local"
        r = run([cmd, sub, str(worktree)], capture_output=True, text=True)
        if r.returncode != 0:
            raise McpRefused(f"{name} index of {worktree} failed ({r.returncode}): {(r.stderr or r.stdout).strip()[-200:]}")


def write(scratch, table: dict) -> None:
    (Path(scratch) / "mcp.json").write_text(json.dumps({"mcpServers": table}))


def prompt_line(table: dict) -> str:
    return "\nMCP servers you have: " + ", ".join(sorted(table)) + ".\n"
