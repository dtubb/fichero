"""`builder github-sync [--apply]` (local.github-sync.*, owner 2026-12-01: milestones, code scanning and Dependabot kept in step with
the plan, deterministically). A dry run by default; the loop runs it hourly with --apply, with the manager's gh (workers hold none).
1. Milestones follow the plan: build-order.md's "In order" list and roadmap.yaml are the one source. Each milestone's description
   starts with `Tier N · step M` (N the roadmap phase, M the place in the order) and its due date is today plus the open issues
   of it and every milestone before it, divided by the landing rate (landed rows of the last 7 days, journal). No landings in
   7 days: no due dates are touched, and the run says so. A milestone in the plan and not on GitHub is created; one on GitHub and
   not in the plan is listed, never closed. `scripts/check_milestones_match_plan.py` compares the plan with a cached export
   (`milestones-export.json`, written by --apply) so the ladder runs offline.
2. Code scanning: the open alerts become issues in the `security` milestone, one per batch of 3 to 5 alerts of one rule (a rule with
   fewer open alerts gets one batch of that size), labels `security` + the rule; never one issue per alert. An alert stays in the
   batch it was put in; an issue whose alerts are all closed is closed.
   The extraction-error issues: one per CodeQL category whose newest analysis reports an error or warning (marker `sync-extraction`), closed
   when it reports none. With `security_lane` set, the oldest open batch with no `sec-<issue>` step becomes that lane's next step whenever
   the lane has nothing left to run, so alerts are solved continuously.
3. Dependabot: a major bump (not a GitHub Actions one) becomes one issue (marker `sync-dep-pr`) with what the release notes say; held for
   the manager. Minor and patch groups are `builder deps`'s (it holds a major, never queues it).
4. Each pass writes one `github-sync` journal row: the console and MCP `now` show the next milestone and its due date, the open security batches
   and the Dependabot PRs waiting. Config: harness.toml [github_sync]; absent or `enabled = false` leaves the loop's job off."""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import subprocess
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path

from fichero_builder import deps, journal, roadmap

EXPORT = Path("docs/contributor_manual/roadmap/milestones-export.json")
ORDER_LINE = re.compile(r"\ATier (\d+) · step (\d+)[ \t]*(?:\n\n?|\Z)")
BATCH_MARK = re.compile(r"<!-- sync-alerts: ([\d,]+) -->")
EXTRACT_MARK = re.compile(r"<!-- sync-extraction: (.+?) -->")
DEP_MARK = "<!-- sync-dep-pr: {n} -->"
WINDOW_DAYS = 7
MS_API = "repos/{owner}/{repo}/milestones"
JSON_FIELDS = "number,title,description,due_on,state,open_issues"


@dataclass(frozen=True)
class Cfg:
    enabled: bool = False
    every_s: int = 3600
    security_milestone: str = "security"
    batch_min: int = 3
    batch_max: int = 5
    security_lane: str = ""  # the standing lane that takes the oldest open batch when idle ('' = none)
    security_worktree: str = ""


def load(root) -> Cfg:
    f = Path(root) / "harness.toml"
    d = (tomllib.loads(f.read_text()) if f.is_file() else {}).get("github_sync", {})
    lane = str(d.get("security_lane", ""))
    root_cfg = tomllib.loads(f.read_text()) if f.is_file() else {}
    workroot = root_cfg.get("jail", {}).get("workroot")
    tree = str(d.get("security_worktree") or (f"{workroot}/wt-{lane}" if lane and workroot else ""))
    c = Cfg(bool(d.get("enabled", False)), int(d.get("every_s", 3600)), str(d.get("security_milestone", "security")),
            int(d.get("batch_min", 3)), int(d.get("batch_max", 5)), lane, tree)
    if lane and not tree:
        raise ValueError("harness.toml [github_sync]: security_lane needs security_worktree or [jail].workroot")
    if not 1 <= c.batch_min <= c.batch_max:
        raise ValueError(f"harness.toml [github_sync]: batch_min {c.batch_min} and batch_max {c.batch_max} must satisfy 1 <= min <= max")
    return c


