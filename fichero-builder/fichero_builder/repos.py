"""One Builder, more than one repo (#9352, Step 40.1 of building-fichero-locally).

`[repos.<name>]` of harness.toml names each repo the loop drives: `slug` (owner/name, what gh talks to; the default repo's is
[github].repo), `remote` (default "origin"), `base` (the integration branch; the default repo's is [land].branch, else
"integration") and `default = true` on exactly one. A lane names its repo
with a `repo` key; a lane with none belongs to the default repo. `feed_all` runs the wave feeder once per repo over that repo's
own lanes, milestones and issues, so one repo's step is never fed to another repo's lane.
"""
from __future__ import annotations

import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


class UnknownRepo(ValueError):
    pass


@dataclass(frozen=True)
class Repo:
    name: str
    slug: str
    remote: str = "origin"
    base: str = "integration"
    default: bool = False


def load(root: str | Path) -> dict[str, Repo]:
    """The `[repos.<name>]` tables of root's harness.toml. A table without a slug, or no single default, is a ValueError; no file or no table: {}."""
    f = Path(root) / "harness.toml"
    rules = tomllib.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    doc = rules.get("repos", {})
    table = {}
    for name, t in doc.items():
        if unknown := sorted(set(t) - {"slug", "remote", "base", "default"}):
            raise ValueError(f"[repos.{name}] has no key {', '.join(unknown)}")
        slug = t.get("slug") or (rules.get("github", {}).get("repo") if t.get("default") else "")  # the default repo is [github].repo on [land].branch
        if not slug:
            raise ValueError(f"[repos.{name}] needs a slug (owner/name)")
        base = t.get("base") or (rules.get("land", {}).get("branch", "integration") if t.get("default") else "integration")
        table[name] = Repo(name, slug, t.get("remote", "origin"), base, bool(t.get("default", False)))
    if table and sum(r.default for r in table.values()) != 1:
        raise ValueError("[repos] needs exactly one table with default = true")
    return table


def lane_repo(table: dict[str, Repo], lane: dict) -> Repo:
    """The repo a lane works in: the one it names, else the default. A name not in the table is refused naming it."""
    name = lane.get("repo")
    if not name:
        if not table:
            raise UnknownRepo("harness.toml has no [repos] table, so no lane has a repo")
        return next(r for r in table.values() if r.default)
    if name not in table:
        raise UnknownRepo(f"lane {lane.get('id', '?')} names the repo {name!r}, which harness.toml has no [repos.{name}] table for")
    return table[name]


def base_ref(repo: Repo) -> str:
    """The ref a repo's worktrees rebase onto and its train lands on."""
    return f"{repo.remote}/{repo.base}"


class _View:
    """The queue as one repo sees it: its lanes only, and a lane added through it is tagged with the repo."""

    def __init__(self, queue: object, table: dict[str, Repo], repo: Repo):
        self._q, self._table, self._repo = queue, table, repo

    def load(self) -> list[dict]:
        return [x for x in self._q.load() if lane_repo(self._table, x) == self._repo]

    def add(self, lane_id: str, worktree: str, step: str, brief: str, issues: list[int], **kw) -> str:
        return self._q.add(lane_id, worktree, step, brief, issues, repo=self._repo.name, **kw)

    def landed(self, *a, **kw) -> str:
        return self._q.landed(*a, **kw)

    def reorder(self, *a, **kw) -> str:
        return self._q.reorder(*a, **kw)


def view(queue: object, table: dict[str, Repo], name: str) -> _View:
    return _View(queue, table, table[name])


def feed_all(root: str | Path, queue: object, make_client: Callable | None = None, fetch_for: Callable | None = None, cluster: Callable | None = None) -> dict:
    """One feed round per repo of the table: its client (`make_client(slug)`), its lanes, its milestones. {repo name: run_feed's result}."""
    import functools

    from fichero_builder import brief_tool, waves

    make_client = make_client or (lambda slug: waves.GhClient(repo=slug))
    fetch_for = fetch_for or (lambda slug: functools.partial(brief_tool.fetch_issue, repo=slug))
    table = load(root)
    if not table:  # a harness.toml with no [repos]: the one repo the checkout is in
        return {"": waves.run_feed(root, waves.GhClient(), queue)}
    return {name: waves.run_feed(root, make_client(r.slug), view(queue, table, name), fetch=fetch_for(r.slug), cluster=cluster, branch=r.base) for name, r in table.items()}
