"""local.queue.nothing-stays-parked (owner 2026-12-12: 205 parked steps, 27 lane worktrees with unlanded commits, nobody looking).
Hourly, on its own thread (never the tick), every parked or blocked step gets one of:
- landed: its commits are on the land branch by patch (`git cherry`), or merging its head changes nothing there -> marked landed (the
  cursor's step) or dropped with that reason, its alerts closed; a lane with nothing else open loses its worktree and branch, its
  unlanded commits bundled first under state/worktree-backups/.
- rule: its alert is one a rule answers (RULES) -> retried, with what the rule attaches.
- escalate: fix rounds spent -> one more round on the next model up, every finding attached.
- spec: anything else -> a reviewer session answers from the specs and names the line; when no spec answers, a spec step is queued for a
  spec writer and the step waits for it (`waits_spec`), then is retried with its answer.
- #8491: landed by its issues, revived by a newer ruling, a tool block retried per land-branch tip; an owner question goes on the
  batched manager/owner-list.md (rewritten each sweep); a lost step is queued again while its issues are open. One counts row a sweep.
A lane with no open step whose worktree has commits the land branch lacks is an orphan: a land step is queued for it.
A step in any other state (sent, checking, reviewing, train, ...) is never touched: `classify` leaves it, and each act re-judges the
state under the queue lock. Each act is one `sweep-parked` row."""
from __future__ import annotations

import json
import re
import subprocess
import threading
import time
from pathlib import Path

from fichero_builder import answer_session, client, issue_reconcile, jail, journal, landed, models, queue, waiting

OURS = ("parked", "blocked")  # the only states the sweeper acts on
CLOSED = ("landed", "closed-out")
EVERY_S = 3600
MARKER = "sweep-parked.last"
OWNER_LIST = "owner-list.md"  # under manager/: rewritten whole each sweep (#8491)
SPEC_LANE = "spec-answers"
MAX_COSTLY = 20  # ponytail: retries, escalations and reviewer sessions one sweep starts; the rest wait an hour. A budget in harness.toml if 20 is wrong
UP = {"haiku": "sonnet", "sonnet": "opus"}
ISSUES = "sweep-issues.json"  # issue -> {"open", "at"}: gh's answer for a lost step's issue; a closed one is never asked again (#8491 review)
OPEN_TTL_S = 6 * 3600  # an open answer is asked again after this long
THREAD: list = [None]
# (rule, pattern over the alert's text and the step's why, what the retry is told). ponytail: in code like queue.AUTO_RULES; an
# [alerts] table in harness.toml when a rule has to change without a landing. "No commits over the land branch" is the landed path.
RULES = (
    ("stale-train-red", re.compile(r"the merge train \S+ is red", re.I), "findings"),
    ("train-findings", re.compile(r"need\w*\b.{0,60}\b(?:train|failure)\b.{0,30}\b(?:message|findings|output|log)", re.I), "findings"),
    ("missing-file", re.compile(r"\b(?:brief|tool|file|interpreter)\b.{0,80}(?:not found|missing|does not exist|no such file)|no such file", re.I), "paths"),
)


def classify(step: dict, facts: dict) -> str:
    """What the sweeper does with one step: leave | landed | retry-spec | revive | tool | rule | escalate | spec. Pure: `facts` holds
    held (a person's park or hold), landed (by its head or its issues), spec ('' | waiting | landed), ruled (a ruling newer than the
    set-aside), tool (a tool block the land branch moved past), owner (an owner question), rule (its name), spent (fix rounds spent and a model above), tried (what
    the sweeper already did for this step: each of rule and escalate happens once)."""
    if step.get("state") not in OURS or facts.get("held"):
        return "leave"
    if facts.get("landed"):
        return "landed"
    if facts.get("spec"):
        return "leave" if facts["spec"] == "waiting" else "retry-spec"
    for fact, action in (("ruled", "revive"), ("tool", "tool"), ("owner", "owner")):  # #8491: each is once by its own clock (the ruling's, the tip's)
        if facts.get(fact):
            return action
    tried = facts.get("tried") or ()
    for fact, action in (("rule", "rule"), ("spent", "escalate")):
        if facts.get(fact) and action not in tried:
            return action
    return "spec"


