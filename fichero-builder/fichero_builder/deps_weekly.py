"""The weekly dependency run beyond Dependabot's pull requests (harness/dependencies.md: deps.weekly.*, deps.scan.*,
deps.backlog.*, deps.console.panel, deps.command.dry-run). Five parts, each behind a `[deps]` key that is off in the committed
rules (`python`, `swift`, `support`, `backlog`, `scan`):

1. python   `uv lock --upgrade --dry-run` over the engine: patch and minor updates (not held, not carried by a Dependabot pull
            request) are ONE issue; each major is its own issue.
2. swift    the weekly Swift-pins report's one open issue is read and shown (the workflow that files it is lane deps' step
            deps-coverage-1); no second report.
3. support  the Briefcase support package's newest build and OpenSSL for the engine's Python line, and the Xcode build on each runner.
4. backlog  a dependency pull request older than 7 days is landed (green) or asked to rebase; a count over 0 is one alert a day.
5. scan     osv-scanner over the Python lock and the Swift pins, weekly and when a lock file changes; a finding is an alert and an issue.

Every issue goes to the milestone "Security and dependencies" with the label filed-by-claude, found again by a key line in its
body while open, so `builder milestone` briefs it and a repeat run files nothing. A part that cannot be read is NOT RUN with the
reason, never a zero. Nothing here installs a package or touches a venv: `uv lock --dry-run` writes nothing."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
import tomllib
from datetime import date, datetime, timezone
from pathlib import Path

from fichero_builder import journal

PARTS = ("python", "swift", "support", "backlog", "scan")
MILESTONE = "Security and dependencies"
LABEL = "filed-by-claude"
MAX_AGE_DAYS = 7
EXCEPTIONS = "fichero-server/dependency-exceptions.toml"
SERVER = "fichero-server"
LOCKS = ("fichero-server/uv.lock", "fichero/fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved",
         "fichero/fichero-api-client/Package.resolved")
SUPPORT_REPO = "beeware/Python-Apple-support"
SWIFT_KEY = "deps:swift-pins"
UPDATE = re.compile(r"^\s*Update (\S+) v?(\S+) -> v?(\S+)", re.M)
OPENSSL = re.compile(r"OpenSSL (\d+)\.(\d+)(?:\.(\d+))?")


class NotRun(Exception):
    """A part could not read what it needs: the reason is shown and nothing is counted as zero."""


def state_path() -> Path:
    return journal.STATE / "deps-weekly.json"


def load_state() -> dict:
    try:
        return json.loads(state_path().read_text())
    except (OSError, ValueError):
        return {}


def save_state(st: dict) -> None:
    state_path().parent.mkdir(parents=True, exist_ok=True)
    state_path().write_text(json.dumps(st, indent=1, sort_keys=True))


def today() -> str:
    return time.strftime("%Y-%m-%d")


def week() -> str:
    y, w, _ = date.today().isocalendar()
    return f"{y}-W{w:02d}"


class Ctx:
    """What the parts share: the root, the `[deps]` table, one `gh(*args) -> stdout` (raises NotRun) and one `sh(argv, cwd) -> (rc, out)`."""

    def __init__(self, root, rules: dict, gh, sh, state: dict, dry: bool = False, prs=None, merged=frozenset()):
        self.dry, self.merged = dry, merged  # merged: pull requests `builder deps` landed this run (they leave the backlog, not the carried set)
        self.root, self.rules, self.gh, self.sh, self.state = Path(root), rules, gh, sh, state
        self.cfg = rules.get("deps", {})
        self.branch = rules.get("land", {}).get("branch", "")
        self._issues, self._prs = None, prs  # prs: the open Dependabot pull requests `builder deps` already read
        self.filed: list[int] = []

    def issues(self) -> list[dict]:
        """The open issues of the milestone, read once."""
        if self._issues is None:
            self._issues = json.loads(self.gh("issue", "list", "--milestone", MILESTONE, "--state", "open", "--limit", "500",
                                              "--json", "number,title,body,createdAt") or "[]")
        return self._issues

    def prs(self) -> list[dict]:
        if self._prs is None:
            self._prs = json.loads(self.gh("pr", "list", "--author", "app/dependabot", "--base", self.branch, "--state", "open", "--limit", "100",
                                           "--json", "number,title,body,url,headRefName,createdAt") or "[]")
        for p in self._prs:
            if not p.get("createdAt"):
                raise NotRun(f"pull request #{p.get('number')} has no createdAt")
        return self._prs

    def file(self, key: str, title: str, body: str) -> tuple[int, bool]:
        """(number, new): the open issue whose body starts with `key`, else a new one in the milestone."""
        for i in self.issues():
            if (i.get("body") or "").lstrip().startswith(key):
                return i["number"], False
        if self.dry:
            return 0, False
        url = self.gh("issue", "create", "--milestone", MILESTONE, "--label", LABEL, "--title", title, "--body", f"{key}\n\n{body}").strip()
        n = int(url.rstrip("/").rsplit("/", 1)[-1])
        self.issues().append({"number": n, "title": title, "body": f"{key}\n\n{body}", "createdAt": datetime.now(timezone.utc).isoformat()})
        self.filed.append(n)
        return n, True


def age_days(iso: str, now: datetime | None = None) -> float:
    return ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds() / 86400


# 1. python ---------------------------------------------------------------------------------------------------------------

def held(root) -> list[dict]:
    """The one exceptions list: [[hold]] rows with package, below, reason, review (a date)."""
    f = Path(root) / EXCEPTIONS
    if not f.is_file():
        raise NotRun(f"{EXCEPTIONS} is missing")
    rows = tomllib.loads(f.read_text()).get("hold", [])
    for r in rows:
        if not all(r.get(k) for k in ("package", "below", "reason", "review")):
            raise NotRun(f"{EXCEPTIONS}: a hold needs package, below, reason and review: {r}")
    return rows


def classify(updates: list[tuple[str, str, str]], holds: list[dict], carried: set[str]) -> dict:
    from fichero_builder.deps import is_major
    out = {"minor": [], "major": [], "held": [], "carried": []}
    names = {h["package"].lower() for h in holds}
    for p, a, b in updates:
        if p.lower() in names:
            out["held"].append((p, a, b))
        elif p.lower() in carried:
            out["carried"].append((p, a, b))
        else:
            out["major" if is_major(a, b) else "minor"].append((p, a, b))
    return out


def part_python(c: Ctx) -> dict:
    from fichero_builder.deps import bumps
    holds = held(c.root)
    for h in holds:
        if h["review"] < today() and not c.dry and c.state.get("hold_alert_day") != today():
            from fichero_builder import queue
            queue.alert("harness", "deps-hold-review", f"the hold on {h['package']} (below {h['below']}) passed its review date {h['review']}", EXCEPTIONS, [])
            c.state["hold_alert_day"] = today()
    rc, text = c.sh(["uv", "lock", "--upgrade", "--dry-run"], c.root / SERVER)
    if rc:
        raise NotRun(f"uv lock --upgrade --dry-run failed: {text.strip()[-200:]}")
    ups = UPDATE.findall(text)
    carried = {p.lower() for pr in c.prs() for p, _, _ in bumps(pr)}
    k = classify(ups, holds, carried)
    lines = []
    if k["minor"]:
        rows = "\n".join(f"- {p}: {a} -> {b}" for p, a, b in k["minor"])
        n, new = c.file("deps:python-minor", f"Weekly Python pass: {len(k['minor'])} patch and minor update(s)",
                        f"One `uv lock --upgrade` pass for `fichero-server` (week {week()}); held versions are left out ({EXCEPTIONS}).\n\n{rows}\n\n"
                        "Run the engine's test tier on a runner Mac. A red tier lands nothing: bisect to the package whose bump breaks it and name it.\n")
        lines.append(f"patch/minor step: #{n}{' (filed)' if new else ''}")
    for p, a, b in k["major"]:
        n, new = c.file(f"deps:python-major:{p}:{b}", f"Python major: {p} {a} -> {b}",
                        f"`uv lock --upgrade` offers {p} {a} -> {b} for `fichero-server`: a major version, its own step. Read the release notes for removed APIs.\n")
        lines.append(f"major {p}: #{n}{' (filed)' if new else ''}")
    return {"counts": {"outdated": len(ups), "minor": len(k["minor"]), "major": len(k["major"]), "held": len(k["held"]), "carried": len(k["carried"])}, "lines": lines}


# 2. swift ----------------------------------------------------------------------------------------------------------------

def part_swift(c: Ctx) -> dict:
    hit = next((i for i in c.issues() if (i.get("body") or "").lstrip().startswith(SWIFT_KEY)), None)
    if not hit:
        return {"counts": {"outdated": 0, "issues": 0}, "lines": [f"no open issue starts with {SWIFT_KEY}: the weekly Swift-pins workflow (deps-coverage-1) has not filed one"]}
    rows = [ln for ln in hit["body"].splitlines() if ln.startswith("|") and not re.match(r"^\|[\s:|-]+\|?$", ln)][1:]
    return {"counts": {"outdated": len(rows), "issues": 1}, "lines": [f"#{hit['number']} {hit['title']}: {len(rows)} package row(s), {age_days(hit['createdAt']):.0f} day(s) old"]}


# 3. support package, OpenSSL, Xcode --------------------------------------------------------------------------------------

def openssl_of(notes: str) -> tuple[int, int, int] | None:
    m = OPENSSL.search(notes or "")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def engine_line(root) -> str:
    m = re.search(r'^python_version\s*=\s*"(3\.\d+)"', (Path(root) / SERVER / "pyproject.toml").read_text(), re.M)
    if not m:
        raise NotRun(f"{SERVER}/pyproject.toml has no python_version")
    return m.group(1)


def part_support(c: Ctx) -> dict:
    line = engine_line(c.root)
    inuse = str(c.cfg.get("support_build", ""))
    if not inuse:
        raise NotRun("[deps].support_build names no build: set it to the support build the app bundles")
    rel = [r for r in json.loads(c.gh("api", f"repos/{SUPPORT_REPO}/releases?per_page=60") or "[]") if str(r.get("tag_name", "")).startswith(f"{line}-")]
    if not rel:
        raise NotRun(f"no {SUPPORT_REPO} release for Python {line}")
    newest = max(rel, key=lambda r: r["published_at"])
    ssl = openssl_of(newest.get("body", ""))
    lines, filed = [], 0
    if newest["tag_name"] != inuse:
        n, new = c.file(f"deps:support-build:{newest['tag_name']}", f"Support package: build {newest['tag_name']} is newer than {inuse}",
                        f"{SUPPORT_REPO} published {newest['tag_name']} for Python {line} (the app bundles {inuse}). Its notes say OpenSSL "
                        f"{'.'.join(map(str, ssl)) if ssl else 'unnamed'}; the binary is the evidence, not the notes.\n")
        lines.append(f"newer build {newest['tag_name']}: #{n}")
        filed += new
    if ssl and ssl >= (3, 5, 0):
        n, new = c.file(f"deps:support-openssl:{newest['tag_name']}", f"Support package: {newest['tag_name']} carries OpenSSL {'.'.join(map(str, ssl))}",
                        f"The notes of {SUPPORT_REPO} {newest['tag_name']} (Python {line}) name OpenSSL 3.5 or newer: read `libcrypto` in the "
                        "framework with `strings` to confirm, then `crypto.tls.engine-openssl-floor` applies.\n")
        lines.append(f"OpenSSL {'.'.join(map(str, ssl))} in {newest['tag_name']}: #{n}")
        filed += new
    xc, bad = xcode(c)
    builds = set(xc.values())
    if len(builds) > 1:
        from fichero_builder import queue
        if not c.dry:
            queue.alert("harness", "deps-xcode", "runners are on different Xcode builds; " + ", ".join(f"{m}={b}" for m, b in sorted(xc.items())), "deps-weekly.json", [])
    lines += [f"Xcode {m}: {b}" for m, b in sorted(xc.items())] + [f"Xcode {m}: not read ({why})" for m, why in sorted(bad.items())]
    if not xc:
        raise NotRun("no runner answered for its Xcode build: " + "; ".join(f"{m}: {w}" for m, w in sorted(bad.items())))
    return {"counts": {"outdated": int(newest["tag_name"] != inuse), "xcode_read": len(xc), "xcode_unread": len(bad), "xcode_builds": len(builds)}, "lines": lines}


def xcode(c: Ctx) -> tuple[dict, dict]:
    """({machine: build}, {machine: why unread}) from each [machines] row with an ssh host; an unread runner is never counted as equal."""
    ok, bad = {}, {}
    for name, m in c.rules.get("machines", {}).items():
        if not m.get("ssh"):
            continue
        rc, out = c.sh(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", m["ssh"],
                        "plutil -extract ProductBuildVersion raw /Applications/Xcode.app/Contents/version.plist"], c.root)
        if rc or not out.strip():
            bad[name] = out.strip()[-80:] or f"exit {rc}"
        else:
            ok[name] = out.strip()
    return ok, bad


# 4. backlog --------------------------------------------------------------------------------------------------------------

def part_backlog(c: Ctx, out=print) -> dict:
    from fichero_builder import queue
    live = [p for p in c.prs() if p["number"] not in c.merged]
    old = sorted(((age_days(p["createdAt"]), p) for p in live if age_days(p["createdAt"]) > MAX_AGE_DAYS), key=lambda t: -t[0])
    done = c.state.setdefault("rebased", {})
    mine = set(done.get(week(), []))
    lines = []
    for age, p in old:  # `builder deps` already landed what it may this run (the pull requests passed in are the ones left)
        if c.dry:
            lines.append(f"#{p['number']} {age:.0f} d: would ask Dependabot to rebase")
        elif p["number"] not in mine:
            c.gh("pr", "comment", str(p["number"]), "--body", "@dependabot rebase")
            mine.add(p["number"])
            lines.append(f"#{p['number']} {age:.0f} d: rebase asked")
        else:
            lines.append(f"#{p['number']} {age:.0f} d: rebase already asked this week")
    done[week()] = sorted(mine)
    if not c.dry:
        _review_majors(old)
    c.state["actions_outdated"] = sum(p.get("headRefName", "").startswith("dependabot/github_actions/") for p in live)
    c.state["oldest_pr_days"] = max((age_days(p["createdAt"]) for p in live), default=0)
    if not c.dry and old and c.state.get("backlog_alert_day") != today():
        queue.alert("harness", "deps-backlog", f"{len(old)} dependency pull request(s) older than {MAX_AGE_DAYS} days, oldest #{old[0][1]['number']} at {old[0][0]:.0f} days",
                    "deps-weekly.json", [])
        c.state["backlog_alert_day"] = today()
    return {"counts": {"older_than_7_days": len(old), "open": len(live)}, "lines": lines}


def _review_majors(old: list) -> None:
    """A major bump past 7 days is one question on the owner's review list (id dep-<n>), added once; never a silent park."""
    from fichero_builder import review_page
    from fichero_builder.deps import bumps, is_major
    have = {i.get("id") for i in review_page.load()["items"]}
    for _, p in old:
        majors = [f"{n} {a} -> {b}" for n, a, b in bumps(p) if is_major(a, b)]
        if majors and not p.get("headRefName", "").startswith("dependabot/github_actions/") and f"dep-{p['number']}" not in have:
            review_page.add(f"dep-{p['number']}", f"Dependabot major: {', '.join(majors)}", area="dependencies", issue=p.get("url", ""),
                            why=f"Pull request #{p['number']} is a major bump open more than {MAX_AGE_DAYS} days: take it, hold it with a reason, or close it.", status="to-test")


