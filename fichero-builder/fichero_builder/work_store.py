"""builder-console.work-store.host-agnostic: milestones, issues, comments and labels through one interface, `WorkStore`.
Three implementations: GitHub (public), GitHub with a token and repo (private), and `FicheroStore`, a SQLite file inside Fichero."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import tomllib
from pathlib import Path
from typing import Callable, Protocol, runtime_checkable

from fichero_builder import closure


class StoreError(RuntimeError):
    pass


@runtime_checkable
class WorkStore(Protocol):
    def milestones(self) -> list[dict]: ...
    def issues(self, milestone: str) -> list[dict]: ...
    def milestone_of(self, issue: int) -> str: ...
    def comment(self, issue: int, text: str) -> None: ...
    def label(self, issue: int, add: list[str] = ..., remove: list[str] = ...) -> None: ...
    def close(self, issue: int, residue: str) -> None: ...
    def create(self, milestone: str, title: str, body: str, labels: list[str]) -> int: ...


def _gh(gh: str = "gh", cwd=None, env: dict | None = None) -> Callable[..., str]:
    def run(*args: str) -> str:
        try:
            r = subprocess.run([gh, *args], capture_output=True, text=True, timeout=120, cwd=cwd,
                               env={**os.environ, **env} if env else None)
        except (subprocess.TimeoutExpired, OSError) as e:
            raise StoreError(f"gh {' '.join(args[:2])}: {e}") from None
        if r.returncode:
            raise StoreError(f"gh {' '.join(args[:2])}: {r.stderr.strip()[-300:]}")
        return r.stdout
    return run


class GithubStore:
    def __init__(self, run: Callable[..., str] | None = None, gh: str = "gh", cwd=None, env: dict | None = None):
        self.run = run or _gh(gh, cwd, env)

    def milestones(self) -> list[dict]:
        rows = json.loads(self.run("api", "repos/{owner}/{repo}/milestones?state=all&per_page=100", "--paginate") or "[]")
        return [{"number": r["number"], "title": r["title"], "open": r["open_issues"], "closed": r["closed_issues"]} for r in rows]

    def issues(self, milestone: str) -> list[dict]:
        rows = json.loads(self.run("issue", "list", "--milestone", milestone, "--state", "open", "--limit", "200",
                                   "--json", "number,title,body,labels") or "[]")
        return [{**r, "labels": [x["name"] for x in r["labels"]]} for r in rows]

    def milestone_of(self, issue: int) -> str:
        """The title of the issue's milestone, '' when it has none."""
        return (json.loads(self.run("issue", "view", str(issue), "--json", "milestone") or "{}").get("milestone") or {}).get("title", "")

    def comment(self, issue: int, text: str) -> None:
        self.run("issue", "comment", str(issue), "--body", text)

    def label(self, issue: int, add: list[str] = (), remove: list[str] = ()) -> None:
        args = ["issue", "edit", str(issue)]
        for flag, names in (("--add-label", add), ("--remove-label", remove)):
            for n in names:
                args += [flag, n]
        self.run(*args)

    def close(self, issue: int, residue: str) -> None:
        labels = self.run("issue", "view", str(issue), "--json", "labels", "--jq", ".labels[].name").split()  # #8414: decided on the labels read now
        self.run(*closure.close_argv(issue, closure.decide(labels=labels, why="work store"), comment=residue))

    def create(self, milestone: str, title: str, body: str, labels: list[str]) -> int:
        args = ["issue", "create", "--milestone", milestone, "--title", title, "--body", body]
        for n in labels:
            args += ["--label", n]
        m = re.search(r"/issues/(\d+)", self.run(*args))
        if not m:
            raise StoreError("gh issue create printed no issue url")
        return int(m.group(1))