def _git(tree, *args, **kw):
    return subprocess.run(["git", "-c", "safe.directory=*", "-c", "user.name=builder", "-c", "user.email=builder@localhost", "-C", str(tree), *args],
                          capture_output=True, text=True, **kw)


def head_of(s: dict) -> str:
    return s.get("head") or s.get("checked_head") or s.get("red_head") or ""


def is_landed(tree: str, branch: str, head: str, empty_ok: bool = False) -> bool:
    """Every commit of `head` is on origin/<branch> by patch (`git cherry`), or merging it there changes nothing (a squash landing).
    No recorded head (a step that never said DONE) is never landed, nor, unless `empty_ok` (an external lane, or a finished
    lane's tree), a head with no commits over origin: a worker step with no commits is never landed (queue.py, #6589)."""
    if not head or not Path(tree).is_dir():
        return False
    if not empty_ok and _git(tree, "rev-list", "--count", f"origin/{branch}..{head}").stdout.strip() == "0":
        return False
    if queue.missing(tree, branch, head) == 0:
        return True
    merged = _git(tree, "merge-tree", "--write-tree", f"origin/{branch}", head)
    return merged.returncode == 0 and merged.stdout.strip() == _git(tree, "rev-parse", f"origin/{branch}^{{tree}}").stdout.strip() != ""


def issue_landed(tree: str, branch: str, issues: list, since: float | None) -> str:
    """#8491: when every issue the step owes has a `Fixes`/`Closes` commit on origin/<branch> made after `since` (when it was queued),
    the newest such commit's sha; else ''."""
    shas = [_git(tree, "log", "-1", "--format=%H %ct", f"--since=@{int(since or 0)}", "-E", "-i",
                 f"--grep=^(Fixes|Closes):? #{int(n)}([^0-9]|$)", f"origin/{branch}").stdout.split() for n in issues]
    return max(shas, key=lambda x: int(x[1]))[0] if shas and all(shas) else ""


def held_step(lane: dict, s: dict) -> bool:
    """A person's hold: the lane is held, or the step was parked from the console. Nothing closes or moves such a step on its own."""
    return bool(lane.get("hold")) or str(s.get("why", "")).startswith("parked from the console")


def landed_at(lane: dict, s: dict, branch: str, since: float | None) -> str:
    """The sha at which a lane's step is already on origin/<branch>: its own head when every commit is there by patch (an external lane may
    have no commits of its own), else the newest Fixes/Closes commit for all its issues since `since`. '' for a held step or lane, or when it is
    not there; no `since` (a step that was never timed) never matches by issue."""
    if held_step(lane, s):
        return ""
    head = head_of(s)
    if is_landed(lane.get("worktree", ""), branch, head, empty_ok=lane.get("kind") == "external"):
        return head
    return issue_landed(lane.get("worktree", ""), branch, s.get("issues", []), since) if since is not None else ""


def issue_open(n: int, cache: dict, now: float, may_ask: bool) -> tuple[bool | None, bool]:
    """(is issue `n` open, None when unknown; did this ask gh). A cached closed answer stands for good, an open one for OPEN_TTL_S;
    past that gh is asked only when `may_ask` (the sweep's MAX_COSTLY budget has room)."""
    c = cache.get(str(n))
    if c and (not c["open"] or now - c["at"] < OPEN_TTL_S):
        return c["open"], False
    if not may_ask:
        return None, False
    st = issue_reconcile.read_issue(n)
    if st is not None:
        cache[str(n)] = {"open": bool(st[0]), "at": now}
    return (None if st is None else bool(st[0])), True


def ruled_since(lane_id: str, s: dict) -> bool:
    """#8491: a ruling for the step's lane or the builder was saved after the step was set aside (blocked, or parked)."""
    since = s.get("blocked_at") if s["state"] == "blocked" else s.get("entered_at")
    return waiting.rulings_mtime(lane_id) > (since or 0)


def kind_of(s: dict) -> tuple[str, str]:
    """(kind, question) of the step's `WAITING:` line, from its `waiting` or else its why."""
    return waiting.split(s.get("waiting") or str(s.get("why", "")).removeprefix("WAITING:").strip())


