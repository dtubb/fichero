"""The plan is GitHub's (#8554, `dev-workflows.tool.github-walk`): the open milestones in their `Build order: N of M` rank, each
with the spec its description names first (`docs/contributor_manual/specs/...`, or a legacy `docs/contributor/specs/...` path
read as the one spec file of that name). A milestone with no rank or no spec it can find is reported (one `plan` row), never
guessed. Each walk is kept in the state folder; with no network the last one is used and says so."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from fichero_builder import journal, work_store

RANK = re.compile(r"^\s*Build order:\s*(\d+)\s+of\s+\d+")
SPEC_PATH = re.compile(r"docs/contributor(?:_manual)?/specs/[\w./-]*[\w/]")
SPECS = "docs/contributor_manual/specs/"
CACHE = "github-walk.json"


class Refused(RuntimeError):
    pass


def spec_of(root, description: str) -> tuple[str, str]:
    """(the spec path from the repo root, '') or ('', why not)."""
    m = SPEC_PATH.search(description or "")
    if not m or not (m.group(0).endswith(".md") or m.group(0).endswith("/")):
        return "", "its description names no spec path"
    path = m.group(0)
    if not path.startswith(SPECS):  # legacy docs/contributor/specs/X: the one spec of that name now
        name = Path(path.rstrip("/")).name
        hits = sorted(p for p in (Path(root) / SPECS).rglob(name) if p.is_dir() == path.endswith("/"))
        if len(hits) != 1:
            return "", f"its legacy spec {path} is {len(hits)} files of that name under {SPECS}"
        path = hits[0].relative_to(root).as_posix() + ("/" if path.endswith("/") else "")
    if not (Path(root) / path).exists():
        return "", f"its spec {path} is not in the repo"
    return path, ""


def walk(root, store=None) -> dict:
    """{"order": [{number, title, rank, spec}] by rank, "unplaced": [(title, why)], "cached": '' or why the last walk is used}."""
    cache = journal.STATE / CACHE
    try:
        rows = (store or work_store.open_store("github", cwd=str(root))).open_milestones()
    except work_store.StoreError as e:
        if not cache.is_file():
            raise Refused(f"GitHub cannot be read ({e}) and there is no earlier walk") from None
        kept = json.loads(cache.read_text())
        return {**kept, "cached": f"GitHub cannot be read ({e}): the walk of {kept['at']} is used"}
    order, unplaced = [], []
    for m in rows:
        rank = RANK.match(m.get("description") or "")
        spec, why = spec_of(root, m.get("description") or "") if rank else ("", "its description has no `Build order: N of M`")
        if why:
            unplaced.append((m["title"], why))
            journal.append("plan", milestone=m["title"], state="unplaced", detail=why)
        else:
            order.append({"number": m["number"], "title": m["title"], "rank": int(rank.group(1)), "spec": spec})
    order.sort(key=lambda m: (m["rank"], m["number"]))
    walked = {"order": order, "unplaced": unplaced, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(walked))
    return {**walked, "cached": ""}
