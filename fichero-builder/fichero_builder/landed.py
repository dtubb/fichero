"""`builder landed <sha> [--push]`: after a verdict, the maintainer runs ONE command instead of fifteen (dev-workflows.tool.landed).

Refuses unless the verdict store has READY for the sha, the owner's journal has a green check row for it and the sha is
a fast-forward of origin/<[land].branch> in the engine repo. Then, each step a journal row (event `landed`: step, ok,
detail) and a red step stops with its reason (exit 1): push (only with --push: the maintainer typed the flag, nothing
else sets it), the engine repo's local branch refreshed, a `pinned-<sha7>` branch and worktree under [land].pinned_dir
replacing the previous one, the jail root fast-forwarded as the worker user, the scratch worktrees of the work rows for
that sha removed, the issues the range cites updated, and a final `done` row (sha, branch, pushed, issues)."""
from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

from fichero_builder import check_tool, closure, jail, journal, land_tool, steps


def _git(repo, *args) -> subprocess.CompletedProcess:
    return subprocess.run([land_tool.GIT, "-C", str(repo), *args], capture_output=True, text=True)


def as_worker(j: jail.Jail, script: str) -> subprocess.CompletedProcess:
    """`script` as the jail user from the workroot (the same boundary `builder work` crosses); a test replaces it."""
    return subprocess.run([j.sudo, "-n", "-H", "-u", j.user, "sh", "-c", f"cd {shlex.quote(j.workroot)} && export PYTHONDONTWRITEBYTECODE=1 && {script}"],
                          capture_output=True, text=True, cwd="/")  # the owner's cwd is unreadable to the worker: getcwd failed (2026-11-02)


class Red(Exception):
    """A step that stops the landing; its text is the row's detail and the message on stderr."""