def tool_due(s: dict, tree: str, branch: str) -> bool:
    """#8491: the step's `WAITING:` kind is tool and origin/<branch> moved since its last tool retry (one retry per tip)."""
    if kind_of(s)[0] != "tool":
        return False
    tip = _git(tree, "rev-parse", f"origin/{branch}").stdout.strip()
    return bool(tip) and tip != s.get("tool_base")


def remove_tree(root, tree: str, branch: str) -> str:
    """A finished lane's worktree and branch go: commits origin/<branch> lacks by ancestry are bundled first under
    state/worktree-backups/, and without that bundle nothing is removed. The removal is the landing's sweep (a patch of
    uncommitted files first, `git worktree remove`, never rm). Returns what happened."""
    head, name = _git(tree, "rev-parse", "HEAD").stdout.strip(), _git(tree, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    ahead = _git(tree, "rev-list", "--count", f"origin/{branch}..HEAD")
    if not head or ahead.returncode:
        return f"kept: git cannot read {tree}"
    note = ""
    if ahead.stdout.strip() != "0":
        bundle = journal.STATE / "worktree-backups" / f"{Path(tree).name}-{head[:9]}.bundle"
        bundle.parent.mkdir(parents=True, exist_ok=True)
        r = _git(tree, "bundle", "create", str(bundle), f"origin/{branch}..HEAD")
        if r.returncode or not bundle.is_file() or _git(tree, "bundle", "verify", str(bundle)).returncode:
            return f"kept: no bundle of its {ahead.stdout.strip()} commit(s) ({r.stderr.strip()[-150:]})"
        note = f", bundle {bundle}"
    rc, out = landed.sweep_one(root, tree, ref=head)
    if rc:
        return f"kept: {out[-200:]}{note}"
    # the branch goes only when the repo's branch of that name is this very head: a jail tree's branch name can match an unrelated owner branch
    tip = _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}").stdout.strip() if name not in ("", "HEAD") else ""
    gone = tip == head and _git(root, "branch", "-D", name).returncode == 0
    return f"removed{', branch ' + name + ' deleted' if gone else ''}{note}"


def _set(lane_id: str, step: str, states: tuple, **fields) -> bool:
    """Fields on a step, only while it is in one of `states` (judged under the lock); a None value removes the field."""
    with journal.Lock("queue"):
        lanes = queue.load()
        s = next((s for x in lanes if x["id"] == lane_id for s in x["steps"] if s["step"] == step), None)
        if s is None or s["state"] not in states:
            return False
        for k, v in fields.items():
            s.pop(k, None) if v is None else s.__setitem__(k, v)
        queue.save(lanes)
    return True


def _retry(lane_id: str, s: dict, a: dict | None, note: str, action: str = "retry") -> bool:
    """The step runs again through the queue's own verbs: the alert's retry (or send-back) when it offers one, else unpark. Each
    refuses a step that is no longer parked or blocked."""
    if a and action in a.get("actions", ()):
        return queue.answer(a["id"], action, text=note, only=OURS)[0] == 0
    if a and "retry" in a.get("actions", ()):
        return queue.answer(a["id"], "retry", text=note, only=OURS)[0] == 0
    _set(lane_id, s["step"], ("blocked",), state="parked", blocked_at=None)  # never the console's park: its why would read as a person's, left forever
    noted = False
    if note and s.get("brief") and Path(s["brief"]).is_file():
        # the note goes on while the step is still parked: set after the unpark, the loop could start it first and lose the answer
        f = journal.STATE / f"retrynote-sweep-{lane_id}-{s['step']}.txt"
        f.write_text(Path(queue.brief_of(s)).read_text().rstrip("\n") + queue.OWNER_PATH.sub("<a path outside the jail>", f"\n\n{queue.RETRY_NOTE} {note}\n"))  # #8563
        noted = _set(lane_id, s["step"], ("parked",), resume_brief=str(f))
    if queue.reorder(lane_id, s["step"], "unpark"):
        if noted:
            _set(lane_id, s["step"], ("parked",), resume_brief=None)
        return False
    return True