# ---- 1. milestones -----------------------------------------------------------------------------------------------------------

def order_lines(phases: list[dict], in_order: list[str]) -> dict[str, str]:
    """{milestone: "Tier N · step M"}: N the phase's place in roadmap.yaml, M the place in build-order.md's In order list.
    An In order milestone in no phase is an error (`builder roadmap check` refuses it too)."""
    tier = {m: i for i, p in enumerate(phases, 1) for m in p.get("milestones") or ()}
    missing = [m for m in in_order if m not in tier]
    if missing:
        raise ValueError(f"In order milestone(s) in no roadmap phase: {', '.join(missing)}")
    return {m: f"Tier {tier[m]} · step {i}" for i, m in enumerate(in_order, 1)}


def with_order_line(description: str, line: str) -> str:
    rest = ORDER_LINE.sub("", description or "", count=1).strip()
    return f"{line}\n\n{rest}" if rest else line


def landing_rate(rows: list[dict], now: float) -> float:
    """Steps landed a day over the last WINDOW_DAYS: `landed` rows with step `done` and ok."""
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now - WINDOW_DAYS * 86400))
    n = sum(1 for r in rows if r.get("event") == "landed" and r.get("step") == "done" and r.get("ok") and str(r.get("ts", "")) >= since)
    return n / WINDOW_DAYS


def plan_milestones(lines: dict[str, str], existing: dict[str, dict], rate: float, today: dt.date) -> list[dict]:
    """One row per In order milestone, in order: {title, action: create|update|keep|closed, description, due (iso date or None), number}.
    The due date is today plus the open issues of this milestone and every one before it over `rate` (None when rate is 0)."""
    out, cum = [], 0
    for title, line in lines.items():
        e = existing.get(title)
        if e is not None and e.get("state") == "closed":
            out.append({"title": title, "action": "closed", "description": e.get("description") or "", "due": None, "number": e["number"]})
            continue
        cum += (e or {}).get("open_issues", 0)
        due = (today + dt.timedelta(days=math.ceil(cum / rate))).isoformat() if rate > 0 else None
        desc = with_order_line((e or {}).get("description") or "", line)
        if e is None:
            action = "create"
        else:
            old_due = (e.get("due_on") or "")[:10] or None
            action = "update" if desc != (e.get("description") or "") or (due is not None and due != old_due) else "keep"
        out.append({"title": title, "action": action, "description": desc, "due": due, "number": (e or {}).get("number")})
    return out


def check_export(lines: dict[str, str], export: list[dict]) -> list[str]:
    """Problems between the plan and a cached export: a plan milestone missing, or its description not starting with its order line."""
    have = {e["title"]: e for e in export}
    bad = []
    for title, line in lines.items():
        e = have.get(title)
        if e is None:
            bad.append(f"milestone {title!r} is in the plan ({line}) and not in the cached GitHub export")
        elif e.get("state") != "closed" and not (e.get("description") or "").startswith(line):
            first = (e.get("description") or "").splitlines()[:1]
            bad.append(f"milestone {title!r}: GitHub says {first[0] if first else 'no order line'!r}, the plan says {line!r}")
    return bad


def plan_lines(root) -> dict[str, str]:
    return order_lines(roadmap.load(root)["phases"], roadmap.build_order(root)[0])


# ---- 2. code scanning --------------------------------------------------------------------------------------------------------