def _ok(r: subprocess.CompletedProcess, what: str) -> str:
    if r.returncode:
        raise Red(f"{what}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def foreign_files(path) -> list[str]:
    """Files under `path` owned by another user: what makes `worktree remove` fail when the worker left a __pycache__ there (#8032)."""
    me, out = os.getuid(), []
    for root, dirs, files in os.walk(path):
        for n in dirs + files:
            p = os.path.join(root, n)
            try:
                if os.lstat(p).st_uid != me:
                    out.append(p)
            except OSError:
                continue
            if len(out) >= 5:
                return out
    return out


def _remove_worktree(repo, path) -> None:
    r = _git(repo, "worktree", "remove", "--force", path)
    if r.returncode and (who := foreign_files(path)):
        r.stderr = f"{(r.stderr or '').strip()[-200:]}; files owned by another user block it: {', '.join(who)}"
    _ok(r, f"worktree remove {path}")


def pinned_worktrees(repo) -> dict[str, str]:
    """{branch: path} of the engine repo's worktrees on a pinned-* branch."""
    out, cur = {}, ""
    for ln in (_git(repo, "worktree", "list", "--porcelain").stdout or "").splitlines():
        if ln.startswith("worktree "):
            cur = ln[9:]
        elif ln.startswith("branch refs/heads/pinned-"):
            out[ln[len("branch refs/heads/"):]] = cur
    return out


KEEP_NEWEST_PINS = 3  # local.pin.prune-keeps-live-pins (#6589): the newest pinned copies always stay, beside every one in use


FINISHED = ("landed", "parked", "retired", "dropped", "closed-out")  # a step in one of these is no work in flight (queue.py skips the same)


def session_pin_live(lane: dict) -> bool:
    """#8591: a lane's `session_pin` is held while the lane has a step not finished: its writer session may be attached and run its
    hooks from that copy, whatever the cursor says. A lane whose steps all finished holds none."""
    return bool(lane.get("session_pin")) and any(s.get("state") not in FINISHED for s in lane.get("steps", []))


def pins_in_use(lanes: list[dict] | None = None) -> set[str]:
    """`pinned-<sha7>` names a live worker session or a queued step names: a step not landed or parked whose `pinned` (the copy its
    session started from) or whose brief's `(base <sha>)` names one, and a running train's record (local.reliable.train-pin-is-in-use).
    A brief or a record that cannot be read names none."""
    from fichero_builder import queue

    out: set[str] = set()
    for lane in queue.load() if lanes is None else lanes:
        if session_pin_live(lane):  # #8488: a live session's hooks point at it, whatever its steps carry
            out.add(Path(lane["session_pin"]).name)
        for s in lane.get("steps", []):
            if s.get("state") in ("landed", "parked"):
                continue
            if s.get("pinned"):
                out.add(Path(s["pinned"]).name)
            try:
                m = re.search(r"\(base ([0-9a-f]{7,40})\)", Path(s.get("brief", "")).read_text().split("\n", 1)[0]) if s.get("brief") else None
            except OSError:
                m = None
            if m:
                out.add(f"pinned-{m.group(1)[:7]}")
    for f in journal.STATE.glob("run-train-*.json"):  # the train's record lives until its row is written
        with contextlib.suppress(OSError, ValueError, AttributeError):
            if pin_ := json.loads(f.read_text()).get("pinned"):
                out.add(str(pin_))
    return out


def _newest_pins(repo, n: int) -> list[str]:
    refs = _git(repo, "for-each-ref", "--sort=-committerdate", "--format=%(refname:short)", "refs/heads/pinned-*").stdout.split()
    return refs[:n]


def pin(repo, sha: str, pinned_dir: Path, keep_others: bool = False, keep: set | None = None) -> str:
    """`pinned-<sha7>` as a branch and a worktree under pinned_dir; the other pinned-* branches and worktrees go, unless
    `keep_others` (a check is reading one: the next landing removes them). Never removed (local.pin.prune-keeps-live-pins): a pin
    in `keep` (default: `pins_in_use()`, the ones a live session or a queued step names) and the newest KEEP_NEWEST_PINS."""
    name = f"pinned-{sha[:7]}"
    if name not in pinned_worktrees(repo):  # git refuses `branch -f` on a branch its own worktree has out: a rerun finds it in place
        _ok(_git(repo, "branch", "-f", name, sha), "branch -f")
    held = {name} if keep_others else {name, *(pins_in_use() if keep is None else keep), *_newest_pins(repo, KEEP_NEWEST_PINS)}
    for b, path in ({} if keep_others else pinned_worktrees(repo)).items():
        if b not in held:
            try:
                _remove_worktree(repo, path)
            except Red as e:  # #8212: the push already reached origin; a stale pinned copy is a warning, never a refusal
                print(f"warning: older pinned copy {b} not removed: {e}", file=sys.stderr)
                held.add(b)  # its branch stays with its worktree
    for b in ([] if keep_others else _git(repo, "branch", "--list", "pinned-*", "--format=%(refname:short)").stdout.split()):
        if b not in held:
            _ok(_git(repo, "branch", "-D", b), f"branch -D {b}")
    dest = pinned_dir / name
    with journal.Lock("pin", what=f"making {name}"):  # #6381: one maker at a time; a chain re-pinning waits for a copy being made
        if dest.is_dir() and not (dest / "harness.toml").is_file():  # a copy cut short (a kill mid `worktree add`): made again
            _git(repo, "worktree", "remove", "--force", str(dest))
            if dest.is_dir() and dest.parent == pinned_dir and dest.name.startswith("pinned-"):  # never a registered tree: a bare dir
                shutil.rmtree(dest)
                _git(repo, "worktree", "prune")
        if not dest.is_dir():
            pinned_dir.mkdir(parents=True, exist_ok=True)
            _ok(_git(repo, "worktree", "add", "-q", str(dest), name), "worktree add")
    return str(dest)


def live_worktrees() -> set[str]:
    """The worktrees a queue lane with steps left holds: its session may be working there."""
    from fichero_builder import queue

    return {os.path.realpath(x["worktree"]) for x in queue.load() if x["cursor"] < len(x["steps"])}


def sweep(sh, repo_dir: str, ref: str, grace_h: float, removed: str, live: set[str], now: float | None = None, only: set | None = None) -> list[str]:
    """Remove each linked worktree of `repo_dir` whose HEAD is on `ref` (landed), idle for `grace_h` hours (the newer of its
    index's mtime and its HEAD's commit time) and held by no live lane: first its uncommitted and untracked files go to a
    patch under `removed` (kept even when the removal then fails), then `git worktree remove`, never rm; the branch stays
    (#6204). `sh` runs a script as the jail user. Returns one line per worktree touched.
    ponytail: idle = the index's mtime; a process watch if a worker ever sits 36 h without touching git."""
    q, git, now = shlex.quote, shlex.quote(land_tool.GIT), now or time.time()
    out = []
    listing = sh(f"{git} -C {q(repo_dir)} worktree list --porcelain").stdout or ""
    for block in listing.strip().split("\n\n")[1:]:  # the first is the main tree
        f = dict((ln.split(" ", 1) + [""])[:2] for ln in block.splitlines())
        wt, head = f.get("worktree", ""), f.get("HEAD", "")
        if not wt or not head or os.path.realpath(wt) in live or (only is not None and os.path.realpath(wt) not in only):
            continue
        if sh(f"{git} -C {q(repo_dir)} merge-base --is-ancestor {q(head)} {q(ref)}").returncode:
            continue  # not landed: work in progress
        idx = (sh(f"{git} -C {q(wt)} rev-parse --path-format=absolute --git-path index").stdout or "").strip()
        ct = (sh(f"{git} -C {q(wt)} log -1 --format=%ct HEAD").stdout or "0").strip()
        last = max(int(ct or 0), int(os.stat(idx).st_mtime) if idx and os.path.exists(idx) else 0)
        if now - last < grace_h * 3600:
            continue
        patch = f"{removed}/{Path(wt).name}-{head[:7]}-{int(now)}.patch"
        # the patch first, and the tree goes only when the patch was written (#6204): a failed mkdir, add or diff keeps it
        saved = sh(f"mkdir -p {q(removed)} && cd {q(wt)} && {git} add -A && {git} diff --cached --binary HEAD > {q(patch)} && test -f {q(patch)}")
        if saved.returncode:
            why = (saved.stderr or "").strip()[-200:] or f"exit {saved.returncode}"
            n = journal.next_alert_number()  # the queue's alert row shape (dev-workflows.run.loop-alerts)
            journal.append("alert", id=f"land-sweep-{n}", lane="land", step="sweep", what=f"{wt} kept: its patch could not be written ({why})"[:300],
                           evidence=wt, actions=[])
            out.append(f"{wt}: kept, no patch ({why})")
            continue
        r = sh(f"{git} -C {q(repo_dir)} worktree remove --force {q(wt)}")
        out.append(f"{wt}: " + ("removed" if r.returncode == 0 else f"NOT removed ({(r.stderr or '').strip()[-200:]})") + f", patch {patch}")
    return out


def sweep_one(root, worktree: str, ref: str = "") -> tuple[int, str]:
    """`builder sweep --worktree P`: the console's Clean up. The same sweep for that one tree with no grace (the owner asked
    for it): landed, a patch first, `git worktree remove`, never rm. A jail tree is swept as the worker, any other as the owner."""
    doc = tomllib.loads((Path(root) / "harness.toml").read_text())
    branch, j = doc["land"]["branch"], jail.load(root)
    wt = os.path.realpath(worktree)
    if j is not None and j.workroot and wt.startswith(os.path.realpath(j.workroot) + "/"):
        sh, repo_dir, removed = (lambda script: as_worker(j, script)), "root", f"{j.workroot}/.removed"
    else:
        sh = lambda script: subprocess.run(["sh", "-c", script], capture_output=True, text=True, cwd=str(root))  # noqa: E731
        repo_dir, removed = str(Path(root).resolve()), str(journal.STATE / "removed")
    done = sweep(sh, repo_dir, ref or f"origin/{branch}", 0, removed, live_worktrees(), only={wt})  # ref: sweep_parked, a tree landed by patch (its commits bundled first)
    ok = bool(done) and ": removed" in done[0]
    journal.append("sweep", worktree=wt, ok=ok, detail="; ".join(done) or "not swept: not a linked worktree of the repo, not landed, or a lane holds it")
    return (0 if ok else 1), ("; ".join(done) or "not swept: not landed, or a lane holds it")


def worktrees_of(sha: str) -> list[str]:
    """The scratch worktrees `builder work` fetched this sha from (its fetch rows name the worktree)."""
    return sorted({r["worktree"] for r in journal.read()
                   if r.get("event") == "work" and r.get("step") == "fetch" and r.get("detail") == sha and r.get("worktree")})


ISSUE_LINES = re.compile(r"^(Fixes|Closes|Part of|Already built):?\s*#(\d+)(.*)$", re.M | re.I)
TEST_FILE = re.compile(r"(^|/)(test_[^/]*\.py|[^/]*_test\.py|[^/]*Tests?\.swift)$")
BEHAVIOUR_ID = re.compile(r"^Behaviour:\s*`?([a-z][a-z0-9-]*(?:\.[a-z0-9-]+)+)`?\s*$", re.M)  # a trailer line, never an id a message only mentions
OPEN_TAGS = ("[GAP]", "[PARTIAL]", "[PROPOSED]", "[BROKEN]")
SPECS = Path("docs/contributor_manual/specs")


def commits_of(repo, base: str, sha: str) -> list[dict]:
    """[{sha, subject, message, tests, files}] of base..sha, oldest first; tests = the test files the commit touches (none for a merge)."""
    out = []
    for c in _git(repo, "rev-list", "--reverse", f"{base}..{sha}").stdout.split():
        msg = _git(repo, "log", "-n1", "--format=%B", c).stdout
        files = _git(repo, "show", "--name-only", "--format=", c).stdout.split()
        out.append({"sha": c, "subject": msg.strip().split("\n", 1)[0], "message": msg, "tests": [f for f in files if TEST_FILE.search(f)], "files": files})
    return out


def cited_issues(repo, base: str, sha: str) -> list[dict]:
    """[{kind, number, rest, commit}] from every commit message of base..sha, oldest first: `Fixes #N` / `Closes #N` close,
    `Part of #N` comments, `Already built: #N <test>` comments with the proving test and labels."""
    out = []
    for c in commits_of(repo, base, sha):
        for m in ISSUE_LINES.finditer(c["message"]):
            kind, rest = m.group(1).lower(), m.group(3).strip()
            # `Fixes #7, #8` closes both; only a plain list right after the number: `Fixes #7 (see #9)` must not close #9
            more = [] if kind == "already built" else re.findall(r"#(\d+)", (re.match(r"(?:,\s*#\d+)*", rest) or [""])[0])
            out += [{"kind": kind, "number": int(n), "rest": rest, "commit": c} for n in [m.group(2), *more]]
    return out


GONE = re.compile(r"could not resolve|not found|no issue|404", re.I)  # what gh says of a number that is no issue (a PR, a typo, a deleted one)


def unresolved_issues(repo, base: str, sha: str, gh: str = "gh") -> list[int]:
    """#7817: the issue numbers cited by base..sha that gh says do not exist, sorted. A gh failure that is not a missing number (the network,
    a rate limit) is not a verdict: that number is left out, and the landing's own comment step says it."""
    gone = []
    for n in sorted({c["number"] for c in cited_issues(repo, base, sha)}):
        try:
            r = subprocess.run([gh, "issue", "view", str(n), "--json", "number"], capture_output=True, text=True, timeout=60)
        except (subprocess.TimeoutExpired, OSError):
            continue
        if r.returncode and GONE.search(r.stderr):
            gone.append(n)
    return gone


def _gh(gh: str, *args) -> str:
    try:
        r = subprocess.run([gh, *args], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        raise Red(f"gh {' '.join(args[:2])} timed out") from None
    if r.returncode:
        raise Red(f"gh {' '.join(args[:2])}: {r.stderr.strip()[-300:]}")
    return r.stdout


def _what(c: dict) -> str:
    return f"{c['sha'][:7]} {c['subject']} ({', '.join(c['tests']) or 'no test file'})"


PART_OF = re.compile(r"\bpart\s+(\d+)\s+of\s+(\d+)\b", re.I)
DONE_STATES = ("landed", "closed-out")


def queue_view(lane_id: str, step_key: str = "") -> tuple[set[int], set[int], bool] | None:
    """(owed, held, partial) for the step this landing finishes, from the queue: the issues the step owes, the issues another
    unfinished step (any lane) still owes, and whether the step's brief says it is part K of M with K < M (it closes with the last part).
    None when the queue has no such lane: nothing can be said of a later step, so a `Part of` issue is never closed on a guess."""
    from fichero_builder import queue
    lane_id, _, step_key = (step_key.partition("/") if "/" in step_key else (lane_id, "", step_key))
    lanes = queue.load()
    lane = next((x for x in lanes if x["id"] == lane_id), None)
    if lane is None:
        return None
    cur = next((s for s in lane["steps"] if s["step"] == step_key), None) if step_key else (lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None)
    if cur is None:
        return None
    held = {n for x in lanes for s in x["steps"] if s is not cur and s["state"] not in DONE_STATES for n in s.get("issues", [])}
    try:
        text = Path(cur.get("brief", "")).read_text()
    except OSError:
        text = ""
    part = PART_OF.search(text)
    if cur.get("left"):  # the parts the worker reported `PART x left`: their issues are the `-left` step's, never closed by this landing
        have = queue.parts_of(text)
        held |= {n for x in cur["left"] for n in have.get(x["part"], ([], ""))[0]}
    return {int(n) for n in cur.get("issues", [])}, held, bool(part and int(part.group(1)) < int(part.group(2)))


def closes_on_landing(cited: list[dict], view: tuple[set[int], set[int], bool] | None, commits: list[dict]) -> tuple[set[int], list[dict]]:
    """(the issue numbers this landing closes, `owed` entries for owed issues no commit cites). A `Fixes`/`Closes` line closes; an owed
    issue (cited by `Part of`, or owed by the step and never cited) closes unless a later step is queued for it or the step is a part
    K of M that is not the last; #9192: when the step has several issues and a commit cites one of them, an issue no commit cites stays open (it is listed in `owed`, commented, not closed). #8749: a held issue stays open even under a `Fixes` line. Without a queue view only the `Fixes`/`Closes` lines close."""
    closing = {c["number"] for c in cited if c["kind"] in ("fixes", "closes")}
    if view is None:
        return closing, []
    owed, held, partial = view
    closing -= held  # #8749: an issue held for a later part or step is never closed, whatever line cites it
    named = {c["number"] for c in cited}
    hit = owed & named  # #9192: of several step issues, when a commit cites one of them an uncited one (a joined part 2) stays open
    step_owned = hit if len(owed) > 1 and hit else owed
    owned = {c["number"] for c in cited if c["kind"] == "part of"} | step_owned
    if not partial:
        closing |= owned - held
    return closing, [{"kind": "owed", "number": n, "rest": "", "commit": c} for n in sorted(owed - named) for c in commits]


def behaviour_issues(root, commits: list[dict]) -> list[dict]:
    """#8622: `behaviour` entries for the issues whose owning bullets a `Behaviour:` trailer of these commits names, whatever numbers
    the commits cite: a step issue is done when the bullets it owns are, and its commits often cite only older sub-issue numbers.
    One entry per issue and commit naming one of its bullets; `update_issues` decides each through `closure.decide`."""
    own = closure.owning(root)
    out = []
    for c in commits:
        ids = set(BEHAVIOUR_ID.findall(c.get("message", "")))
        out += [{"kind": "behaviour", "number": n, "rest": "", "commit": c} for n, bs in sorted(own.items()) if ids & {b for b, _ in bs}]
    return out


OPEN_TAG = re.compile(r"^--\s+`([^`]+)`\s+\**\[(GAP|PARTIAL|PROPOSED|BROKEN)\]")
DONE_TAG = re.compile(r"^\+-\s+`([^`]+)`\s+\**\[(OK|BUILT)\]")


def untrailed_spec_flips(repo, commits: list[dict]) -> list[tuple[str, str]]:
    """#8622 (4): [(short sha, behaviour id)] of the spec bullets a commit turns from an open tag to [OK]/[BUILT] without a
    `Behaviour: <id>` trailer naming them: the landing's issue closer reads only the trailers."""
    out = []
    for c in commits:
        diff = _git(repo, "show", "--format=", "-U0", c["sha"], "--", str(SPECS)).stdout.splitlines()
        was = {m.group(1) for ln in diff if ln.startswith("-") and (m := OPEN_TAG.match(ln))}
        now = {m.group(1) for ln in diff if (m := DONE_TAG.match(ln))}
        named = set(BEHAVIOUR_ID.findall(c["message"]))
        out += [(c["sha"][:7], i) for i in sorted((was & now) - named)]
    return out


def untrailed_spec_flips_message(repo, commits: list[dict]) -> str:
    """#8649: the refusal text of the spec-clean rule ('' when clean): the landing's step and the lane's ready check say the same words."""
    bad = untrailed_spec_flips(repo, commits)
    return ("a commit flips a spec bullet to [OK]/[BUILT] without a `Behaviour: <id>` trailer: " + ", ".join(f"{c} {i}" for c, i in bad)) if bad else ""


STEP_HEAD = re.compile(r"^#### Step (\d+\.\d+)")
TEST_NAME = re.compile(r"[\w.:/-]+")


def _flipped(repo, c: dict) -> set[str]:
    """The behaviour ids a commit turns from an open tag to [OK]/[BUILT] in a spec."""
    diff = _git(repo, "show", "--format=", "-U0", c["sha"], "--", str(SPECS)).stdout.splitlines()
    return {m.group(1) for ln in diff if ln.startswith("-") and (m := OPEN_TAG.match(ln))} & {m.group(1) for ln in diff if (m := DONE_TAG.match(ln))}


def _step_blocks(text: str):
    """[(step number, behaviour ids, [done-when names])] of a spec's `#### Step N.M` blocks (the template's `- Behaviours:` / `- Done when:` lines)."""
    out, cur = [], None
    for ln in text.split("\n"):
        if m := STEP_HEAD.match(ln):
            cur = (m.group(1), set(), [])
            out.append(cur)
        elif ln.startswith("#"):
            cur = None
        elif cur and (b := re.match(r"^(?:- )?Behaviours?:\s*(.*)", ln.strip())):
            cur[1].update(re.findall(r"`([a-z][a-z0-9-]*(?:\.[a-z0-9-]+)+)`", b.group(1)))
        elif cur and (d := re.match(r"^(?:- )?Done when:\s*(.*)", ln.strip())):
            cur[2].extend(m2.group(0) for t in d.group(1).split(",") if (m2 := TEST_NAME.search(t.replace("`", ""))))
    return out


def done_when_missing(repo, commits: list[dict], rev: str = "HEAD") -> list[tuple[str, str, str]]:
    """#8649: [(spec file, step number, test name)] a flipped behaviour's step names in `Done when:` that the tree at `rev` lacks: a test
    file (by name) or a test function (`Class.test_x` is looked up as `test_x`), found by grep."""
    flipped = set().union(*(_flipped(repo, c) for c in commits)) if commits else set()
    if not flipped:
        return []
    out, files = [], _git(repo, "ls-tree", "-r", "--name-only", rev).stdout.split()
    for spec in (f for f in files if f.startswith(f"{SPECS}/") and f.endswith(".md")):
        text = _git(repo, "show", f"{rev}:{spec}").stdout
        if "Done when" not in text:
            continue
        for num, ids, names in _step_blocks(text):
            if not ids & flipped:
                continue
            for name in names:
                leaf = name.rsplit("::", 1)[-1].rsplit(".", 1)[-1] if not name.endswith((".py", ".swift")) else name
                if name.endswith((".py", ".swift")):
                    found = any(f == name or f.endswith("/" + Path(name).name) for f in files)
                else:
                    found = _git(repo, "grep", "-q", "-F", "-e", leaf, rev, "--", ":!" + str(SPECS), ":!docs").returncode == 0
                if not found:
                    out.append((spec, num, name))
    return out


def done_when_missing_message(repo, commits: list[dict], rev: str = "HEAD") -> str:
    """#8649: the refusal text of the Done-when check ('' when clean), in the spec-clean rule's style: the landing and the lane's ready check say the same words."""
    bad = done_when_missing(repo, commits, rev)
    return ("a commit flips a spec behaviour to [OK]/[BUILT] but a test its step's `Done when:` names is not on the branch: " + ", ".join(f"Step {n} ({Path(f).name}) {t}" for f, n, t in bad)) if bad else ""


def visible_issues(gh: str, numbers, files: list[str], personal: set[int] | None = None) -> set[int]:
    """Owner ruling 2026-12-17: the issues the person sees (label `from-user`, or the range changes a Swift file, or a spec file citing
    the number has a "What the person sees" part) close with the release that carries them; the rest close on landing. A gh that cannot
    say makes the issue visible: when unsure, it is (b). `personal`, when given, is filled with the ones visible by label or spec alone, not by
    the range's Swift files (#9180: a builder-only landing may close the rest).""" 
    from fichero_builder import release_issues
    swift = any(f.endswith(".swift") for f in files)
    sees = release_issues.visible_numbers()
    out = set()
    for n in numbers:
        try:
            names = _gh(gh, "issue", "view", str(n), "--json", "labels", "--jq", ".labels[].name").split()
        except Red:
            out.add(n)
            if personal is not None:
                personal.add(n)
            continue
        if "from-user" in names or n in sees:
            out.add(n)
            if personal is not None:
                personal.add(n)
        elif swift:
            out.add(n)
    return out


def _earlier_files(root, said: str) -> list[str]:
    """The files of the commits earlier landing comments on an issue name by short sha (a sha git does not know is skipped); [] when none.
    An issue with no earlier landing gives []."""
    from fichero_builder import release_issues
    out: list[str] = []
    for sha in sorted(set(re.findall(r"\b[0-9a-f]{7}\b", said))):
        r = _git(root or release_issues.ROOT, "show", "--name-only", "--format=", sha)
        if r.returncode == 0:
            out += r.stdout.split()
    return out


def update_issues(gh: str, cited: list[dict], branch: str, sha: str, closes: set[int] | None = None, visible: set[int] = frozenset(), train: str = "",
                  root=None, personal: set[int] = frozenset(), open_after: set[int] | None = None) -> list[str]:
    """One comment per cited issue per landing (sha, what landed, its tests; every citing commit in it): `Fixes`/`Closes`
    close or label as below, `Part of` comments (or closes, when it is in `closes`), `Already built`
    comments the proving test and labels the issue manager-check. A commit whose short sha an earlier comment on the issue already
    names is not cited again (#7186: a landing's range once re-included old commits); an issue with nothing new is left alone.

    #8414: every issue goes through `closure.decide`: a held label (manager-check, owner-test, old needs-your-test) is never commented, labelled or closed; one in `closes` closes
    (the commits, the evidence, the train) only when every spec bullet under `root` naming it as primary is [OK]/[BUILT] (a
    `Behaviour:` trailer of this landing counts as [OK]), else one comment says what remains; one in `visible` gets manager-check
    when complete and no comment. #9180: an issue not in `personal` (a `from-user` label or a "What the person sees" owner, from
    `visible_issues`) whose landed commits, and those earlier landing comments name, touch only builder paths is not visible work: it closes. `closes` None: every `Fixes`/`Closes` issue.
    #8751: `open_after`, when given, collects every issue in `closes` that this call did not close (held, labelled, or only commented on)."""
    done = []
    note = f"landed on {branch} at {sha[:7]}" + (f" (train {train})" if train else "")
    if closes is None:
        closes = {c["number"] for c in cited if c["kind"] in ("fixes", "closes")}
    by_issue: dict[int, list[dict]] = {}
    for c in cited:
        by_issue.setdefault(c["number"], []).append(c)
    labels = []  # `gh issue edit --add-label` fails on a label the repo lacks: made once, before the first edit, never for an issue left alone

    def label(n: int, name: str) -> None:
        if not labels:
            try:
                steps.ensure_labels(gh, ["landed", closure.HOLD_LABEL])
            except steps.Refused as e:
                raise Red(str(e)) from None
            labels.append(name)
        _gh(gh, "issue", "edit", str(n), "--add-label", name)
    flipped = {b for c in cited for b in BEHAVIOUR_ID.findall(c["commit"].get("message", ""))}
    own = closure.owning(root, flipped)
    for n, cs in by_issue.items():
        try:
            said = _gh(gh, "issue", "view", str(n), "--json", "comments", "--jq", ".comments[].body")
        except Red as e:
            if not GONE.search(str(e)):
                raise
            done.append(f"WARNING #{n} does not resolve to an issue: not commented, the landing stands")  # #7817: pushed is landed, never refused
            continue
        if not (cs := [c for c in cs if c["commit"]["sha"][:7] not in said]):
            done.append(f"#{n} already names these commits: not commented again")
            continue
        kinds = {c["kind"] for c in cs}
        body = f"{note}: " + "; ".join(_what(c["commit"]) for c in cs)
        have = _gh(gh, "issue", "view", str(n), "--json", "labels", "--jq", ".labels[].name").split()
        builder = (closure.builder_only(f for c in cs for f in c["commit"].get("files", [])) and n not in personal
                   and (not (before := _earlier_files(root, said)) or closure.builder_only(before)))  # #9180: never over visible work, nor over earlier parts that touched the app
        unchecked = closure.unchecked_items(_gh(gh, "issue", "view", str(n), "--json", "body", "--jq", ".body")) if builder and n in closes else 0
        d = closure.decide(labels=have, closing=n in closes, visible=n in visible, sha=sha, train=train, said=said, behaviours=own.get(n, []),
                           builder=builder, unchecked=unchecked, bug="type:bug" in have,
                           test=", ".join(sorted({t for c in cs for t in c["commit"]["tests"]})))
        if open_after is not None and (d.action != "close" and n in closes):
            open_after.add(n)
        if d.action == "hold":
            done.append(f"#{n} held: " + (f"{next(lab for lab in closure.HOLD_LABELS if lab in have)} closes only with the owner's tick" if set(closure.HOLD_LABELS) & set(have) else "the person sees it, or what remains is already commented"))
        elif d.action == "close":
            _gh(gh, *closure.close_argv(n, d, comment=body))
            done.append(f"#{n} closed: {note}")
        elif d.action == "label-test":
            label(n, closure.HOLD_LABEL)
            done.append(f"#{n} labelled {closure.HOLD_LABEL} (the person sees it: only the owner closes it): {note}")
        elif kinds == {"already built"}:
            tests = ", ".join(c["rest"] for c in cs if c["rest"]) or "(none named)"
            _gh(gh, "issue", "comment", str(n), "--body", f"already built; the test that proves it: {tests} ({note})")
            label(n, closure.HOLD_LABEL)
            done.append(f"#{n} already built, labelled {closure.HOLD_LABEL}")
        else:
            _gh(gh, "issue", "comment", str(n), "--body", f"{body} | {d.comment}" if d.comment else body)
            done.append(f"#{n} " + (f"left open: {d.comment}" if d.comment else f"comment: {note}"))
    return done



def unfolded_proposals(root, rows: list[dict]) -> list[dict]:
    """The `spec-ok-proposed` rows whose spec line in `root` still has an open tag: the flips no batch has folded in yet."""
    out, seen = [], set()
    for r in rows:
        if r.get("event") != "spec-ok-proposed" or (r.get("file"), r.get("id")) in seen:
            continue
        seen.add((r.get("file"), r.get("id")))
        f = Path(root) / str(r.get("file", ""))
        m = re.search(r"(?m)^- `" + re.escape(str(r.get("id", ""))) + r"` \**(\[[A-Z]+\])", f.read_text()) if f.is_file() else None
        if m and m.group(1) in OPEN_TAGS:
            out.append(r)
    return out

def bullet_spans(lines: list[str]) -> list[tuple[str, range]]:
    """[(id, the 0-based line indexes of its bullet)] of a spec's behaviour bullets: a `- `id` ` line and the lines after it indented two spaces."""
    out = []
    for k, ln in enumerate(lines):
        if m := re.match(r"^- `([^`]+)` ", ln):
            end = k + 1
            while end < len(lines) and lines[end].startswith("  "):
                end += 1
            out.append((m.group(1), range(k, end)))
    return out


def mark_specs_ok(root, commits: list[dict], write: bool = True) -> list[dict]:
    """A behaviour id on a landed commit's `Behaviour: <id>` trailer line: its spec line's open tag becomes [OK], and the commit's test
    files are named on the line when it names none. [{file, id, tests}] of the lines changed (`write=False`: would change)."""
    wanted: dict[str, list[str]] = {}
    for c in commits:
        for bid in BEHAVIOUR_ID.findall(c["message"]):
            wanted.setdefault(bid, []).extend(t for t in c["tests"] if t not in wanted.get(bid, []))
    changed = []
    if not wanted:
        return changed
    for p in sorted((Path(root) / SPECS).rglob("*.md")):
        lines = p.read_text().split("\n")
        hit = False
        for bid, span in bullet_spans(lines):
            k, end = span.start, span.stop
            ln = lines[k]
            m = re.match(r"^- `([^`]+)` \**(\[[A-Z]+\])", ln)
            if not m or bid not in wanted or m.group(2) not in OPEN_TAGS:
                continue
            tests = wanted[m.group(1)]
            ln = ln.replace(m.group(2), "[OK]", 1)
            if tests and not re.search(r"\bTests?\b|test_", "\n".join(lines[k:end])):
                ln += " Tests: " + ", ".join(f"`{t}`" for t in tests)
            lines[k] = ln
            hit = True
            changed.append({"file": p.relative_to(root).as_posix(), "id": m.group(1), "tests": tests})
        if hit and write:
            p.write_text("\n".join(lines))
    return changed


def main(a) -> int:
    rules = Path(a.root) / "harness.toml"
    pushed, cited = False, []
    if problem := land_tool.journal_problem(journal.path()):  # before any row: it allows the push and names what `scratch` removes
        print(f"REFUSED (journal): {problem}", file=sys.stderr)
        return 1

    def row(step: str, ok: bool, detail: str) -> None:
        journal.append("landed", sha=a.sha, step=step, ok=ok, detail=detail, **({"base": base} if step == "refresh" else {}))

    def step(name: str, fn) -> bool:
        try:
            detail = fn()
        except (Red, RuntimeError, OSError, ValueError, KeyError) as e:  # a refusal is a row and a line, never a traceback
            row(name, False, str(e))
            print(f"REFUSED ({name}): {e}", file=sys.stderr)
            return False
        row(name, True, detail or "ok")
        return True

    try:
        if problems := check_tool.rules_problems(a.root):  # the same refusal the land gate gives: one rules file, one answer
            raise ValueError("; ".join(problems))
        doc = tomllib.loads(rules.read_text())
        land = doc["land"]
        branch, pinned_dir = land["branch"], Path(land.get("pinned_dir", ""))
        repo = a.repo or doc.get("check", {}).get("engine_repo", "")
        j = jail.load(a.root)
        if not repo:
            raise ValueError("no --repo and no [check].engine_repo in the rules file")
        if not pinned_dir.is_absolute():
            raise ValueError(f"[land].pinned_dir {str(pinned_dir)!r} must be an absolute path (a relative one lands inside the repo)")
        if j is None or not j.user or not j.workroot:
            raise ValueError("no [jail] user and workroot in the rules file: the jail root has nowhere to be refreshed")
    except (OSError, ValueError, KeyError, tomllib.TOMLDecodeError) as e:
        row("rules", False, str(e))
        print(f"REFUSED (rules file): {e}", file=sys.stderr)
        return 1
    # one full sha for every comparison: a short one typed never matches a check row's head (manager 2026-11-02)
    sha = _git(repo, "rev-parse", "--verify", "--end-of-options", f"{a.sha}^{{commit}}").stdout.strip()
    if not sha:
        row("sha", False, f"{a.sha!r} is not a commit in {repo}")
        print(f"REFUSED (sha): {a.sha!r} is not a commit in {repo}", file=sys.stderr)
        return 1
    a.sha = sha
    # the engine repo's local land branch can lag origin, and a check or review made over origin/<branch> is the same batch:
    # the verdict and the check row may be over either base (manager 2026-11-02)
    _git(repo, "fetch", "-q", "origin")
    bases = list(dict.fromkeys(x for x in (land_tool.resolve_branch(repo, branch),
                                           _git(repo, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}^{{commit}}").stdout.strip()) if x))

    def verdict():  # without --verdicts: the stores under --state (`builder work` and the queue write verdicts-<name>.json there)
        stores = [Path(a.verdicts)] if a.verdicts else sorted(journal.STATE.glob("verdicts*.json"))
        stops = []
        for store in stores:
            for b in bases:
                if not (stop := land_tool.unreviewed(repo, branch, sha, store, base=b)):
                    return f"READY for the exact range in {store}"
            stops += stop
        raise Red("no READY verdict: " + ("; ".join(stops) or f"no verdict store under {journal.STATE}"))

    train_rows: list = []
    fate: dict = {}  # what the issues step decided: the queue view, the issues it closes, the ones the person sees

    def train_verdict():  # the merge train's row is the verdict and the check: a cleared step is never checked or reviewed again
        rows = [r for r in journal.read() if r.get("event") == "train" and r.get("id") == a.train and r.get("candidate")]
        train_rows[:] = rows
        if not rows or a.train_step not in (rows[-1].get("landed") or []):
            raise Red(f"no train row {a.train} that lands {a.train_step}")
        cand = rows[-1]["candidate"]  # the clearance is for the heads the train merged: another sha of the step was never checked (#8740)
        if _git(repo, "merge-base", "--is-ancestor", sha, cand).returncode:
            raise Red(f"{sha[:9]} was not cleared by {a.train}: its candidate {cand[:9]} does not contain it")
        return f"cleared by {a.train} (its candidate {rows[-1]['candidate'][:9]})"

    def train_merge():  # the head merged onto the land branch as it is now: the train's order, or a branch that moved since
        nonlocal sha, base
        from fichero_builder import train
        _ok(_git(repo, "fetch", "-q", "origin"), "fetch origin")
        tip = _git(repo, "rev-parse", f"refs/remotes/origin/{branch}").stdout.strip()
        # the range this landing adds is tip..merge: the step's old fork point would sweep in every step landed since, and their
        # issues would be commented on (or closed) again at each landing (#7186: one commit's comment posted 8 times)
        base = tip
        cand = (train_rows[-1].get("candidate") or "") if train_rows else ""
        for line in (_git(repo, "rev-list", "--parents", "--merges", cand).stdout.splitlines() if cand else []):
            m, *parents = line.split()
            if parents[:2] == [tip, sha]:  # the train's own merge of this step, onto exactly this tip: its re-baked identity included
                sha = m
                return f"the train's merge {m[:9]} onto origin/{branch} as it is"
        merged, bad = train.git_merge(repo, f"refs/remotes/origin/{branch}", [sha], f"refs/train/{a.train}-land-{sha[:9]}")
        if bad:
            raise Red("TRAIN MERGE CONFLICT\n" + bad[sha])  # queue.TRAIN_CONFLICT: the step goes back
        sha = merged
        return f"merged onto origin/{branch} as {sha[:9]}"

    def check_row():
        row_ = next((r for b in bases if (r := land_tool.green_row(journal.read(), sha, b))), None)
        if row_ is None:
            raise Red(f"no green `builder check` row over {branch}..{sha[:9]} in {journal.path()}")
        return "green check row" + (" (a maintainer batch)" if row_.get("maintainer") else "")

    def fast_forward():
        _ok(_git(repo, "fetch", "-q", "origin"), "fetch origin")
        if _git(repo, "merge-base", "--is-ancestor", f"refs/remotes/origin/{branch}", sha).returncode:
            raise Red(f"{sha[:9]} is not a fast-forward of origin/{branch}: rebase the lane and check again")
        return f"fast-forward of origin/{branch}"

    def boundary():
        if hits := land_tool.boundary(repo, base, sha, list(land.get("boundary", land_tool.DEFAULT_BOUNDARY))):
            raise Red("the public boundary: " + "; ".join(hits))
        return "clear"

    def push():
        nonlocal pushed
        if not a.push:
            return "not pushed (no --push)"
        r = _git(repo, "push", "-q", "origin", f"{sha}:refs/heads/{branch}")
        if r.returncode and _git(repo, "fetch", "-q", "origin").returncode == 0 and \
                _git(repo, "merge-base", "--is-ancestor", sha, f"refs/remotes/origin/{branch}").returncode == 0:
            pushed = True  # 12-18 15:55: "RPC failed; curl 16 ... HTTP2 framing", yet the push had gone through: origin has it, it landed
            return f"pushed {sha[:9]} to origin/{branch} (the push errored, but origin has it: {(r.stderr or r.stdout).strip()[-120:]})"
        _ok(r, "push")
        pushed = True
        return f"pushed {sha[:9]} to origin/{branch}"

    def on_origin():
        _ok(_git(repo, "fetch", "-q", "origin"), "fetch origin")  # a push by hand counts; nothing below may run for a sha origin lacks
        if _git(repo, "merge-base", "--is-ancestor", sha, f"refs/remotes/origin/{branch}").returncode:
            raise Red(f"{sha[:9]} is not on origin/{branch}: nothing is pinned, removed or closed for it; push by hand or run again with --push")
        return f"on origin/{branch}"

    def refresh():
        _ok(_git(repo, "fetch", "-q", "origin"), "fetch origin")
        if _git(repo, "merge-base", "--is-ancestor", f"refs/heads/{branch}", f"refs/remotes/origin/{branch}").returncode:
            raise Red(f"the engine repo's {branch} is not behind origin/{branch}: not touched")
        _ok(_git(repo, "update-ref", f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"), "update-ref")
        return f"{branch} = origin/{branch} ({_git(repo, 'rev-parse', '--short', branch).stdout.strip()})"

    def pinned():
        try:  # it removes every other pinned copy, which another lane's running check may be reading: never wait for that check
            with contextlib.ExitStack() as held:  # every ladder slot (speed 3: two checks may run at once)
                for slot in journal.ladder_slots_known():
                    held.enter_context(journal.Lock(slot, wait=False))
                return pin(repo, sha, pinned_dir)
        except BlockingIOError:
            return pin(repo, sha, pinned_dir, keep_others=True) + " (the older pinned copies kept: a check holds the ladder)"

    def jail_root():
        q, g = shlex.quote, shlex.quote(land_tool.GIT)
        # a local file equal to what lands is dropped first (a hand edit the landing now carries aborted the merge, 2026-11-02);
        # any other local edit stays and the merge refuses, naming it: never discarded. A failed fetch stops here: the merge
        # would take the FETCH_HEAD an earlier fetch left (review 2026-11-02)
        same = (f'{{ {g} -C root diff --name-only; {g} -C root ls-files --others --exclude-standard; }} | while IFS= read -r f; do '
                f'[ "$({g} -C root hash-object -- "$f")" = "$({g} -C root rev-parse -q --verify "FETCH_HEAD:$f" 2>/dev/null)" ] && '
                f'{{ {g} -C root checkout -q -- "$f" 2>/dev/null || rm -f -- "root/$f"; }}; done; ')
        return _ok(as_worker(j, f"{g} -C root fetch -q origin {q(branch)} || exit 1; {same}{g} -C root merge -q --ff-only FETCH_HEAD"), "jail root") or "root fast-forwarded"

    def scratch():  # never this landing's own worktree at once: a grace period, a patch, `git worktree remove` (#6204)
        grace = float(land.get("worktree_grace_hours", 36))
        done = sweep(lambda script: as_worker(j, script), "root", f"origin/{branch}", grace, f"{j.workroot}/.removed", live_worktrees())
        kept = "worktree kept: a lane's session is still working in it; " if a.keep_worktree else ""
        return kept + ("; ".join(done) or f"nothing past the {grace:g} h grace period")

    def spec_clean():
        if a.no_issues:
            return "skipped (--no-issues)"
        if why := untrailed_spec_flips_message(repo, commits_of(repo, base, sha)) or done_when_missing_message(repo, commits_of(repo, base, sha), sha):
            raise Red(why)
        would = sorted({ch["file"] for ch in mark_specs_ok(a.root, commits_of(repo, base, sha), write=False)})
        status = {f: _git(a.root, "status", "--porcelain", "--", f) for f in would}
        if unread := [f for f, r in status.items() if r.returncode]:
            raise Red(f"the state of a spec file this landing would edit could not be read: {', '.join(unread)}")
        if dirty := [f for f, r in status.items() if r.stdout.strip()]:
            raise Red(f"a spec file this landing would edit has uncommitted changes: {', '.join(dirty)}")
        return "; ".join(would) or "no spec line to edit"

    def issues():
        cited[:] = cited_issues(repo, base, sha)
        if a.no_issues:
            return "skipped (--no-issues)"
        commits = commits_of(repo, base, sha)
        view = queue_view(getattr(a, "lane", "") or "", getattr(a, "step", "") or getattr(a, "train_step", "") or "")
        closes, owed = closes_on_landing(cited, view, commits)
        owed += [e for e in behaviour_issues(a.root, commits) if e["number"] not in {c["number"] for c in cited}]  # #8622
        closes |= {e["number"] for e in owed if e["kind"] == "behaviour"}
        personal: set[int] = set()
        fate["open_after"] = open_after = set()
        fate.update(view=view, closes=closes, visible=visible_issues(a.gh, sorted(closes), [f for c in commits for f in c["files"]], personal))
        cited.extend(owed)
        return "; ".join(update_issues(a.gh, cited, branch, sha, closes, fate["visible"], getattr(a, "train", "") or "", a.root, personal, open_after)) or "no issue cited"

    def specs():
        # manager 2026-11-04: never a write into the loop's root (twice its tree was left dirty with [OK] flips origin had not taken,
        # and refresh_live then refused to follow origin); each flip is a `spec-ok-proposed` row the lane folds into its next batch
        if a.no_issues:
            return "untouched"
        changed = mark_specs_ok(a.root, commits_of(repo, base, sha), write=False)
        for ch in changed:
            journal.append("spec-ok-proposed", lane=getattr(a, "lane", "") or "", sha=sha, **ch)
        return ("proposed, not written (the lane folds them in): " + "; ".join(f"{ch['file']}: `{ch['id']}` [OK]" for ch in changed)) if changed else "no behaviour line named"

    def plan_specs():
        """#8649 step 25.2: each spec this landing changed is synced to its step issues; a failure is a row and a message, never a red landing (the push is done)."""
        if a.no_issues:
            return "skipped (--no-issues)"
        from fichero_builder import plan_sync
        from fichero_builder.steps import Refused
        out = []
        for f in sorted({f for c in commits_of(repo, base, sha) for f in c["files"] if f.startswith("docs/contributor_manual/specs/") and f.endswith(".md")}):
            try:
                text = _git(repo, "show", f"{sha}:{f}").stdout
                r = plan_sync.run(f, gh=a.gh, cwd=a.root, text=text) if "#### Step " in text else None
            except (Refused, ValueError, OSError) as e:
                journal.append("plan-sync", spec=f, action="failed", why=str(e)[:300])
                out.append(f"{f}: not synced ({str(e)[:120]})")
                continue
            out.append(f"{f}: {len(r['issues'])} steps" if r else f"{f}: no steps")
        return "; ".join(out) or "no spec changed"

    # a rerun after a red step past the refresh: the local branch has moved, so the range is empty and only the first run's base names it
    earlier = [r for r in journal.read() if r.get("event") == "landed" and r.get("sha") == sha]
    resume = None if any(r.get("step") == "done" for r in earlier) else next((r for r in earlier if r.get("step") == "refresh" and r.get("ok") and r.get("base")), None)
    pushed = any(r.get("step") == "push" and r.get("ok") and str(r.get("detail")).startswith("pushed") for r in earlier) if resume else False
    # the range: over origin's branch as fetched above, BEFORE the local one is refreshed; the local branch lags origin (trains and hand
    # pushes move origin), and its older merge-base re-cited commits that landed long ago (#7186)
    base = resume["base"] if resume else _git(repo, "merge-base", f"refs/remotes/origin/{branch}", sha).stdout.strip()
    steps = [("verdict", verdict), ("check-row", check_row), ("fast-forward", fast_forward), ("boundary", boundary), ("spec-clean", spec_clean), ("push", push), ("on-origin", on_origin),
             # the push is the landing: its issues close at once, so a refresh that fails never loses them (manager 2026-11-02)
             ("issues", issues), ("refresh", refresh), ("pinned", pinned), ("jail-root", jail_root), ("scratch", scratch), ("specs", specs), ("plan-sync", plan_specs)]
    if getattr(a, "train", ""):
        steps = [("train", train_verdict), ("train-merge", train_merge), *steps[3:]]
    if resume:
        steps = steps[[n for n, _ in steps].index("refresh") + 1:]
    journal.append("activity", kind="land", key=f"land {sha[:9]}", state="start")
    for name, fn in steps:
        if not step(name, fn):
            journal.append("activity", kind="land", key=f"land {sha[:9]}", state="end", ok=False, failed=name)
            return 1
    journal.append("activity", kind="land", key=f"land {sha[:9]}", state="end", ok=True)
    closing = fate.get("closes") if "closes" in fate else {c["number"] for c in cited if c["kind"] in ("fixes", "closes")}
    owed = {c["number"] for c in cited if c["kind"] != "already built"}
    left_open = sorted({c["number"] for c in cited} - (closing - fate.get("open_after", set())))  # a row, not a close: nothing is silently left (owner ruling)
    # #8090: an owed issue still open with no later step queued for it is a row and an alert, never silent
    view = fate.get("view")
    stuck = sorted(owed - (closing - fate.get("open_after", set())) - (view[1] if view else set())) if not (view and view[2]) else []
    if stuck and not a.no_issues:
        why = "owed issues left open by the landing, with no later step queued for them: " + ", ".join(f"#{n}" for n in stuck)
        journal.append("left-open", sha=sha, issues=stuck, detail=why)
        from fichero_builder import queue
        queue.alert(getattr(a, "lane", "") or "-", "land", f"{why} (landed {sha[:9]})", str(journal.path()), [], issues=stuck)
    # the history headline: a commit is code when it changes a file outside docs/ (a spec or docs commit is not; a merge lists no file)
    code = sum(any(not f.startswith("docs/") for f in c["files"]) for c in commits_of(repo, base, sha))
    journal.append("landed", sha=sha, step="done", ok=True, branch=branch, pushed=pushed, detail="landed",
                   issues=sorted({c["number"] for c in cited}), left_open=left_open, code_commits=code)
    print(f"landed {sha[:9]} on {branch}" + (" (pushed)" if pushed else " (not pushed)"))
    if left_open:
        print("left open: " + ", ".join(f"#{n}" for n in left_open))
    return 0