def findings_of(lane_id: str, s: dict) -> str:
    """Every finding the step has: its fix rounds', the question file its last block wrote, its why."""
    rounds = "\n".join(f"round {i}: {f}" for i, f in enumerate(s.get("fix_findings") or [], 1))
    return "\n".join(x for x in (rounds, answer_session._read(journal.STATE / f"question-{lane_id}-{s['step']}.txt"), s.get("why", "")) if x)


def answer_from_specs(root, a: dict, s: dict, ask) -> tuple[str, str]:
    """One manager-role session over the question, the brief, the specs it cites and the rulings: (send-back | retry, the answer with
    its spec line) or ('none', what is missing)."""
    try:
        reply = answer_session.ask_role(ask, root, answer_session.prompt_of(root, a, s) + "\n\nName the spec file and line your answer rests on. `park` is not an answer here: say none.",
                                        models.for_role(models.load(root), "manager"))
    except (RuntimeError, subprocess.SubprocessError, models.Question) as e:
        return "none", f"the reviewer session failed: {e}"[:300]
    action, text = answer_session.parse(reply)
    return (action, text) if action in ("send-back", "retry") else ("none", text)


def queue_spec_step(root, lane_id: str, s: dict, question: str, n: int = 1) -> str:
    """No spec answers the step's question: a spec step for a spec writer ([models].spec-writer) is queued on the `spec-answers`
    lane, and the step waits for it (`waits_spec`). Returns the `lane/step` it waits for, '' when the step moved on meanwhile."""
    step = f"{lane_id}-{s['step']}-q{n}"
    brief = journal.STATE / f"spec-question-{step}.txt"
    brief.write_text(f"Step {s['step']} of lane {lane_id} is parked on a decision no spec answers.\n\nQUESTION:\n{question}\n\n"
                     f"ITS BRIEF:\n{answer_session._read(s.get('brief', ''))}\n\n"
                     "Write the answer into the spec that should own it, under docs/contributor_manual/specs/, as behaviour lines in that "
                     "spec's own style (an id, a tag, the rule, its test). Decide from the specs around it, the constitution and the "
                     "rulings; do not ask the owner. Change specs only, no code. The parked step is retried with your commit as its answer.\n")
    if not _set(lane_id, s["step"], OURS, waits_spec=f"{SPEC_LANE}/{step}"):
        return ""
    j = jail.load(root)
    tree = Path(j.workroot if j is not None and j.workroot else Path(root).resolve().parent) / f"wt-{SPEC_LANE}"
    queue.add(SPEC_LANE, str(tree), step, str(brief), list(s.get("issues") or []), role="spec-writer")
    return f"{SPEC_LANE}/{step}"


def spec_state(lanes: list[dict], ref: str) -> str:
    """'' (the step waits for no spec step), 'waiting', or 'landed' (the spec step landed, or is gone)."""
    if not ref:
        return ""
    lane_id, _, step = ref.partition("/")
    st = next((s for x in lanes if x["id"] == lane_id for s in x["steps"] if s["step"] == step), None)
    return "waiting" if st is not None and st["state"] not in CLOSED else "landed"