class FicheroStore:
    """The private store inside Fichero: items in one SQLite file, the same rows `GithubStore` answers."""

    def __init__(self, path):
        self.db = sqlite3.connect(str(path))
        self.db.execute("CREATE TABLE IF NOT EXISTS items (number INTEGER PRIMARY KEY AUTOINCREMENT, milestone TEXT, title TEXT,"
                        " body TEXT, labels TEXT, open INTEGER DEFAULT 1)")
        self.db.execute("CREATE TABLE IF NOT EXISTS comments (issue INTEGER, text TEXT)")
        self.db.commit()

    def milestones(self) -> list[dict]:
        rows = self.db.execute("SELECT milestone, SUM(open), SUM(1-open) FROM items GROUP BY milestone ORDER BY MIN(number)").fetchall()
        return [{"number": i, "title": t, "open": o, "closed": c} for i, (t, o, c) in enumerate(rows, 1)]

    def issues(self, milestone: str) -> list[dict]:
        rows = self.db.execute("SELECT number, title, body, labels FROM items WHERE milestone=? AND open=1 ORDER BY number", (milestone,))
        return [{"number": n, "title": t, "body": b, "labels": json.loads(lb)} for n, t, b, lb in rows]

    def milestone_of(self, issue: int) -> str:
        r = self.db.execute("SELECT milestone FROM items WHERE number=?", (issue,)).fetchone()
        return r[0] if r else ""

    def _labels(self, issue: int) -> list[str]:
        r = self.db.execute("SELECT labels FROM items WHERE number=?", (issue,)).fetchone()
        if not r:
            raise StoreError(f"no item #{issue}")
        return json.loads(r[0])

    def comment(self, issue: int, text: str) -> None:
        self._labels(issue)
        self.db.execute("INSERT INTO comments VALUES (?, ?)", (issue, text))
        self.db.commit()

    def label(self, issue: int, add: list[str] = (), remove: list[str] = ()) -> None:
        names = [n for n in self._labels(issue) if n not in remove] + [n for n in add if n not in self._labels(issue)]
        self.db.execute("UPDATE items SET labels=? WHERE number=?", (json.dumps(names), issue))
        self.db.commit()

    def close(self, issue: int, residue: str) -> None:
        closure.close_argv(issue, closure.decide(labels=self._labels(issue), why="work store"), comment=residue)  # #8414: a hold raises
        self.comment(issue, residue)
        self.db.execute("UPDATE items SET open=0 WHERE number=?", (issue,))
        self.db.commit()

    def create(self, milestone: str, title: str, body: str, labels: list[str]) -> int:
        cur = self.db.execute("INSERT INTO items (milestone, title, body, labels) VALUES (?, ?, ?, ?)", (milestone, title, body, json.dumps(labels)))
        self.db.commit()
        return cur.lastrowid


def private_env(repo: str, token: str) -> dict:
    return {"GH_REPO": repo, "GH_TOKEN": token}


def configured_name(root) -> str:
    """`[project].work_store` of the root's harness.toml; `github` when the file or the key is absent."""
    f = Path(root) / "harness.toml"
    return (tomllib.loads(f.read_text()).get("project", {}).get("work_store") if f.is_file() else None) or "github"


class LastCopyStore:
    """builder-console.work-store.host-agnostic: an unreachable store answers reads from its last copy and raises one alert
    per outage; a read with no copy yet raises. Writes are never answered from a copy: they raise, for the caller to surface."""

    def __init__(self, inner: WorkStore, alert: Callable[[str], None]):
        self.inner, self.alert, self.copies, self.down = inner, alert, {}, False

    def _read(self, key: tuple, fetch: Callable[[], object]):
        try:
            value = fetch()
        except StoreError as e:
            if not self.down:
                self.down = True
                self.alert(f"work store unreachable: {e}")
            if key not in self.copies:
                raise
            return self.copies[key]
        self.down = False
        self.copies[key] = value
        return value

    def milestones(self) -> list[dict]:
        return self._read(("milestones",), self.inner.milestones)

    def issues(self, milestone: str) -> list[dict]:
        return self._read(("issues", milestone), lambda: self.inner.issues(milestone))

    def milestone_of(self, issue: int) -> str:
        return self._read(("milestone_of", issue), lambda: self.inner.milestone_of(issue))

    def comment(self, issue: int, text: str) -> None:
        self.inner.comment(issue, text)

    def label(self, issue: int, add: list[str] = (), remove: list[str] = ()) -> None:
        self.inner.label(issue, add, remove)

    def close(self, issue: int, residue: str) -> None:
        self.inner.close(issue, residue)

    def create(self, milestone: str, title: str, body: str, labels: list[str]) -> int:
        return self.inner.create(milestone, title, body, labels)


def open_store(name: str, **kw) -> WorkStore:
    """`[project].work_store`: `github`, `github-private` (needs `repo` and `token`) or `fichero` (needs `path`)."""
    if name == "github":
        return GithubStore(**kw)
    if name == "github-private":
        repo, token = kw.pop("repo", ""), kw.pop("token", "")
        if not (repo and token):
            raise StoreError("work store 'github-private' needs a repo and a token")
        return GithubStore(env=private_env(repo, token), **kw)
    if name == "fichero":
        if "path" not in kw:
            raise StoreError("work store 'fichero' needs a path")
        return FicheroStore(kw["path"])
    raise StoreError(f"work store {name!r} is unknown (github, github-private, fichero)")
