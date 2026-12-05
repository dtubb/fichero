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


def breaks(d: dict, in_order: list[str], parked: list[str], on_github: set[str] | None) -> dict[str, list]:
    """What is wrong with the roadmap, once: {"no-phase": [milestone], "not-on-github": [(phase, milestone)], "planned": [(phase, milestone)],
    "other": [refusal text]}. `check` words them as refusals and notes, `gaps` counts them."""
    other, seen, not_gh, planned = [], {}, [], []
    ids = [p.get("id") for p in d["phases"]]
    other += [f"phase id {i!r} is used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for p in d["phases"]:
        pid = p.get("id") or "?"
        if not p.get("id"):
            other.append("a phase has no id")
        if not str(p.get("exit") or "").strip():
            other.append(f"phase {pid} has no exit")
        for m in p.get("milestones") or ():
            seen.setdefault(m, []).append(pid)
            if m not in in_order and m not in parked:
                other.append(f"phase {pid}: milestone {m!r} is not in build-order.md")
            if on_github is not None and m not in on_github:
                not_gh.append((pid, m))
        rank = [in_order.index(m) for m in p.get("milestones") or () if m in in_order]
        other += [f"phase {pid} lists {in_order[b]!r} after {in_order[a]!r}: build-order.md puts it before" for a, b in zip(rank, rank[1:]) if b < a]
        planned += [(pid, m) for m in p.get("planned") or ()]
    other += [f"milestone {m!r} is in {len(ps)} phases: {', '.join(ps)}" for m, ps in seen.items() if len(ps) > 1]
    return {"no-phase": [m for m in in_order if m not in seen], "not-on-github": not_gh, "planned": planned, "other": other}


def check(d: dict, in_order: list[str], parked: list[str], on_github: set[str] | None) -> tuple[list[str], list[str]]:
    """(refusals, notes). Refused: a phase with no id or no exit, a phase id twice, an In order milestone in no phase or in two, a
    phase's milestone not in build-order.md or not on GitHub, and a phase that lists two In order milestones the other way round
    from build-order.md (the only milestone order). Noted: each phase's `planned:` milestones, and a GitHub that did not answer."""
    br = breaks(d, in_order, parked, on_github)
    bad = br["other"] + [f"phase {pid}: milestone {m!r} is not on GitHub" for pid, m in br["not-on-github"]]
    bad += [f"milestone {m!r} (build-order.md, In order) is in no phase" for m in br["no-phase"]]
    notes = [f"phase {pid} plans {m!r}, not yet a milestone in build-order.md" + ("" if on_github is None or m in on_github else " or on GitHub")
             for pid, m in br["planned"]]
    if on_github is None:
        notes.append("GitHub did not answer: the milestones were not checked against it")
    return bad, notes


CODE_AREAS = Path("docs/contributor_manual/specs/code-areas.yaml")
KINDS = ("code-area-no-spec", "code-area-unmapped", "spec-no-milestone", "milestone-no-phase", "milestone-not-on-github", "milestone-planned-only", "issue-no-milestone",
         "issue-no-behaviour", "behaviour-no-issue", "phase-milestone-no-lane")
_ALSO = re.compile(r"\bAlso:\s*([^—\n]+)")


def open_issues(root, gh: str = "gh") -> list[dict] | None:
    """Every open issue: {number, title, body, milestone (title or ''), labels}; None when gh cannot answer."""
    from fichero_builder import issue_reconcile
    try:
        return issue_reconcile.issue_rows("open", "number,title,body,milestone,labels", 10000, gh=gh, cwd=root)
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return None


def code_area_gaps(root) -> dict[str, list[str]]:
    """Code with no spec (code-areas.yaml maps each code area to the specs that own it): {"code-area-no-spec": areas whose `specs:` is
    empty or names a file that is gone, "code-area-unmapped": a directory under a `roots:` entry that no area names}. An absent file
    is one unmapped row, so the gap shows instead of vanishing."""
    from fichero_builder import triage
    f = Path(root) / CODE_AREAS
    if not f.is_file():
        return {"code-area-no-spec": [], "code-area-unmapped": [f"{CODE_AREAS} is missing"]}
    d = _yaml(f) or {}
    areas = d.get("areas") or []
    nospec = [f"{a['id']} ({a['path']})" + ("" if not a.get("specs") else " names a missing spec")
              for a in areas if not a.get("specs") or not all((Path(root) / triage.SPECS / s).is_file() for s in a["specs"])]
    named = {str(a.get("path")) for a in areas}
    unmapped = [str(r / x.name) for r in map(Path, d.get("roots") or ()) if (Path(root) / r).is_dir()
                for x in sorted((Path(root) / r).iterdir()) if x.is_dir() and not x.name.startswith(("_", ".")) and str(r / x.name) not in named]
    return {"code-area-no-spec": nospec, "code-area-unmapped": unmapped}


def area_issue_titles(root) -> list[str]:
    """The `Spec: <area>` issue titles for every area with no spec (intake files them in the milestone of the area's owner)."""
    return [f"Spec: {r.split(' (')[0]}" for r in code_area_gaps(root)["code-area-no-spec"]]


def placed_specs(root) -> set[str]:
    """Spec paths (under specs/) that build-order.md's In order lines name, as `Spec:` or `Also:`."""
    from fichero_builder import triage
    text = (Path(root) / triage.BUILD_ORDER).read_text()
    ordered = text.split("## In order", 1)[1].split("\n## ", 1)[0] if "## In order" in text else ""
    out = {s for _, s in triage.build_order(root)[0] if s}
    for m in _ALSO.finditer(ordered):
        out |= {x.strip().strip("`") for x in m.group(1).split(",") if x.strip()}
    return out


def gaps(root, d: dict, in_order: list[str], parked: list[str], on_github: set[str] | None, issues: list[dict] | None,
         lanes: list[dict] | None) -> dict[str, list[str]]:
    """The strict check (the chain roadmap phase -> milestone -> spec -> behaviour -> issue -> lane): {kind: rows} for every kind in
    KINDS, each row one break. It only reports; a kind it cannot judge (no GitHub, no queue) has no rows, and main names it as
    unjudged. Open issues of an ops bucket (`Bugs - *`, `Lint - *`, ...) owe no spec behaviour."""
    from fichero_builder import issue_reconcile, triage
    out: dict[str, list[str]] = {k: [] for k in KINDS}
    names = set(in_order) | set(parked)
    placed = placed_specs(root)
    specs = [(str(sp.relative_to(Path(root) / triage.SPECS)), sp.read_text()) for sp in triage.spec_files(root)]
    bullets = [b for rel, text in specs for b in issue_reconcile.parse_bullets(rel, text)]
    out["spec-no-milestone"] = [f"{p['spec']}: {p['problem']}" for p in issue_reconcile.spec_milestone_problems(
        [(rel, t) for rel, t in specs if rel not in placed], lambda path, n: "" if triage.matches(n, names) else f"milestone {n!r} is not in build-order.md")]
    out.update(code_area_gaps(root))
    br = breaks(d, in_order, parked, on_github)
    out["milestone-no-phase"] = [f"{m} (build-order.md, In order)" for m in br["no-phase"]]
    out["milestone-not-on-github"] = [f"{m} (phase {pid})" for pid, m in br["not-on-github"]]
    out["milestone-planned-only"] = [f"{m} (phase {pid}) is planned, not yet a milestone" for pid, m in br["planned"]]
    if issues is not None:
        opened: dict[str, int] = {}
        for i in issues:
            opened[i["milestone"]] = opened.get(i["milestone"], 0) + 1
            if not i["milestone"]:
                out["issue-no-milestone"].append(f"#{i['number']}")
        by_n = {i["number"]: i for i in issues}
        out["issue-no-behaviour"] = [f"#{n} ({by_n[n]['milestone']})" for n in issue_reconcile.issues_without_spec_link(specs, bullets, by_n)
                                     if by_n[n]["milestone"] and not triage.is_ops(by_n[n]["milestone"])]
        out["behaviour-no-issue"] = [f"{r['spec']}: {r['id']} [{r['tag']}] names no open issue"
                                     for r in issue_reconcile.nonok_without_open_issue(bullets, by_n)]
        cur = current(d, opened.get)
        if cur is not None and lanes is not None:
            from fichero_builder import queue
            have = {x["id"] for x in lanes} | {x.get("milestone") for x in lanes} | set(cur.get("lane_ids") or ())
            out["phase-milestone-no-lane"] = [f"{m} (phase {cur['id']})" for m in cur.get("milestones") or ()
                                              if m not in have and queue.slug(m) not in have]
    return out


def report(g: dict[str, list[str]], unjudged: list[str]) -> dict:
    """What the console shows: a number per kind, the rows behind them, and the kinds nobody could judge."""
    return {"counts": {k: len(v) for k, v in g.items()}, "rows": g, "unjudged": unjudged}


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
        if a.what == "areas":
            for ttl in area_issue_titles(a.root):
                print(ttl)
            return 0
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
        on_gh = github_milestones(a.root, a.gh)
        bad, notes = check(d, ino, parked, on_gh)
        from fichero_builder import queue
        issues = open_issues(a.root, a.gh)
        lanes = queue.load() if (journal.STATE / "queue.json").is_file() else None
        unjudged = [n for n, v in (("github milestones", on_gh), ("open issues", issues), ("queue lanes", lanes)) if v is None]
        rep = report(gaps(a.root, d, ino, parked, on_gh, issues, lanes), unjudged)
        journal.append("roadmap", verb="gaps", ok=True, counts=rep["counts"], unjudged=unjudged)
    except Missing as e:
        journal.append("roadmap", verb=a.what, ok=False, detail=str(e))
        print(f"REFUSED: {e}")
        return 2
    if a.json:
        print(json.dumps({**rep, "refused": bad, "notes": notes}, indent=1, ensure_ascii=False))
        return 0 if not bad else 1
    for n in notes:
        print(f"note: {n}")
    for k, n in rep["counts"].items():
        print(f"gap {k}: {n}")
    for u in unjudged:
        print(f"note: could not read {u}: the gaps that need it were not counted")
    for b in bad:
        print(f"REFUSED: {b}")
    print("roadmap: OK" if not bad else f"roadmap: {len(bad)} problem(s)")
    return 0 if not bad else 1