# 5. scan -----------------------------------------------------------------------------------------------------------------

def lock_hash(root) -> str:
    h = hashlib.sha256()
    for f in LOCKS:
        p = Path(root) / f
        h.update(p.read_bytes() if p.is_file() else b"-")
    return h.hexdigest()


def part_scan(c: Ctx) -> dict:
    from fichero_builder import queue, security_rung
    locks = [f for f in LOCKS if (c.root / f).is_file()]
    rc, text = c.sh(["osv-scanner", "scan", *[x for f in locks for x in ("--lockfile", f)], "--config", "osv-scanner.toml", "--format", "json"], c.root)
    try:
        doc = json.loads(text)
    except ValueError:
        raise NotRun(f"osv-scanner gave no JSON (exit {rc}): {text.strip()[-200:]}") from None
    if rc not in (0, 1):  # 1 = vulnerabilities found
        raise NotRun(f"osv-scanner exit {rc}")
    rows = security_rung.read_osv(doc)
    lines = []
    for r in rows:
        n, new = c.file(f"deps:vuln:{r['rule']}:{r['where']}", f"Vulnerability {r['rule']} in {r['where']}",
                        f"osv-scanner reports {r['rule']} ({r['severity']}) for {r['where']} in the Python lock or a Swift pin.\n"
                        "Update to the fixed version, or say why it cannot be; the advisory names it.\n")
        if new and not c.dry:
            queue.alert("deps-security", f"vuln-{r['rule']}", f"{r['rule']} in {r['where']} ({r['severity']}); issue #{n}", "deps-weekly.json", [], [n])
        lines.append(f"{r['rule']} {r['where']}: #{n}{' (filed)' if new else ''}")
    if not c.dry:
        c.state["lock_seen"] = lock_hash(c.root)
    return {"counts": {"findings": len(rows)}, "lines": lines}


