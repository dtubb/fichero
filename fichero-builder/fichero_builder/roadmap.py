"""The roadmap as data (master plan 2026-11-28, section 10, steps 2 and 3): `roadmap.yaml` beside build-order.md names the phases,
each with its milestones, lanes and exit; `questions.yaml` holds the owner's open questions. PyYAML is imported lazily (an
optional dependency, like duckdb for the history): with no PyYAML every reader here raises Missing, which callers turn into one
refusal row, never a traceback."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROADMAP = Path("docs/contributor_manual/specs/roadmap.yaml")
QUESTIONS = Path("docs/contributor_manual/roadmap/questions.yaml")


class Missing(RuntimeError):
    """The roadmap cannot be read (no PyYAML, no file, or not YAML)."""


def _yaml(p: Path):
    try:
        import yaml
    except ImportError as e:
        raise Missing("PyYAML is not installed (pip install 'fichero-builder[roadmap]')") from e
    try:
        return yaml.safe_load(p.read_text())
    except (OSError, yaml.YAMLError) as e:
        raise Missing(f"{p} cannot be read: {e}"[:300]) from e


def load(root) -> dict:
    d = _yaml(Path(root) / ROADMAP)
    if not isinstance(d, dict) or not isinstance(d.get("phases"), list):
        raise Missing(f"{ROADMAP} has no `phases:` list")
    return d


def groups(d: dict) -> dict[str, set[str]]:
    """{phase id: its milestones}, for the ETA (eta.estimate's groups)."""
    return {p["id"]: set(p.get("milestones") or ()) for p in d["phases"]}


def build_order(root) -> tuple[list[str], list[str]]:
    """build-order.md's milestones: (In order, Parked)."""
    from fichero_builder import triage
    t = (Path(root) / triage.BUILD_ORDER).read_text()
    head, _, parked = t.partition("\n## Parked")
    ino = head.partition("\n## In order")[2]
    return list(dict.fromkeys(re.findall(r"^\d+\.\s+`([^`]+)`", ino, re.M))), list(dict.fromkeys(re.findall(r"`([^`]+)`", parked)))


def github_milestones(root, gh: str = "gh") -> set[str] | None:
    """Every milestone title on GitHub; None when gh cannot answer (the check then says so, and judges the rest)."""
    r = subprocess.run([gh, "api", "repos/{owner}/{repo}/milestones?state=all&per_page=100", "--paginate", "--jq", ".[].title"],
                       capture_output=True, text=True, timeout=120, cwd=str(root))
    return set(r.stdout.splitlines()) if r.returncode == 0 else None


def check(d: dict, in_order: list[str], parked: list[str], on_github: set[str] | None) -> tuple[list[str], list[str]]:
    """(refusals, notes). Refused: a phase with no id or no exit, a phase id twice, an In order milestone in no phase or in two, a
    phase's milestone not in build-order.md or not on GitHub, and a phase that lists two In order milestones the other way round
    from build-order.md (the only milestone order). Noted: each phase's `planned:` milestones, and a GitHub that did not answer."""
    bad, notes, seen = [], [], {}
    ids = [p.get("id") for p in d["phases"]]
    bad += [f"phase id {i!r} is used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for p in d["phases"]:
        pid = p.get("id") or "?"
        if not p.get("id"):
            bad.append("a phase has no id")
        if not str(p.get("exit") or "").strip():
            bad.append(f"phase {pid} has no exit")
        for m in p.get("milestones") or ():
            seen.setdefault(m, []).append(pid)
            if m not in in_order and m not in parked:
                bad.append(f"phase {pid}: milestone {m!r} is not in build-order.md")
            if on_github is not None and m not in on_github:
                bad.append(f"phase {pid}: milestone {m!r} is not on GitHub")
        rank = [in_order.index(m) for m in p.get("milestones") or () if m in in_order]
        bad += [f"phase {pid} lists {in_order[b]!r} after {in_order[a]!r}: build-order.md puts it before" for a, b in zip(rank, rank[1:]) if b < a]
        notes += [f"phase {pid} plans {m!r}, not yet a milestone in build-order.md" + ("" if on_github is None or m in on_github else " or on GitHub")
                  for m in p.get("planned") or ()]
    bad += [f"milestone {m!r} is in {len(ps)} phases: {', '.join(ps)}" for m, ps in seen.items() if len(ps) > 1]
    bad += [f"milestone {m!r} (build-order.md, In order) is in no phase" for m in in_order if m not in seen]
    if on_github is None:
        notes.append("GitHub did not answer: the milestones were not checked against it")
    return bad, notes


def current(d: dict, open_of) -> dict | None:
    """The current phase: the first one, not `beside`, whose milestones have open issues (`open_of(milestone)` -> count)."""
    return next((p for p in d["phases"] if not p.get("beside") and any((open_of(m) or 0) > 0 for m in p.get("milestones") or ())), None)


def open_counts(root, gh: str = "gh") -> dict[str, int] | None:
    """Each milestone's open issues on GitHub (one call); None when gh cannot answer."""
    r = subprocess.run([gh, "api", "repos/{owner}/{repo}/milestones?state=all&per_page=100", "--paginate", "--jq", ".[] | [.title, .open_issues] | @tsv"],
                       capture_output=True, text=True, timeout=120, cwd=str(root))
    if r.returncode != 0:
        return None
    return {t: int(n) for t, _, n in (ln.rpartition("\t") for ln in r.stdout.splitlines()) if n.isdigit()}


def questions(root, unanswered_only: bool = True) -> list[dict]:
    d = _yaml(Path(root) / QUESTIONS)
    qs = (d or {}).get("questions") or []
    return [q for q in qs if not unanswered_only or q.get("answer") in (None, "")]


def main(a) -> int:
    from fichero_builder import journal
    try:
        if a.what == "questions":
            qs = questions(a.root, unanswered_only=not a.all)
            if a.json:
                print(json.dumps(qs, indent=1, ensure_ascii=False))
            else:
                for q in qs:
                    print(f"{q.get('id')}. [{q.get('group', '')}] {q.get('question')}\n   recommended: {q.get('recommended', '')}  ({q.get('milestone', '')})")
                print(f"{len(qs)} {'question(s)' if a.all else 'unanswered'}")
            return 0
        d = load(a.root)
        ino, parked = build_order(a.root)
        bad, notes = check(d, ino, parked, github_milestones(a.root, a.gh))
    except Missing as e:
        journal.append("roadmap", verb=a.what, ok=False, detail=str(e))
        print(f"REFUSED: {e}")
        return 2
    for n in notes:
        print(f"note: {n}")
    for b in bad:
        print(f"REFUSED: {b}")
    print("roadmap: OK" if not bad else f"roadmap: {len(bad)} problem(s)")
    return 0 if not bad else 1