def chunk(n: int, lo: int, hi: int) -> list[int]:
    """Sizes of the batches for n alerts of one rule: one batch up to `hi`, else ceil(n/hi) batches of nearly equal size (each at least lo
    when n >= lo)."""
    if n <= hi:
        return [n]
    k = math.ceil(n / hi)
    return [n // k + (1 if i < n % k else 0) for i in range(k)]


def plan_batches(alerts: list[dict], open_batches: list[dict], cfg: Cfg) -> dict:
    """{'new': [[alert, ...]] (one per new issue, one rule each), 'close': [issue number]}. `open_batches` are the open security issues
    with their alert numbers ({number, alerts: set}); an alert in one stays there, and an issue none of whose alerts is open closes."""
    live = {a["number"] for a in alerts}
    kept = set().union(*(b["alerts"] for b in open_batches)) if open_batches else set()
    close = sorted(b["number"] for b in open_batches if not b["alerts"] & live)
    covered = {n for b in open_batches if b["alerts"] & live for n in b["alerts"]}
    by_rule: dict[str, list[dict]] = {}
    for a in sorted(alerts, key=lambda a: (a["rule"], a["path"], a["line"] or 0, a["number"])):
        if a["number"] not in covered and a["number"] not in kept:
            by_rule.setdefault(a["rule"], []).append(a)
    new = []
    for rule in sorted(by_rule):
        group, i = by_rule[rule], 0
        for size in chunk(len(group), cfg.batch_min, cfg.batch_max):
            new.append(group[i:i + size])
            i += size
    return {"new": new, "close": close}


def batch_issue(batch: list[dict]) -> tuple[str, str, str]:
    """(title, body, rule) of one batch's issue."""
    rule = batch[0]["rule"]
    paths = sorted({a["path"] for a in batch})
    title = f"security: {rule} in {paths[0]}" + (f" (+{len(paths) - 1} more files)" if len(paths) > 1 else "") + f" [{len(batch)} alert{'s' * (len(batch) != 1)}, from #{min(a['number'] for a in batch)}]"
    rows = "\n".join(f"- alert #{a['number']}: {a['path']}" + (f":{a['line']}" if a.get("line") else "") for a in batch)
    return title, (f"Code-scanning alerts of rule `{rule}`:\n\n{rows}\n\n"
                   "`builder github-sync` closes this issue when none of these alerts is open. Fix them together, or dismiss one on GitHub with its reason.\n\n"
                   f"<!-- sync-alerts: {','.join(str(a['number']) for a in batch)} -->\n"), rule


def extraction_issue(category: str, text: str) -> tuple[str, str]:
    """(title, body) of the issue for a CodeQL analysis of `category` that reported an extraction error or warning."""
    first = text.strip().splitlines()[0][:100] if text.strip() else "(no text)"
    return (f"security: CodeQL extraction error in {category}: {first}",
            f"The newest CodeQL analysis of category `{category}` reports:\n\n```\n{text.strip()[:1500]}\n```\n\n"
            "Files the extractor cannot read are not scanned, so alerts in them are never raised. Find which file and why, and fix the cause. "
            "`builder github-sync` closes this issue when the newest analysis of the category reports none.\n\n"
            f"<!-- sync-extraction: {category} -->\n")


def next_security_batch(open_batches: list[dict], lane_steps: set[str]) -> dict | None:
    """The oldest (lowest issue number) open alert batch with no `sec-<n>` step on the security lane yet."""
    todo = [b for b in open_batches if b["alerts"] and f"sec-{b['number']}" not in lane_steps]
    return min(todo, key=lambda b: b["number"], default=None)


def security_brief(batch: dict, alerts: list[dict]) -> str:
    live = [a for a in alerts if a["number"] in batch["alerts"]]
    rows = "\n".join(f"- alert #{a['number']}: `{a['rule']}` {a['path']}" + (f":{a['line']}" if a.get("line") else "") for a in live)
    return (f"Security batch, issue #{batch['number']}: {batch.get('title', '')}\n\nOpen code-scanning alerts:\n{rows}\n\n"
            "Do: fix the cause of each alert in the code (never dismiss one, never add a suppression comment without a reason a reviewer can read), "
            f"with a test that fails before the change where the alert names a behaviour. Commit with `Fixes #{batch['number']}`. If an alert is a "
            "false positive, write `WAITING: <alert number and why>` and stop; the manager dismisses it on GitHub.\n")


# ---- 3. dependabot -----------------------------------------------------------------------------------------------------------

def major_issue(pr: dict) -> tuple[str, str] | None:
    """(title, body) of the issue for a Dependabot PR with a major bump of a package (not a GitHub Actions bump), else None."""
    if str(pr.get("headRefName", "")).startswith("dependabot/github_actions/"):
        return None
    majors = [(p, a, b) for p, a, b in deps.bumps(pr) if deps.is_major(a, b)]
    if not majors:
        return None
    names = ", ".join(f"{p} {a} -> {b}" for p, a, b in majors)
    notes = "\n".join(f"- {u}" for u in dict.fromkeys(deps.NOTES.findall(pr.get("body", "")))) or f"- {pr.get('url', '')}"
    return (f"deps: major bump {names} (PR #{pr['number']})",
            f"Dependabot pull request #{pr['number']} ({pr.get('url', '')}) bumps a major version: {names}.\n\n"
            f"What may break (read the release notes for removed or renamed APIs):\n{notes}\n\n"
            "Held for the manager: no worker takes this and the pull request is not merged.\n\n" + DEP_MARK.format(n=pr["number"]) + "\n")


# ---- the pass ----------------------------------------------------------------------------------------------------------------

class Gh:
    """The manager's gh from the checkout (`{owner}/{repo}` resolve there)."""

    def __init__(self, root, gh="gh", run=subprocess.run):
        self.root, self.gh, self.run = Path(root), gh, run

    def __call__(self, *args, check=True) -> str:
        r = self.run([self.gh, *args], cwd=str(self.root), capture_output=True, text=True)
        if r.returncode and check:
            raise RuntimeError(f"gh {' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()[-300:]}")
        return r.stdout

    def lines(self, *args) -> list[dict]:
        return [json.loads(x) for x in self(*args).splitlines() if x.strip()]


def fetch_milestones(gh: Gh) -> dict[str, dict]:
    rows = gh.lines("api", f"{MS_API}?state=all&per_page=100", "--paginate", "--jq", ".[] | {number,title,description,due_on,state,open_issues}")
    return {r["title"]: r for r in rows}


def fetch_alerts(gh: Gh) -> list[dict]:
    rows = gh.lines("api", "repos/{owner}/{repo}/code-scanning/alerts?state=open&per_page=100", "--paginate", "--jq",
                    ".[] | {number, rule: .rule.id, path: .most_recent_instance.location.path, line: .most_recent_instance.location.start_line}")
    return [r for r in rows if r.get("rule") and r.get("path")]


def fetch_security_issues(gh: Gh) -> list[dict]:
    return gh.lines("issue", "list", "--label", "security", "--state", "open", "--limit", "300", "--json", "number,title,body", "--jq", ".[]")


def open_batches_of(rows: list[dict]) -> list[dict]:
    return [{"number": r["number"], "title": r.get("title", ""), "alerts": {int(n) for n in m.group(1).split(",")}}
            for r in rows if (m := BATCH_MARK.search(r.get("body") or ""))]


def fetch_extraction(gh: Gh) -> dict[str, str]:
    """{category: the newest analysis's error (else warning) text} for each category whose newest analysis reports one."""
    rows = gh.lines("api", "repos/{owner}/{repo}/code-scanning/analyses?per_page=100", "--paginate", "--jq", ".[] | {category, error, warning}")
    newest: dict[str, str] = {}
    for r in rows:  # newest first: the first row of a category is its newest
        newest.setdefault(r.get("category") or "", (r.get("error") or r.get("warning") or "").strip())
    return {k: v for k, v in newest.items() if v}


def lane_state(lane: str) -> tuple[bool, set[str]]:
    """(idle, the step names the lane has had): idle when the lane is absent or its cursor is past its last step."""
    from fichero_builder import queue

    x = next((x for x in queue.load() if x["id"] == lane), None)
    return (True, set()) if x is None else (x["cursor"] >= len(x["steps"]), {s["step"] for s in x["steps"]})


def enqueue_step(lane: str, tree: str, step: str, brief: str) -> None:
    from fichero_builder import queue

    queue.add(lane, tree, step, brief, [int(step.rsplit("-", 1)[1])])


def write_export(root, lines: dict[str, str], milestones: dict[str, dict], done: list[dict]) -> bool:
    """The cached export the guard reads: each plan milestone's title, state and description (what --apply leaves on GitHub), sorted. True when it changed."""
    after = {r["title"]: r["description"] for r in done if r["action"] != "closed"}
    rows = [{"title": t, "state": (milestones.get(t) or {}).get("state", "open"), "description": after.get(t, (milestones.get(t) or {}).get("description") or "")}
            for t in sorted(lines)]
    text = json.dumps(rows, indent=1, ensure_ascii=False) + "\n"
    p = Path(root) / EXPORT
    if p.is_file() and p.read_text() == text:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return True


def ensure_label(gh: Gh, name: str) -> None:
    gh("label", "create", name, "--force")


def main_run(root, *, gh: str = "gh", apply: bool = False, out=print, run=subprocess.run, now: float | None = None,
             lane_of=None, enqueue=None) -> int:
    cfg, g, now = load(root), Gh(root, gh, run), now or time.time()

    def say(s: str) -> None:
        out(("" if apply else "would ") + s)

    lines = plan_lines(root)
    milestones = fetch_milestones(g)
    rate = landing_rate(journal.read(), now)
    today = dt.date.fromtimestamp(now)
    # 1. milestones
    if rate == 0:
        out(f"no step landed in the last {WINDOW_DAYS} days: due dates are left as they are")
    rows = plan_milestones(lines, milestones, rate, today)
    for r in rows:
        if r["action"] in ("create", "update"):
            say(f"{r['action']} milestone {r['title']!r}: {r['description'].splitlines()[0]}, due {r['due'] or '-'}")
            if apply:
                due = ["-f", f"due_on={r['due']}T00:00:00Z"] if r["due"] else []
                if r["action"] == "create":
                    g("api", "-X", "POST", MS_API, "-f", f"title={r['title']}", "-f", f"description={r['description']}", *due)
                else:
                    g("api", "-X", "PATCH", f"{MS_API}/{r['number']}", "-f", f"description={r['description']}", *due)
    for t in sorted(set(milestones) - set(lines) - {cfg.security_milestone}):
        out(f"not in the plan (left as it is): milestone {t!r} ({milestones[t].get('state')}, {milestones[t].get('open_issues')} open)")
    # 2. code scanning
    alerts = fetch_alerts(g)
    sec_rows = fetch_security_issues(g)
    open_batches = open_batches_of(sec_rows)
    bp = plan_batches(alerts, open_batches, cfg)
    if bp["new"] and cfg.security_milestone not in milestones:
        say(f"create milestone {cfg.security_milestone!r}")
        if apply:
            g("api", "-X", "POST", MS_API, "-f", f"title={cfg.security_milestone}")
    for b in bp["new"]:
        title, body, rule = batch_issue(b)
        say(f"file {title}")
        if apply:
            for lb in ("security", rule):
                ensure_label(g, lb)
            g("issue", "create", "--title", title, "--body", body, "--label", "security", "--label", rule, "--milestone", cfg.security_milestone)
    for n in bp["close"]:
        say(f"close #{n}: all its alerts are closed")
        if apply:
            g("issue", "close", str(n), "--comment", "Every alert of this batch is closed (builder github-sync).")
    # 2b. CodeQL extraction errors: one issue per category while its newest analysis reports one
    errors = fetch_extraction(g)
    filed = {m.group(1): r["number"] for r in sec_rows if (m := EXTRACT_MARK.search(r.get("body") or ""))}
    for cat in sorted(set(errors) - set(filed)):
        title, body = extraction_issue(cat, errors[cat])
        say(f"file {title}")
        if apply:
            ensure_label(g, "security")
            g("issue", "create", "--title", title, "--body", body, "--label", "security", "--milestone", cfg.security_milestone)
    for cat in sorted(set(filed) - set(errors)):
        say(f"close #{filed[cat]}: the newest CodeQL analysis of {cat!r} reports no extraction error")
        if apply:
            g("issue", "close", str(filed[cat]), "--comment", "The newest CodeQL analysis reports no extraction error (builder github-sync).")
    # 2c. the standing security lane: the oldest open batch is its next step whenever it is idle
    lane_note = "off"
    if cfg.security_lane:
        idle, steps = (lane_of or lane_state)(cfg.security_lane)
        pick = next_security_batch([b for b in open_batches if b["number"] not in bp["close"]], steps)
        lane_note = "busy" if not idle else "idle" if pick is None else "taking"
        if idle and pick:
            step = f"sec-{pick['number']}"
            say(f"queue {step} on lane {cfg.security_lane!r}: {pick['title']}")
            if apply:
                path = journal.STATE / "security-briefs" / f"{step}.txt"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(security_brief(pick, alerts))
                (enqueue or enqueue_step)(cfg.security_lane, cfg.security_worktree, step, str(path))
    # 3. dependabot
    branch = deps.load(root).branch
    if not branch or branch == "main":
        out(f"deps: the land branch is {branch or 'unset'!r}; Dependabot is not read")
        prs, held = [], set()
    else:
        prs = json.loads(g("pr", "list", "--author", "app/dependabot", "--base", branch, "--state", "open", "--limit", "100",
                           "--json", "number,title,body,url,headRefName,baseRefName") or "[]")
        held = {int(m.group(1)) for i in g.lines("issue", "list", "--label", "dependencies", "--state", "all", "--limit", "500", "--json", "number,body", "--jq", ".[]")
                if (m := re.search(r"<!-- sync-dep-pr: (\d+) -->", i.get("body") or ""))}
    for pr in prs:
        mi = major_issue(pr)
        if mi and pr["number"] not in held:
            say(f"file {mi[0]}")
            if apply:
                ensure_label(g, "dependencies")
                g("issue", "create", "--title", mi[0], "--body", mi[1], "--label", "dependencies")
    # 4. the row `now` shows
    nxt = next((r for r in rows if r["action"] != "closed" and (milestones.get(r["title"]) or {}).get("open_issues", 0) > 0), None)
    summary = {"next_milestone": nxt["title"] if nxt else "", "next_due": nxt["due"] if nxt else None, "rate_per_day": round(rate, 2),
               "security_open": len(open_batches) - len(bp["close"]) + len(bp["new"]), "alerts_open": len(alerts), "deps_waiting": len(prs),
               "security_lane": lane_note, "extraction_errors": len(errors), "security_oldest": min((b["number"] for b in open_batches), default=0)}
    if apply:
        if write_export(root, lines, milestones, rows):
            out(f"wrote {EXPORT}")
        journal.append("github-sync", **summary)
    out(f"next milestone: {summary['next_milestone'] or '-'} due {summary['next_due'] or '-'}; security batches open: {summary['security_open']} "
        f"({summary['alerts_open']} alerts, security lane {lane_note}, {len(errors)} CodeQL extraction errors); deps PRs waiting: {summary['deps_waiting']}; landing rate {summary['rate_per_day']}/day")
    return 0


def main(a) -> int:
    try:
        return main_run(a.root, gh=a.gh, apply=a.apply)
    except (roadmap.Missing, ValueError, RuntimeError) as e:
        print(f"REFUSED: {e}")
        return 2