RUNNERS = {"python": part_python, "swift": part_swift, "support": part_support, "backlog": part_backlog, "scan": part_scan}


def run_parts(root, rules: dict, gh, sh, *, only=PARTS, dry: bool = False, out=print, prs=None, merged=frozenset()) -> dict:
    """{part: {status: ok|not run|off, counts, why, lines}}. `dry` reads and files nothing: each part is listed with what it would read."""
    st = load_state()
    c = Ctx(root, rules, gh, sh, st, dry, prs, merged)
    res = {}
    for name in only:
        if not dry and not c.cfg.get(name, False):
            res[name] = {"status": "off", "counts": {}, "why": f"[deps].{name} is off", "lines": []}
            continue
        try:
            res[name] = {"status": "ok", "why": "", **RUNNERS[name](c)}
        except NotRun as e:
            res[name] = {"status": "not run", "counts": {}, "why": str(e), "lines": []}
        except (subprocess.SubprocessError, OSError, ValueError) as e:  # a missing tool or a gh failure: loud, never a zero
            res[name] = {"status": "not run", "counts": {}, "why": f"{type(e).__name__}: {e}"[:300], "lines": []}
    if not dry:
        oldest = max((age_days(i["createdAt"]) for i in _open_dep_issues(c)), default=None) if any(r["status"] == "ok" for r in res.values()) else None
        st["parts"] = {**st.get("parts", {}), **{k: v for k, v in res.items() if v["status"] != "off"}}
        st.update(ts=time.strftime("%Y-%m-%dT%H:%M:%S"), oldest_issue_days=oldest, issues=[i["number"] for i in _open_dep_issues(c)])
        save_state(st)
        journal.append("deps-weekly", parts={k: v["status"] for k, v in res.items()}, filed=c.filed)
    for name, r in res.items():
        out(f"{name}: {r['status']}" + (f" {r['counts']}" if r["counts"] else "") + (f" ({r['why']})" if r["why"] else ""))
        for ln in r["lines"]:
            out(f"  {ln}")
    return res