def sweep(root, ask=None) -> list[str]:
    """One pass over the queue; returns one line per act (`lane step: action`)."""
    ask, branch, rows, out, costly, left = ask or answer_session._ask, client.land_branch(root), journal.read(), [], 0, 0
    alerts, tried, finished, uncovered = {}, {}, set(), set()
    for r in rows:
        if r.get("event") == "alert":
            alerts[(r.get("lane"), r.get("step"))] = r
            if r.get("what", "").startswith(waiting.QUESTION_HEADS[1]):  # the answer session found no ruling and passed it to the manager (#8491)
                uncovered.add((r.get("lane"), r.get("step")))
        elif r.get("event") == "sweep-parked" and r.get("ok"):
            tried.setdefault((r.get("lane"), r.get("step")), []).append(r.get("action"))
    lanes = queue.load()
    cfg = models.load(root)
    last = {(r.get("lane"), r.get("step")): r.get("state") for r in rows if r.get("event") == "queue"}
    queued = {(r.get("lane"), r.get("step")): time.mktime(time.strptime(r["ts"], "%Y-%m-%dT%H:%M:%S"))  # its last add: a fix since then is its work
              for r in rows if r.get("event") == "queue" and r.get("state") == "queued" and r.get("ts")}
    held = {(x["id"], s["step"]) for x in lanes for s in x["steps"]}
    lost_keys = [k for k, st in last.items() if st in OURS and k not in held]  # set aside, then gone from the queue without landing
    owners: list[str] = []

    def row(lane_id, step, action, ok, detail):
        journal.append("sweep-parked", lane=lane_id, step=step, action=action, ok=ok, detail=detail[:500])
        if ok:
            out.append(f"{lane_id} {step}: {action}")

    for lane in lanes:
        for s in list(lane["steps"]):
            if s["state"] not in OURS:
                continue
            key, tree = (lane["id"], s["step"]), lane.get("worktree", "")
            a, head, text = alerts.get(key), head_of(s), f"{alerts.get(key, {}).get('what', '')}\n{s.get('why', '')}"
            try:
                up = UP.get(models.for_role(cfg, lane.get("role") or "builder").model, "")
            except models.Question:
                up = ""
            at = landed_at(lane, s, branch, queued.get(key) or s.get("entered_at"))  # one decision with the feeder's (waves.base_sha_of)
            facts = {"held": held_step(lane, s),
                     "landed": bool(at) and at == head, "spec": spec_state(lanes, s.get("waits_spec", "")),
                     # ponytail: a step with no `queued` row (an older journal) reads its later set-aside time, which misses a fix, never invents one
                     "by_issue": at if at != head else "", "ruled": ruled_since(lane["id"], s),
                     "tool": tool_due(s, tree, branch), "owner": kind_of(s)[0] == "owner",
                     "rule": next((name for name, pat, _ in RULES if pat.search(text)), ""),
                     "spent": bool(up) and s.get("fix_rounds", 0) >= queue.MAX_ROUNDS[0], "tried": tried.get(key, [])}
            action = classify(s, {**facts, "landed": facts["landed"] or bool(facts["by_issue"])})
            left += action == "leave"
            if action == "owner":
                owners.append(f"- {lane['id']} {s['step']}: {' '.join(kind_of(s)[1].split())[:400]}")
                continue
            if action not in ("leave", "landed"):
                if costly >= MAX_COSTLY:
                    continue
                costly += 1
            if action == "leave":
                continue
            if action == "landed":
                if not facts["landed"]:  # landed by its issues: the citing commit is the landing, never the step's own unlanded head
                    head = facts["by_issue"]
                why = (f"already on origin/{branch} (by patch, or its merge changes nothing) at {head[:9]}" if facts["landed"] else
                       f"its issues {' '.join(f'#{n}' for n in s['issues'])} have a Fixes/Closes commit on origin/{branch} since it was queued, at {head[:9]}")
                at_cursor = lane["cursor"] < len(lane["steps"]) and lane["steps"][lane["cursor"]] is s
                if at_cursor:
                    ok = queue.landed(lane["id"], s["step"], head, only=OURS) == ""
                else:
                    _set(lane["id"], s["step"], ("blocked",), state="parked", why=why, blocked_at=None)  # its why is the sweep's, never "parked from the console"
                    ok = queue.reorder(lane["id"], s["step"], "drop", why=why) == ""
                    if ok:
                        queue.close_alerts(lane["id"], s["step"], why)
                finished |= {lane["id"]} if ok else set()
                row(*key, "landed", ok, why + ("" if at_cursor else ": dropped"))
            elif action == "retry-spec":
                ok = _retry(lane["id"], s, a, f"the spec step {s['waits_spec']} answered this step's question: read the spec lines it added "
                            f"(git log -3 origin/{branch} -- docs/contributor_manual/specs) and carry on from them.")
                if ok:
                    _set(lane["id"], s["step"], queue.STATES, waits_spec=None)
                row(*key, action, ok, f"the spec step {s['waits_spec']} is done: retried with its answer")
            elif action == "revive":
                ok = _retry(lane["id"], s, a, "a ruling came after this step was set aside; carry on from the lane's rulings at the end of "
                            "the brief. This step's own:\n" + waiting.rulings_for(lane["id"], s["step"]))  # #8563: never another step's
                row(*key, action, ok, "a ruling newer than its set-aside: revived with the rulings, resuming its session")
            elif action == "tool":
                tip = _git(tree, "rev-parse", f"origin/{branch}").stdout.strip()
                _set(lane["id"], s["step"], OURS, tool_base=tip)
                ok = _retry(lane["id"], s, a, f"a tool or environment failure, retried on the current base: rebase onto origin/{branch} "
                            f"({tip[:9]}) first, then run the failed tool again. It said: {s.get('waiting') or s.get('why', '')}"[:1500])
                row(*key, action, ok, f"a tool block: retried on origin/{branch} at {tip[:9]}")
            elif action == "rule":
                name, _, attach = next(r for r in RULES if r[0] == facts["rule"])
                note = (f"rule {name}. The findings so far:\n{findings_of(lane['id'], s)[-4000:]}" if attach == "findings" else
                        f"rule {name}. The brief is {queue.brief_of(s)}. {queue.test_python_line()}")
                row(*key, action, _retry(lane["id"], s, a, note), f"rule {name}: retried with its {attach}")
            elif action == "escalate":
                # all set while the step is still parked, so the loop never starts it on the lane's model: the head goes too, so the answer
                # queues a NEW session (a retry of a step with a head re-checks that head and sends the fix to the lane's live session)
                keep = {k: s.get(k) for k in ("model_up", "fix_rounds", "head", "checked_head")}
                _set(lane["id"], s["step"], OURS, model_up=up, fix_rounds=max(queue.MAX_ROUNDS[0] - 1, 0), head=None, checked_head=None)
                ok = _retry(lane["id"], s, a, f"fix rounds spent: one more round, on {up}. Every finding:\n{findings_of(lane['id'], s)[-6000:]}")
                if not ok:
                    _set(lane["id"], s["step"], OURS, **keep)
                row(*key, action, ok, f"fix rounds spent: one more round on {up} with every finding")
            else:
                question = findings_of(lane["id"], s) or text.strip()
                asked = {"id": (a or {}).get("id", ""), "lane": lane["id"], "step": s["step"], "what": (a or {}).get("what") or s.get("why", ""),
                         "evidence": (a or {}).get("evidence", "")}
                # a question the answer session already found no ruling for (its alert to the manager, or an older park's why), or a second
                # time round: straight to the spec writer
                verb, said = ("none", "") if "spec" in facts["tried"] or key in uncovered or s.get("why", "").startswith("no ruling covers") else answer_from_specs(root, asked, s, ask)
                if verb != "none":
                    ok = _retry(lane["id"], s, a, said, verb)
                    row(*key, "spec", ok, f"answered from the specs ({verb}): {said}")
                    if not ok:  # the answer is recorded whatever the retry did, so the next sweep does not ask the reviewer the same question
                        journal.append("sweep-parked", lane=lane["id"], step=s["step"], action="spec", ok=True, detail=f"answered ({verb}) but the step moved meanwhile: {said}"[:500])
                else:
                    ref = queue_spec_step(root, lane["id"], s, question, n=facts["tried"].count("spec-step") + 1)
                    listed = not queue.ONLY[0] or SPEC_LANE in queue.ONLY[0]
                    row(*key, "spec-step", bool(ref), f"no spec answers it ({said[:150]}): waits for the spec step {ref}"
                        + ("" if listed else f"; {SPEC_LANE} is not in [loop].only, so it does not start until it is listed"))
    queued = {(r.get("lane"), r.get("step")): r for r in rows if r.get("event") == "queue" and r.get("state") == "queued" and r.get("brief")}
    owed = {n for x in queue.load() for s in x["steps"] if s["state"] not in CLOSED + ("dropped", "retired") for n in s.get("issues", [])}
    requeued = lost_closed = lost = 0
    try:
        cache = json.loads((journal.STATE / ISSUES).read_text())
    except (OSError, ValueError):
        cache = {}
    for key in lost_keys:  # never the owner list: open issues are queued again, closed ones counted
        rec = queued.get(key)
        if not rec or not rec.get("issues") or not Path(rec["brief"]).is_file():
            lost += 1
            continue
        states = []
        for n in rec["issues"]:
            st, gh = issue_open(int(n), cache, time.time(), costly < MAX_COSTLY)
            costly, states = costly + gh, [*states, st]
        if None in states and costly >= MAX_COSTLY:  # no budget left to ask gh: the next sweep asks
            left += 1
        elif None in states:
            lost += 1
        elif not all(states):
            lost_closed += 1
        elif set(rec["issues"]) & owed or costly >= MAX_COSTLY:
            left += 1
        else:
            queue.add(rec["lane"], rec["worktree"], rec["step"], rec["brief"], rec["issues"])
            owed |= set(rec["issues"])
            costly, requeued = costly + 1, requeued + 1
            row(*key, "requeued", True, f"lost while {last[key]}, its issues {rec['issues']} still open: queued again")
    (journal.STATE / ISSUES).write_text(json.dumps(cache))
    owner_list = journal.STATE / "manager" / OWNER_LIST
    owner_list.parent.mkdir(parents=True, exist_ok=True)
    owner_list.write_text("# Owner questions: the parked sweep rewrites this hourly; the manager pushes the real ones to the owner in one batch\n\n"
                          + ("\n".join(owners) or "none") + "\n")
    done = [x.rpartition(": ")[2] for x in out]
    journal.append("sweep-parked-counts", revived=done.count("revive"), landed=done.count("landed"),
                   retried=sum(done.count(k) for k in ("tool", "rule", "retry-spec")), escalated=done.count("escalate"),
                   spec=sum(done.count(k) for k in ("spec", "spec-step")), owner=len(owners), left=left, requeued=requeued,
                   lost_closed=lost_closed, lost=lost)
    for lane in queue.load():  # the trees: a finished lane's goes once its work is on the land branch; unlanded work with no step is queued
        tree = lane.get("worktree", "")
        if lane.get("hold") or not tree or not Path(tree).is_dir() or any(s["state"] not in CLOSED for s in lane["steps"]):
            continue
        head = queue.lane_head(tree)
        if is_landed(tree, branch, head, empty_ok=True):  # a finished lane's tree with nothing over origin has nothing to lose
            if lane["id"] in finished:  # only a lane this pass finished; other trees are the landing's sweep's
                journal.append("sweep-parked", lane=lane["id"], step="-", action="tree", ok=True, detail=f"{tree}: {remove_tree(root, tree, branch)}"[:500])
        elif queue.missing(tree, branch, head) > 0:
            step = f"land-{head[:9]}"
            brief = journal.STATE / f"orphan-{lane['id']}-{head[:9]}.txt"
            brief.write_text(f"Land the commits of {tree} that origin/{branch} lacks (an orphan worktree: no open step pointed at it):\n\n"
                             + _git(tree, "log", "--format=%h %s", f"origin/{branch}..{head}").stdout)
            queue.add(lane["id"], tree, step, str(brief), [], kind="external")
            why = queue.done(lane["id"], head)
            journal.append("sweep-parked", lane=lane["id"], step=step, action="orphan", ok=True, detail=f"a land step for {tree} at {head[:9]}" + (f" (done refused: {why})" if why else ""))
            out.append(f"{lane['id']} {step}: orphan")
    return out


def when_due(root, every_s: int = EVERY_S) -> bool:
    """The loop's call, each tick: starts one sweep on a daemon thread when the last began `every_s` ago and none runs. A failure is
    a `helper-error` row (queue._safe), never the loop's."""
    if THREAD[0] is not None and THREAD[0].is_alive():
        return False
    marker = journal.STATE / MARKER
    try:
        if time.time() - float(marker.read_text()) < every_s:
            return False
    except (OSError, ValueError):
        pass
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(f"{time.time()}\n")
    THREAD[0] = threading.Thread(target=queue._safe, args=(sweep, root), name="sweep-parked", daemon=True)
    THREAD[0].start()
    return True