def _open_dep_issues(c: Ctx) -> list[dict]:
    try:
        return [i for i in c.issues() if (i.get("body") or "").lstrip().startswith("deps:")]
    except (NotRun, subprocess.SubprocessError, OSError, ValueError):
        return []


def panel(state: dict | None = None) -> dict:
    """The console's deps panel (deps.console.panel): last run, outdated counts by ecosystem, open issues, the oldest one's age."""
    st = state if state is not None else load_state()
    parts = st.get("parts", {})
    get = lambda p: parts.get(p, {}).get("counts", {}).get("outdated")  # noqa: E731 - None = never read
    return {"last_run": st.get("ts"), "oldest_pr_days": st.get("oldest_pr_days"), "outdated": {"python": get("python"), "swift": get("swift"), "github_actions": st.get("actions_outdated"), "support_package": get("support")},
            "issues": st.get("issues", []), "oldest_issue_days": st.get("oldest_issue_days"),
            "parts": {k: {"status": v.get("status"), "why": v.get("why", "")} for k, v in parts.items()}}


def make_gh(gh: str, root, run=subprocess.run):
    """`gh(*args) -> stdout`, raising NotRun with gh's reason: a network failure is a part NOT RUN, never an empty list."""
    def call(*args) -> str:
        try:
            r = run([gh, *args], cwd=str(root), capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.SubprocessError) as e:
            raise NotRun(f"gh {' '.join(args[:2])}: {e}") from None
        if r.returncode:
            raise NotRun(f"gh {' '.join(args[:2])} failed: {r.stderr.strip()[-200:]}")
        return r.stdout
    return call


def make_sh(run=subprocess.run):
    def call(argv, cwd) -> tuple[int, str]:
        try:
            r = run(argv, cwd=str(cwd), capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.SubprocessError) as e:
            return 127, f"{argv[0]}: {e}"
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    return call


def scan_on(root) -> bool:
    f = Path(root) / "harness.toml"
    return bool(f.is_file() and tomllib.loads(f.read_text()).get("deps", {}).get("scan", False))


_STAMP: dict = {}  # root -> the (mtime_ns, size) of each lock file at the last look: a tick hashes only when one moved


def lock_change_job(root, *, run=subprocess.run, out=lambda s: None):
    """None when no lock file changed since the audit last saw them; else a callable that runs the audit alone and records what it saw
    (attempted even when the scanner was not run: no retry every tick). The tick's check is a stat of three files."""
    stamp = tuple((s.st_mtime_ns, s.st_size) if (s := (Path(root) / f).stat() if (Path(root) / f).is_file() else None) else None for f in LOCKS)
    if _STAMP.get(str(root)) == stamp:
        return None
    h = lock_hash(root)
    if load_state().get("lock_seen") == h:
        _STAMP[str(root)] = stamp
        return None

    def audit():
        try:
            run_parts(root, tomllib.loads((Path(root) / "harness.toml").read_text()), make_gh("gh", root, run), make_sh(run), only=("scan",), out=out)
            st = load_state()
            st["lock_seen"] = h
            save_state(st)
        finally:
            _STAMP[str(root)] = stamp  # seen even when the audit failed: the failure is one row, not one per tick
    return audit
