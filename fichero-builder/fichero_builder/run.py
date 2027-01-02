"""`builder run`: one process starts a worker through the start path and watches its session file
(dev-workflows.run.worker-start-stop, run.watch-tick). Runs AS the worker user: the session file is in that user's home
and the start path refuses anyone else. Process control is a small `Procs` so a dry run swaps in fakes
(dev-workflows.rollout.dry-run); nothing here types into a pane."""
from __future__ import annotations

import dataclasses
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from fichero_builder import brief_tool, cli_worker, client, codemap, journal, milestone, models, session, try_run, watcher, worker_notes

HERE = Path(__file__).resolve().parent
START = client.scripts_dir() / "harness_start.py"


def slug(worktree) -> str:
    """Claude Code keeps a project's session files under ~/.claude/projects/<cwd with / as ->."""
    return str(Path(worktree).resolve()).replace("/", "-")


def session_dir(home, worktree) -> Path:
    return Path(home) / ".claude" / "projects" / slug(worktree)


def newest_session(home, worktree) -> Path | None:
    files = session.session_files(session_dir(home, worktree))
    return files[-1] if files else None


@dataclass
class Procs:
    """What the loop does to the world; a dry run replaces each one."""
    start: Callable[..., str]                 # (root, worktree, brief, name, model, tmux_session) -> pane id
    alive: Callable[[str], bool]              # pane id -> still there
    stop: Callable[[str], None]               # pane id -> gone
    read: Callable[[], dict | None]           # the newest session file parsed, or None before the first turn
    head: Callable[[], str] = lambda: ""      # the worktree's HEAD sha; a DONE line must name it and it must have moved
    tell: Callable[[str, str], bool | None] = lambda pane, words: None  # a word to the worker (Pi: steer; Claude: the hook tells); #8259: True/False = the input line was clear after Enter, None = not known
    redeliver: Callable[[str, str], None] | None = None  # a message that started no turn: Enter if its words sit in the input box, else typed again; None = tell
    index_ready: Callable[[object], bool] = lambda root: True  # the code index answers with its tools listed (local.speed.worker-starts-with-the-code-index-loaded)
    predict: Callable[[str], str] = lambda head: ""  # a DONE's head -> what the ladder's cheap rungs would find red there ("" = green); local.speed.worker-predicts-red-before-done
    sleep: Callable[[float], None] = time.sleep
    now: Callable[[], float] = time.time


def _start(root, worktree, brief, name, model, tmux_session, effort: str | None = None, resume: str = "") -> str:
    r = subprocess.run([sys.executable, "-B", str(client.script(root, "harness_start.py", START)), "--root", str(root), "--worktree", str(worktree), "--brief", str(brief),
                        "--name", name, "--model", model, "--session", tmux_session, *(["--effort", effort] if effort else []), *(["--resume", resume] if resume else [])],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "harness_start failed")
    return r.stdout.strip()


def _alive(pane: str) -> bool:
    out = subprocess.run(["tmux", "list-panes", "-a", "-F", "#{pane_id}"], capture_output=True, text=True).stdout.split()
    return pane in out


def _stop(pane: str, grace_s: float = 10.0) -> None:
    """TERM the pane's process group, wait the grace, then kill the pane (an interactive session never exits on its own)."""
    pid = subprocess.run(["tmux", "display-message", "-p", "-t", pane, "#{pane_pid}"], capture_output=True, text=True).stdout.strip()
    if pid.isdigit():
        subprocess.run(["kill", "-TERM", "--", f"-{pid}"], capture_output=True)
        for _ in range(int(grace_s * 10)):
            if not _alive(pane):
                return
            time.sleep(0.1)
    subprocess.run(["tmux", "kill-pane", "-t", pane], capture_output=True)


def _tmux(*a: str) -> str:
    return getattr(subprocess.run(["tmux", *a], capture_output=True, text=True), "stdout", "") or ""


def _unsent(pane: str, words: str) -> bool:
    """The input line (the ❯ box) holds the words or a collapsed paste, waiting for Enter (tell.awaiting_enter)."""
    from fichero_builder import tell
    return bool(words) and tell.awaiting_enter(_tmux("capture-pane", "-e", "-p", "-t", pane), words)


def _tell(pane: str, words: str) -> bool:
    """Into a Claude pane: tell.deliver (the words, Enter as its own call, Enter again up to 3 times while the line holds an unsent message;
    #6589 2026-11-19: a long message is taken as a paste and the first Enter swallowed; #8014: a collapsed paste counts as unsent)."""
    from fichero_builder import tell
    return tell.deliver(_tmux, pane, words)


def _redeliver(pane: str, words: str) -> None:
    """The words still sit in the input line: only Enter. Not there (swallowed, or never typed): the words again."""
    if _unsent(pane, words):
        subprocess.run(["tmux", "send-keys", "-t", pane, "Enter"], capture_output=True)
    else:
        _tell(pane, words)


def _head(worktree) -> str:
    return subprocess.run(["git", "-C", str(worktree), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


PREDICT_TEST_S = 600  # the changed tests of a prediction get this long; a longer run is left to the ladder
PREDICT_ROUNDS = 2 # a DONE sent back for a predicted red at most this many times in a step; the ladder judges the rest
PREDICT_LOCK_S = 120  # #7272: a prediction waits this long for a lock (the guards lock another lane holds), then the ladder judges


def merge_refusal(worktree, pinned, head: str = "HEAD") -> str:
    """'' or why a branch holding a merge commit over origin/<land branch> may not say DONE (land takes linear history), with the fix."""
    from fichero_builder.__main__ import tomllib_land_branch
    from fichero_builder.land_tool import _git
    up = f"origin/{tomllib_land_branch(pinned)}"
    if not (merges := _git(worktree, "rev-list", "--merges", "--reverse", f"{up}..{head}").split()):
        return ""
    first = _git(worktree, "rev-parse", f"{merges[0]}^1").strip()
    return (f"the branch holds a merge commit ({merges[0][:9]}) and land takes linear history only. Fix: `git reset --hard {first}` (the merge's "
            f"first parent), `git fetch origin && git rebase {up}`, then re-apply what the merge resolved and the commits after it "
            "(`git reflog` still has them).")


def _missing_tool_alert(tool: str) -> None:
    """#8727 (local.reliable.missing-tool-is-an-alert): a tool absent from the PATH is one alert a day per tool, naming it."""
    from fichero_builder import queue
    step, today = f"missing-tool-{tool}", time.strftime("%Y-%m-%d")
    if any(r.get("event") == "alert" and r.get("step") == step and str(r.get("ts", "")).startswith(today) for r in journal.alert_rows()):
        return
    queue.alert("-", step, f"{tool} is not on the PATH, so the DONE prediction could not run; the ladder judges the step without it",
                f"which {tool}", ["dismiss"])


def predict_red(root, worktree, head: str, pinned) -> str:
    token = journal.WAIT_LIMIT.set(PREDICT_LOCK_S)  # #7272: a lock held longer is a `gave-up` row and a TimeoutError: "predict failed"
    try:
        return _predict_red(root, worktree, head, pinned)
    finally:
        journal.WAIT_LIMIT.reset(token)


def _predict_red(root, worktree, head: str, pinned) -> str:
    """The cheap rungs of the ladder over `head` from the run's pinned copy (pinned-checks and diff-bound first, then queue.precheck: guards,
    contract-current, since-guards) and ruff on the changed Python files; "" when green. The pinned copy is passed so this unjailed-looking call never makes one. Only a prediction:
    the ladder still runs every rung. The precheck also runs `ready` and the since-guards (SwiftLint --since); with those green, the
    changed test files run as the unit rung runs them."""
    from fichero_builder import autofix, check_tool, queue, spec_tool
    if merge := merge_refusal(worktree, pinned, head):
        return merge
    cfg = check_tool.load(pinned)
    want, base, names = queue.changed_files(worktree, head, cfg)
    if want and base and want == _head(worktree) \
            and (fixed := autofix.fix_trailer_order(worktree, base)):  # #7313: only the worktree's own head is rewritten; the watch loop reads the new head back
        want = head = fixed
    if want and base:  # local.perf.cheap-rungs-at-done (#6874): pinned-checks and diff-bound, told in the worker's own turn
        if bad := check_tool.pinned_checks(worktree, base, want, cfg, pinned, rows=False)[0]:
            return ("pinned-checks:\n" + "\n".join(bad))[-3000:]
        if not (d := check_tool.diff_bound(worktree, base, want, cfg)).get("ok"):
            return (d.get("stderr_tail") or "diff-bound: red").strip()[-3000:]
        if not (d := spec_tool.spec_touched(worktree, base, want)).get("ok") and not d.get("git_error"):  # local.check.spec-touched (#8487); a setup failure is the ladder's
            return d["stderr_tail"][-3000:]
    rc, said = queue.precheck(root, worktree, head, str(pinned))
    if rc == 2:
        return ""  # a setup problem (no merge base), not the worker's code: the ladder judges
    tests = [n for n in names if n.endswith(".py") and any(fnmatch.fnmatch(Path(n).name, g) for g in cfg.test_globs)]
    changed, names = names, [n for n in names if n.endswith(".py")]
    lint = subprocess.run(["ruff", "check", "--", *names], cwd=worktree, capture_output=True, text=True) if names else None
    parts = ([said] if rc == 1 else []) + ([lint.stdout.strip()] if lint and lint.returncode else [])
    if not parts and tests:  # the step's own tests: the unit rung's changed files; a run that did not finish is the ladder's to judge
        t = check_tool.pytest_rung(worktree, tests, cfg, PREDICT_TEST_S)
        if not t.get("ok") and not t.get("timed_out"):
            parts.append(f"FAIL: the changed tests {', '.join(tests)}\n{(t.get('stdout_tail') or '').rstrip()}\n{(t.get('stderr_tail') or '').rstrip()}".rstrip())
    if not parts:
        parts.append(_on_current_base(worktree, head, pinned, cfg, names, changed))
    return "\n".join(x for x in parts if x)[-3000:]


def _on_current_base(worktree, head: str, pinned, cfg, names: list[str], changed: list[str]) -> str:
    """#8091 part 3: the DONE is refused until every guard and every test of each touched directory (`affected.touched_dir_tests`) pass on
    `head` merged with the pinned copy's origin tip, the way the check and the train judge it; the red output goes back in the session.
    "" when green, when `head` already holds the tip and the plain run above judged it, or when the tests did not finish (the ladder judges)."""
    from fichero_builder import affected, check_tool
    merged, tip = check_tool._merged_with_base(worktree, head, pinned)
    text = ""
    if merged and (red := check_tool._forced_on_base(worktree, head, pinned, cfg, (), changed)) is not None:
        text = red.get("reason", "") + "\n" + "\n".join(f"FAIL: {x['name']}\n{(x.get('stdout_tail') or '').rstrip()}\n{(x.get('stderr_tail') or '').rstrip()}".rstrip()
                                                      for x in red.get("results") or [] if not x.get("ok"))
    is_test = lambda f: any(fnmatch.fnmatch(Path(f).name, g) for g in cfg.test_globs)  # noqa: E731
    if tests := affected.touched_dir_tests(names, check_tool._py_blobs(worktree), is_test):
        tree = check_tool._scratch_tree(worktree, merged, pinned, cfg, overlay=False) if merged else str(worktree)
        try:
            t = check_tool.pytest_rung(tree, tests, cfg, PREDICT_TEST_S)
        finally:
            if merged:
                check_tool.drop_tree(worktree, tree)
        if not t.get("ok") and not t.get("timed_out"):
            text = "\n".join(x for x in [text, f"FAIL: the tests of the touched directories on {head[:9]} merged with the current base {tip[:9]}\n"
                                          f"{(t.get('stdout_tail') or '').rstrip()}\n{(t.get('stderr_tail') or '').rstrip()}".rstrip()] if x)
    return text.strip()


def real_procs(home, worktree, root=None, pinned=None) -> Procs:
    def read():
        f = newest_session(home, worktree)
        return {**session.parse_session(f), "file": f.name} if f else None  # #8415: the file names the session; a successor never reads its predecessor's
    return Procs(start=_start, alive=_alive, stop=_stop, read=read, head=lambda: _head(worktree), tell=_tell, redeliver=_redeliver, index_ready=codemap.answers,
                 **({"predict": lambda head: predict_red(root, worktree, head, pinned)} if root and pinned else {}))


def remote_procs(ssh, cfg, host: str, worktree, name: str, pinned=None) -> Procs:
    """local.run.workers-on-a-runner (#7196): the same Procs over ssh for a lane whose session runs on `host`; the head is fetched back
    into the lane's tree on the Pro so the check, review and train paths see the worker's commits."""
    from fichero_builder import remote_lane as rl

    seen, gate = {}, []  # the session file's last parse, and the runner's gate dir (asked once)

    def start(root, wt, brief, nm, model, tmux_session, effort=None) -> str:
        git = lambda *a: subprocess.run(["git", "-C", str(wt), *a], capture_output=True, text=True).stdout.strip()  # noqa: E731
        return rl.start(ssh, cfg, host, wt, pinned or root, Path(brief).read_text(), nm, model, tmux_session,
                        git("rev-parse", "--abbrev-ref", "HEAD"), git("remote", "get-url", "origin"))

    def rdir() -> str:
        if not gate:
            gate.append(rl._gate(ssh, cfg, host))
        return rl.runner_tree(name, gate[0])

    def head() -> str:
        rl.fetch_back(str(worktree), f"{rl.target(cfg, host)}:{rdir()}")
        return _head(worktree)

    def tell(pane, words):
        rl.tell(ssh, cfg, host, pane, words)

    return Procs(start=start, alive=lambda pane: rl.alive(ssh, cfg, host, pane), stop=lambda pane: rl.stop(ssh, cfg, host, pane),
                 read=lambda: rl.read(ssh, cfg, host, rdir(), seen), head=head, tell=tell, redeliver=tell)


WAITING = re.compile(r"^WAITING:[ \t]*(\S.*)$", re.M)  # #6855: a worker's end line when it needs an answer, not more work
BLOCKED = re.compile(r"^BLOCKED:[ \t]*(\S.*)$", re.M)  # #7762: a worker's end line when the step needs work that has not landed: set aside, no question for a person
PINNED_RED = "pinned-checks:"  # how a prediction that is red only for a pinned file or a changed test starts (_predict_red)
PINNED_WORDS = ("Your DONE changes a file the check pins, or a test (below). If the step needs exactly this change, end your turn with the same DONE line "
                "again: the manager approves it at the check, so do not ask and do not wait. If the step does not need it, put the file back, commit, "
                "and end your turn with the DONE line:\n")
RUNNING = re.compile(r"\bstill (?:running|executing)\b|\bin the background\b", re.I)  # local.speed.waiting-on-a-running-command-is-nudged: a turn's last text saying a command has not finished
RUNNING_NUDGE = "Your turn ended while a command was still running: run it in the foreground, wait for it, then end your turn with the exact line DONE {sha}"
DONE = re.compile(r"^DONE ([0-9a-f]{7,40})\b", re.M)  # the brief's end line: DONE <short sha of the branch head>
HANDOFF_READY = "HANDOFF READY"
PART_LEFT = re.compile(r"(?m)^PART (\d+) left:[ \t]*(\S.*)$")  # a batch's end lines for parts the worker did not finish: PART 2 left: why
REDELIVER_S, REDELIVERIES = 60.0, 3  # a message with no turn started after this long is delivered again, up to this many times


def register(name: str, worktree, handoff, model: str, window: int, tmux_session: str, reg_dir=None, handoff_tokens: int = 0, feed=None) -> Path:
    """The registry entry the in-session handoff hook reads (scripts/harness_handoff_hook.py): with it the hook tells the
    worker at 85 % and nudges an idle one on; `successor: watcher` leaves ending and the successor to this loop."""
    d = Path(reg_dir or os.environ.get("FICHERO_HARNESS_REG") or Path.home() / ".claude" / "builders")
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{name}.json"
    p.write_text(json.dumps({"worktree": str(worktree), "handoff": str(handoff), "model": model, "window": window, "handoff_tokens": handoff_tokens,
                             "session": tmux_session, "successor": "watcher", **({"feed": str(feed), "turn_file": str(d / f"{name}.turn.json")} if feed else {})}, indent=1))
    return p


def hook_turn(name: str, since: float, reg_dir=None) -> str:
    """The last message of a turn the Stop hook wrote (`<name>.turn.json` in the registry folder: at, text) after `since`; '' when none."""
    d = Path(reg_dir or os.environ.get("FICHERO_HARNESS_REG") or Path.home() / ".claude" / "builders")
    try:
        d = json.loads((d / f"{name}.turn.json").read_text())
        return str(d["text"]) if float(d["at"]) >= since else ""
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def reading_of(first_commit: dict | None) -> dict:
    return first_commit or {"turns_before_first_commit": None, "tokens_before_first_commit": None, "index_calls_before_first_commit": None}


INDEX_RULE = "- Find code with the jcodemunch tools"  # the start of the standing rule's line in a brief (harness.toml [brief].rules)
GREP_RULE = "- The code index did not answer: find code with git grep -n and read only what you edit."


def without_index_rule(brief, worktree, name: str) -> Path:
    """The brief copied into the worktree as `.builder-brief-<name>-grep.txt` with its code-index rule (a line, or the part of a joined rules line from where it starts) replaced by GREP_RULE."""
    lines = Path(brief).read_text().split("\n")
    copy = Path(worktree) / f".builder-brief-{name}-grep.txt"
    # the rule is a line of its own in a hand brief and one sentence of the joined [brief].rules line in a cluster brief: it ends at the next " - " or the line's end
    copy.write_text("\n".join(re.sub(re.escape(INDEX_RULE) + r".*?(?= - |$)", lambda _: GREP_RULE, ln) for ln in lines))
    return copy


DONE_INSTRUCTION = "When every item is committed, end your turn with the exact line DONE <short sha of the branch head>."

NAV_INSTRUCTION = (INDEX_RULE + ": your first navigation call is resolve_repo, then plan_turn, search_symbols and get_symbol_source; "
                   "Read a file only just before you edit it.")

LIKELY = "## Likely code"
WHERE = "## Where to start"  # a cluster brief already lists its files with their symbols
LIKELY_MAX = 8  # files listed in the block
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")  # #8484: a writer that still edits is working, not polling
COMMIT_STALL_S = 600.0  # #8484: a step's head unchanged this long while its writer is not idle (polling) earns one nudge, then one check of the head
READ_NUDGE = 8  # whole-file Reads before a first commit that earn one nudge toward the code index
DOCS = (".md", ".txt", ".json", ".toml")


def likely_block(text: str, worktree, binary: str = "") -> str:
    """The brief's `## Likely code` block: the files its text names that exist in the worktree (docs and data left out), each with its
    symbols from the code index (else by regex), so the first turns open the right code. '' when it names none."""
    root = Path(worktree).resolve()
    names = (f.rstrip(".") for f in dict.fromkeys(milestone._PATH.findall(text)))  # a path ending a sentence keeps its dot in the match
    files = [f for f in dict.fromkeys(names) if not f.endswith(DOCS) and not milestone.NEVER.match(f)
             and (p := (root / f).resolve()).is_file() and p.is_relative_to(root)][:LIKELY_MAX]  # never a file outside the worktree
    if not files:
        return ""
    found = milestone.outlined(str(root), files, binary)
    return "\n".join([LIKELY + " (found by the builder from this brief's paths; open these with the code index first)",
                      *(f"- {f}: {', '.join(found.get(f) or []) or '(no symbols)'}" for f in files)])


def stage_comments(brief, worktree) -> None:
    """The brief's older-comments folder (brief_tool.REFS_DIR, beside the brief file) copied into the worktree, where the jailed worker can read it."""
    src = Path(brief).parent / brief_tool.REFS_DIR
    if src.is_dir():
        shutil.copytree(src, Path(worktree) / brief_tool.REFS_DIR, dirs_exist_ok=True)


def with_done_line(brief, worktree, name: str, binary: str = ""):
    """A brief that does not say how to end (a hand brief; cluster and successor briefs do) or carries no `## Likely code` block is copied into the
    worktree as `.builder-brief-<name>-1.txt` with the DONE instruction and the block appended, and the worker is started on the copy."""
    p = Path(brief)
    if not p.is_file():
        return p
    text = p.read_text()
    add = ([] if "DONE <" in text else [DONE_INSTRUCTION]) + ([b] if LIKELY not in text and WHERE not in text and (b := likely_block(text, worktree, binary)) else [])
    if not add:
        return p
    add += [] if INDEX_RULE in text or GREP_RULE in text else [NAV_INSTRUCTION]  # a copy made anyway says how to navigate (#8296); a brief with its own index rule keeps it
    copy = Path(worktree) / f".builder-brief-{name}-1.txt"
    copy.write_text(text.rstrip("\n") + "\n\n" + "\n\n".join(add) + "\n")
    return copy


def successor_brief(name: str, gen: int, worktree, handoff) -> str:
    """The successor's whole brief: read the handoff, carry on, same rules, same end line (dev-workflows.worker.handoff)."""
    return (f"You succeed long-running worker {name} (generation {gen}). Work in {worktree}. Read {handoff} first, then continue "
            f"the work it lists, in order, under the rules it gives. When told your context is at 85%, finish the step, commit, "
            f"update {handoff}, and end your turn with the exact line {HANDOFF_READY}. When every item is done, end with the DONE line.")


def rules_of(root, rules, role: str) -> watcher.Spend:
    """The caps now (local.perf.caps-reread-each-tick, #6851): from `rules` (the JSON the queue's loop publishes into the feed,
    `{"spend": <raw [spend]>, "models": <[models]>}`) when given, else from `<root>/harness.toml`; with a role, its window."""
    if rules:
        doc = json.loads(Path(rules).read_text())
        spend, mdl = watcher.parse(doc["spend"]), doc["models"]
    else:
        spend, mdl = watcher.load(root), models.load(root) if role else {}
    if role:  # a lane's model role: its window, and the share of it where the handoff fires, are the role's (the absolute mark is the default role's)
        spend = dataclasses.replace(spend, window=models.for_role(mdl, role).context, handoff_tokens=0)
    return spend


def _live(name: str, usd: float | None, progress: float | None = None) -> Path:
    """This run's running cost for the other runs' day cap (#6871), rewritten whole each tick; None removes it. `progress` (#8259) is when its
    session log last grew: the queue's watchdog reads it as the session's last real output."""
    f = journal.STATE / "live" / f"{name}.json"
    if usd is None:
        f.unlink(missing_ok=True)
        return f
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"usd": round(usd, 4), "day": time.strftime("%Y-%m-%d"), **({"progress": progress} if progress else {})}))
    tmp.replace(f)
    return f


def _spent_week(provider: str) -> float:
    """This ISO week's journal cost rows of `provider` (local.spend.metered-provider-needs-a-cap)."""
    return watcher.spent_week(journal.cost_rows(), provider, time.strftime("%Y-%m-%dT%H:%M:%S"))


def provider_of(root, rules, role: str, default: str) -> str:
    """The provider a run bills to: its [models] role's when it has one, else `default` (claude-code for a Claude session)."""
    if not role:
        return default
    mdl = json.loads(Path(rules).read_text())["models"] if rules else models.load(root)
    return models.for_role(mdl, role).provider


def _spent_today(name: str) -> float:
    """Today's journal cost rows plus every other live session's running cost (#6871)."""
    today = time.strftime("%Y-%m-%d")  # the journal stamps rows with the wall clock
    return watcher.spent_today(journal.cost_rows(), today) + watcher.live_spend(journal.STATE / "live", today, name, time.time())


HANDOFF_BURST, HANDOFF_WINDOW_S = 3, 600  # #8415: this many handoffs inside this many seconds park the lane with one alert


def slim_handoff(handoff: Path, name: str, gen: int) -> None:
    """The handoff is a fixed short shape; a longer one is cut and its full text kept by reference (#8216)."""
    if handoff.is_file():
        handoff.write_text(try_run.bound_kept(handoff.read_text(), journal.STATE, f"handoff-full-{name}-{gen % 2}", try_run.HANDOFF_CHARS))  # two names alternate: the newest full text stays


def run(root, worktree, brief, *, name: str, model: str = "sonnet", kind: str = "claude", tmux_session: str = "harness",
        tick_s: float = 30.0, procs: Procs, out=print, done=DONE, handoff=None, max_generations: int = 20, feed=None, seq: int = 0, role: str = "",
        rules=None, provider: str = "", attach: str = "", outstanding: bool = True, base_sha: str = "", resume: str = "") -> str:
    """Start, then watch until the worker is done (idle, its last text ends with the brief's `DONE <sha>` line, and the
    worktree's HEAD is that sha and has moved from the start: a worker's words alone never end a run),
    parked (a cap or a provider refusal) or gone. Returns the end as a word.
    Handoff: the in-session hook tells the worker at 85 %; when the worker is then idle with HANDOFF READY in its last text,
    the loop ends it (TERM, grace, kill) and starts a successor through the same start path with a brief that names the
    handoff file (`<worktree>/HANDOFF.md` unless given); the successor is the same name, generation plus one.
    `feed` (the queue's long-running lane, a folder only the owner writes): a good DONE ends the step, not the session: one
    `step` row (task, seq, sha, moved) for the owner, then the worker idles until `msg-<seq+1>.txt` appears and is typed into
    the same pane, or `stop` appears (end "lane-done").
    `rules` (the queue's `<feed>/rules.json`): the caps are read from it at every tick, never from `root`; an unreadable read keeps
    the last figures and says so once.
    `attach` (local.run.sessions-survive-watchers): watch a live session in that pane instead of starting one (its watcher died; the
    session did not). `outstanding`: its step is still out, so a DONE line already on screen is read at the first idle tick;
    `base_sha`: the head the step was sent at, so its commits count as moved.
    `resume` (local.queue.waiting-keeps-session, #8491): the first start resumes that Claude session; a start that refuses it (no such
    session in the worktree's project) is one `watch` row and a fresh session on the brief."""
    spend = rules_of(root, rules, role)
    provider = provider_of(root, rules, role, provider or ("claude-code" if kind == "claude" else ""))
    effort = models.for_role(json.loads(Path(rules).read_text())["models"] if rules else models.load(root), role).effort if role else None
    if effort and kind != "claude":  # the adapter cannot take a level: a question, never a silent drop
        out(f"builder run refuses: [models].{role} asks for effort {effort!r}, which a {kind} session cannot take")
        return "refused"
    xs = {"effort": effort} if effort else {}  # passed and journalled only when a row sets it: no row, the call and the row are as before
    label = {"role": role, **xs} if role else {}  # the journal rows of a role's worker say which role
    # owner 2026-11-27: which rules this run started on, provably (the feed's rules.json is rewritten every tick): on the worker row,
    # and on a refusal's line (the run log, which the session output keeps)
    started_on = {"rules": str(rules or Path(root) / "harness.toml"), "day_usd": spend.day_usd,
                  "prices": hashlib.sha1(json.dumps(spend.prices, sort_keys=True).encode(), usedforsecurity=False).hexdigest()[:12]}
    bad = watcher.refusals(spend, kind, model, provider)
    if bad:
        for b in bad:
            out("builder run refuses: " + b + f" (rules {started_on['rules']}, day_usd {spend.day_usd:g}, prices {started_on['prices']}: {sorted(spend.prices)})")
        return "refused"
    if (spent := _spent_today(name)) >= spend.day_usd:
        journal.append("watch", task=name, what=f"park: today's spend {spent:.2f} USD reached the cap {spend.day_usd:.2f} before the start", **watcher.park_resume("park: today's spend", time.time()))
        out(f"{name}: parked before the start, today's spend {spent:.2f} of {spend.day_usd:.2f} USD")
        return "parked"
    if watcher.is_metered(spend, provider) and (wk := _spent_week(provider)) >= spend.week_usd.get(provider, 0):
        journal.append("watch", task=name, what=f"park: this week's {provider} spend {wk:.2f} USD reached the cap {spend.week_usd[provider]:.2f} before the start", **watcher.park_resume("park: this week's", time.time()))
        out(f"{name}: parked before the start, this week's {provider} spend {wk:.2f} of {spend.week_usd[provider]:.2f} USD")
        return "parked"
    handoff = Path(handoff) if handoff else Path(worktree) / "HANDOFF.md"
    register(name, worktree, handoff, model, spend.window, tmux_session, handoff_tokens=watcher.threshold(spend), feed=feed)
    gen = 1
    base = base_sha or procs.head()
    if feed is not None and (Path(feed) / "stop").exists():  # stopped while this run was getting ready: never open a session only to end it
        journal.append("watch", task=name, what="lane-done: the feed was stopped before the session started")
        out(f"{name}: lane-done before the start")
        return "lane-done"
    stage_comments(brief, worktree)  # before the brief may be replaced by a copy in the worktree
    if not attach and not procs.index_ready(root):  # no answer from the index server in INDEX_WAIT_S: one alert, the brief says to grep (#8491)
        out(f"{name}: the code index did not answer, the brief tells it to grep")
        journal.append("watch", task=name, what=f"alert: the code index did not answer in {codemap.INDEX_WAIT_S:g} s before the start; the session starts and its brief's index rule is replaced by a grep line")
        brief = without_index_rule(brief, worktree, name)
    first = with_done_line(brief, worktree, name, codemap.owner_binary(root))
    try:
        pane = attach or procs.start(root, worktree, first, name, model, tmux_session, **xs, **({"resume": resume} if resume else {}))
    except RuntimeError as e:
        if not resume:
            raise
        journal.append("watch", task=name, what=f"resume of session {resume} refused, a fresh session instead: {e}"[:300])
        pane = procs.start(root, worktree, first, name, model, tmux_session, **xs)
    journal.append("worker", task=name, pane=pane, model=model, kind=kind, worktree=str(worktree), generation=gen, **label, **({"attached": True} if attach else {}),
                   **started_on)
    started = last_change = procs.now()
    seen = None
    told: set[str] = set()
    state: dict = {}
    base0, first_commit = base, None
    rules_bad = False  # the last read of the rules failed (one alert per spell)
    ended_ticks = 0  # ticks a delivered message's turn ended with no DONE, WAITING or handoff line (local.run.turn-ended-without-done-alerts)
    predicts = 0  # DONEs sent back for a predicted red in this run
    pinned_told = False  # #7762: the worker heard once that its pinned diff is the manager's to approve; its next DONE with only that red stands
    running_nudged = False  # the one "run it in the foreground" nudge of this step
    unsaid, nudged = 0, False  # ticks idle with the branch moved and no good DONE line (defect 2: a worker that commits and never says it)
    outstanding, sent_turn = (outstanding if attach else True), -1  # feed: a step is out; and the turn it went in at, so the last step's DONE text is not read as this one's
    # #6589 2026-11-20: a DONE counts only if printed after THIS message was delivered: a prompt arrived since it was sent (the session
    # file's `prompts`; a state without the count falls back to the turn count) and the last text is not the one on screen when it went out
    sent = {"prompts": -1, "text": "", "at": started, "words": "", "again": 0}

    mark = {"usd": 0.0, "at": started, "n": 0, "turns": 0, "c_usd": 0.0, "c_turns": 0, "c_tokens": 0, "c_first": None}  # the session's cost, turns and time when the current step went out (#8216); c_*: what earlier generations spent on it

    def step_done(sha: str, moved: bool, **more) -> None:
        nonlocal outstanding, base, unsaid, nudged, ended_ticks, running_nudged
        cost = watcher.cost_of(state, spend, model)
        journal.append("step", task=name, seq=seq, sha=sha, moved=moved, context=state.get("context", 0), window=spend.window, model=model,
                       **({"session": Path(state["file"]).stem} if state.get("file") else {}),  # #8491: the session a revived step resumes
                       usd=round(max(cost - mark["usd"], 0.0) + mark["c_usd"], 4), seconds=int(procs.now() - mark["at"]),
                       turns=max(state.get("turns", 0) - mark["turns"], 0) + mark["c_turns"],
                       **({"tokens_first": mark["c_first"]} if mark["c_first"] is not None and not mark["n"] else {"tokens_first": first_commit["tokens_before_first_commit"] + mark["c_tokens"]} if first_commit and not mark["n"] else {}),
                       **({"left": [{"part": int(n), "why": w[:300]} for n, w in PART_LEFT.findall(state.get("last_text", ""))]} if PART_LEFT.search(state.get("last_text", "")) else {}), **worker_notes.rows(state.get("last_text", "")), **more)
        out(f"{name}: step {seq} {'done at ' + sha[:9] if moved else 'ended with no commit'}")
        outstanding, base, unsaid, nudged, ended_ticks, running_nudged = False, sha, 0, False, 0, False
        stall.update(head="", nudged=None, edits=0)
        mark.update(usd=cost, at=procs.now(), n=mark["n"] + 1, turns=state.get("turns", 0), c_usd=0.0, c_turns=0, c_tokens=0, c_first=None)  # the next step's cost and time count from here
    stall = {"head": "", "at": 0.0, "nudged": None, "edits": 0, "seen": -COMMIT_STALL_S}  # #8484: when the head last changed, and when the one stall nudge went out
    retired, handoff_at = set(), []  # #8415: session files of ended sessions (never read again as a successor's, one cost row each); when each handoff happened
    stale, idle_handoffs = None, 0  # stale: the last session's (turns, tokens) until the successor's own file reads differently; idle_handoffs: in a row, no new commit
    while True:
        procs.sleep(tick_s)
        now = procs.now()
        st = procs.read()
        if st is not None and st.get("file") in retired:
            st = None
        if st is not None and stale is not None and (st.get("turns"), st.get("tokens")) == stale:
            st = None  # the ended session's file read again: its figures are not the successor's (a cost row once per real session)
        elif st is not None:
            stale = None
        if st is not None:
            key = (st.get("turns"), st.get("tokens"), st.get("idle"))
            if key != seen:
                seen, last_change = key, now
            state = st
        if first_commit is None and base0 and (now_head := procs.head()) and now_head != base0:  # the reading metric: what it took to get to a first commit
            first_commit = {"turns_before_first_commit": state.get("turns", 0), "tokens_before_first_commit": state.get("tokens", 0),
                           "index_calls_before_first_commit": sum(n for k, n in state.get("tool_calls", {}).items() if "jcodemunch" in k)}
            journal.append("reading", task=name, generation=gen, **first_commit)
        elif first_commit is None and "reads" not in told and (reads := state.get("tool_calls", {}).get("Read", 0)) > READ_NUDGE:
            told.add("reads")  # fix 2 of #8216: many whole files read before any commit; one nudge, one row
            words = (f"{reads} whole files read and nothing committed yet: find code with search_symbols and get_file_outline, "
                     "read one symbol with get_symbol_source, and open a whole file only to edit it.")
            journal.append("watch", task=name, what=f"nudge: reads: {words}")
            procs.tell(pane, words)
        if not procs.alive(pane):
            end = "gone"
            break
        try:
            spend, rules_bad = rules_of(root, rules, role), False
        except (OSError, ValueError, KeyError, models.Question) as e:
            if not rules_bad:
                journal.append("watch", task=name, what=f"alert: rules unreadable: {e}"[:300])
                out(f"{name}: rules unreadable, keeping the last caps: {e}")
            rules_bad = True
        try:
            _live(name, watcher.cost_of(state, spend, model), last_change)
        except OSError as e:  # the other runs miss this run's figure for a tick; the watch goes on
            journal.append("watch", task=name, what=f"alert: live spend not written: {e}"[:300])
        decisions = watcher.assess(state, spend, model, spent_today=_spent_today(name), silent_for_s=now - last_change, provider=provider,
                                   spent_week=_spent_week(provider) if watcher.is_metered(spend, provider) else 0.0)
        for d in decisions:
            kind_of = d.split(":")[0]  # one row per kind of decision, not one per tick
            if kind_of not in told:
                journal.append("watch", task=name, what=d, **(watcher.park_resume(d, time.time()) if kind_of == "park" else {}))
                out(f"{name}: {d}")
                told.add(kind_of)
                if kind_of == "handoff":  # the watcher delivers the word itself where it can (Pi); Claude's hook does it at the context mark
                    procs.tell(pane, f"Hand off now ({d.split(': ', 1)[1]}). Finish this step, commit, update {handoff.name} so a successor "
                                     f"can continue without asking, and end your turn with the exact line {HANDOFF_READY}.")
        if any(d.startswith("park") for d in decisions):
            if state.get("rate_limited"):
                cli_worker.note_quota(journal.STATE, provider)  # #8216: the [cli_workers] overflow reads this
            procs.stop(pane)
            end = "parked"
            break
        if feed is not None:
            if (Path(feed) / "stop").exists():
                procs.stop(pane)
                end = "lane-done"
                break
            nxt = Path(feed) / f"msg-{seq + 1}.txt"
            if not outstanding and nxt.exists():
                seq, base, sent_turn, outstanding = seq + 1, procs.head(), state.get("turns", 0), True
                words = f"Read {nxt} and do what it says; end your turn with the DONE line it names."
                sent = {"prompts": state.get("prompts", -1), "text": state.get("last_text", ""), "at": now, "words": words, "again": 0, "id": f"{name}:msg-{seq}", "acked": False}
                ok = procs.tell(pane, words)
                journal.append("watch", task=name, what=f"sent: message {seq}", message=sent["id"], submitted=ok)
        delivered = state.get("prompts", 0) > sent["prompts"] if "prompts" in state else state.get("turns", 0) > sent_turn
        if delivered and outstanding and sent["words"] and not sent.get("acked"):
            sent["acked"] = True  # #8259: the session log's prompt count rose: the worker received this message
            journal.append("watch", task=name, what=f"ack: message {seq} reached the session after {int(now - sent['at'])} s", message=sent["id"], again=sent["again"])
        if outstanding and sent["words"] and not delivered and now - sent["at"] >= REDELIVER_S * (sent["again"] + 1) and sent["again"] < REDELIVERIES:
            sent["again"] += 1  # the Enter was swallowed or the paste lost: the loop delivers again, for any session
            journal.append("watch", task=name, what=f"redeliver: message {seq} started no turn in {int(now - sent['at'])} s (attempt {sent['again']})")
            (procs.redeliver or procs.tell)(pane, sent["words"])
        idle = state.get("idle") and outstanding and state.get("turns", 0) > sent_turn and delivered and state.get("last_text", "") != sent["text"]
        m = done.search(state.get("last_text", "")) if idle else None
        edits = sum(n for k, n in state.get("tool_calls", {}).items() if k in EDIT_TOOLS)
        # #8484: commit age apart from log activity; the head (a git call) is read on a new Edit/Write and every tenth of the stall
        if outstanding and delivered and not idle and feed is not None and (edits != stall["edits"] or now - stall["seen"] >= COMMIT_STALL_S / 10) and (hn := procs.head()):
            stall["seen"] = now
            if hn != stall["head"] or edits != stall["edits"]:  # a new commit or a new Edit/Write: the writer is working, not polling
                stall.update(head=hn, at=now, nudged=None, edits=edits)
            if hn != base and now - stall["at"] >= COMMIT_STALL_S:
                if stall["nudged"] is None:
                    stall["nudged"] = now
                    words = f"Your branch has been at {hn[:7]} for {int((now - stall['at']) // 60)} min with no new commit: if the step is finished, end your turn with the exact line DONE {hn[:7]}; do not poll."
                    journal.append("watch", task=name, what=f"nudge: {words}")
                    procs.tell(pane, words)
                elif now - stall["nudged"] >= COMMIT_STALL_S:
                    journal.append("watch", task=name, what=f"commit-stall: the branch is at {hn[:9]}, no new commit after a nudge: the head is checked as it stands")
                    step_done(hn, True, unsaid=True)
                    continue
        head = procs.head() if idle else ""
        said = bool(m and head and head.startswith(m.group(1)))
        red = ""
        if said and predicts < PREDICT_ROUNDS:
            try:
                red = procs.predict(head)
                head = procs.head() or head  # #7313: the prediction may have rewritten trailers, so the step is recorded at the new head
            except (OSError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as e:  # ruff off the PATH, no harness.toml key, git: the ladder judges
                journal.append("watch", task=name, what=f"predict failed: {type(e).__name__}: {e}"[:300])
                if isinstance(e, FileNotFoundError):
                    _missing_tool_alert(str(e.filename or e.args[0] if e.args else "?"))
        if red.startswith(PINNED_RED) and pinned_told:  # #7762: a pinned diff is the manager's call at the check, never a round of asking
            journal.append("watch", task=name, what=f"predicted red is a pinned diff the worker stands by: the DONE goes to the check: {red[:200]}")
            red = ""
        if red:  # local.speed.worker-predicts-red-before-done: the session fixes it, the ladder is not spent
            predicts += 1
            words = f"Your DONE is red under the ladder's cheap rungs (merge commits, the pinned guards, ruff); fix it, commit, and end your turn with the DONE line again:\n{red}"
            if red.startswith(PINNED_RED):
                pinned_told, words = True, PINNED_WORDS + red
            journal.append("watch", task=name, what=f"predicted red: {red[:200]}")
            procs.tell(pane, words)
            sent["at"], sent["text"] = now, state.get("last_text", "")
            continue
        if idle and not m and feed is not None and (w := BLOCKED.search(state.get("last_text", ""))):
            step_done(head, head != base, waiting=f"BLOCKED: {w.group(1)[:480]}")  # #7762: the queue sets the step aside (parked), with no ask alert
            continue
        if idle and not m and feed is not None and (w := WAITING.search(state.get("last_text", ""))):
            step_done(head, head != base, waiting=w.group(1)[:500])  # #6855: the queue raises the ask alert from this row; the session stays
            continue
        ended = (hook_turn(name, sent["at"]) or (state.get("last_text", "") if idle else "")) if feed is not None and outstanding and delivered else ""
        if ended and not DONE.search(ended) and not WAITING.search(ended) and not BLOCKED.search(ended) and HANDOFF_READY not in ended:
            hd = procs.head()
            tail = ended.strip()[-300:]
            if not running_nudged and RUNNING.search(tail) and not tail.endswith("?"):
                running_nudged = True  # one nudge, no alert row; the next such turn takes the path below
                words = RUNNING_NUDGE.format(sha=hd[:7])
                journal.append("watch", task=name, what=f"nudge: {words}")
                journal.append("auto", rule="waiting-still-running-nudged", task=name, detail=f"the turn ended on a running command: nudged, no alert: {tail[-200:]}")
                procs.tell(pane, words)
                sent["at"], sent["text"] = now, state.get("last_text", "")  # the hook's old file and this text say nothing about the reply
                continue
            ended_ticks += 1
            if ended_ticks == 1:
                journal.append("watch", task=name, what=f"turn-ended-no-done: {tail}")
                if tail.endswith("?"):  # a question: the same ask alert as WAITING, answered by send-back into this session
                    step_done(hd, hd != base, waiting=tail)
                    continue
                words = f"Your turn ended without the DONE line: end your turn with the exact line DONE {hd[:7]}"
                journal.append("watch", task=name, what=f"nudge: {words}")
                procs.tell(pane, words)
                sent["at"] = now  # the hook's file from before the nudge says nothing about the reply
            elif ended_ticks >= 3:
                step_done(hd, hd != base, waiting=f"the turn ended with no DONE or WAITING line: {tail}")
                continue
        elif ended_ticks:
            ended_ticks = 0  # a turn that went on after the nudge starts the count again
        unsaid = unsaid + 1 if head and head != base and not said and not ended_ticks else 0
        if unsaid == 2 and not nudged:
            words = f"Your branch has commits and your turn ended without the DONE line: end your turn with the exact line DONE {head[:7]}"
            journal.append("watch", task=name, what=f"nudge: {words}")
            out(f"{name}: nudged for the DONE line ({head[:7]})")
            procs.tell(pane, words)
            unsaid, nudged = 0, True
        elif unsaid >= 2:  # one nudge only: a reply with no line must not reset it into a nudge loop
            journal.append("watch", task=name, what=f"done-unsaid: the branch is at {head[:9]}, idle, no DONE line after a nudge")
            if feed is not None:
                step_done(head, True, unsaid=True)
                continue
            procs.stop(pane)
            end = "done-unsaid"
            break
        if said and feed is not None:
            step_done(head, head != base)
        elif m:
            if said and head != base:
                procs.stop(pane)
                end = "done"
                break
            if "false-done" not in told:  # the worker's word is not the record: the branch did not move, or names another sha
                journal.append("watch", task=name, what=f"false done: the branch head is {head[:9] or 'unknown'}, the DONE line says {m.group(1)}")
                out(f"{name}: false done ({m.group(1)} vs {head[:9]})")
                told.add("false-done")
        if state.get("idle") and state.get("turns", 0) >= 1 and HANDOFF_READY in state.get("last_text", ""):  # #8415: never before a turn of its own
            if gen >= max_generations:
                procs.stop(pane)
                end = "parked"
                journal.append("watch", task=name, what=f"park: {gen} generations, the cap")
                break
            procs.stop(pane)
            idle_handoffs = idle_handoffs + 1 if procs.head() == base0 else 0
            if idle_handoffs >= 2:
                end = "parked"  # the cost row after the loop records this session once, ending parked
                journal.append("watch", task=name, what=f"park: {idle_handoffs} handoffs in a row with no new commit; another generation would only repeat the same context")
                break
            handoff_at = [x for x in handoff_at if now - x < HANDOFF_WINDOW_S] + [now]
            if len(handoff_at) >= HANDOFF_BURST:  # #8415: a loop of quick handoffs spends the budget and advances nothing
                end = "parked"
                journal.append("watch", task=name, what=f"alert: {len(handoff_at)} handoffs in {HANDOFF_WINDOW_S // 60} min: the lane stops; read the handoff and the last session before another starts")
                break
            spent_now = watcher.cost_of(state, spend, model)
            journal.append("cost", task=name, model=model, provider=provider, usd=round(spent_now, 4),
                           tokens=state.get("tokens", 0), turns=state.get("turns", 0), seconds=int(now - started), end="handoff",
                           generation=gen, **label, **reading_of(first_commit))
            if state.get("file"):
                retired.add(state["file"])
            stale = (state.get("turns"), state.get("tokens"))
            mark.update(c_usd=mark["c_usd"] + max(spent_now - mark["usd"], 0.0), c_turns=mark["c_turns"] + max(state.get("turns", 0) - mark["turns"], 0),
                        c_tokens=mark["c_tokens"] + (0 if first_commit or mark["c_first"] is not None else state.get("tokens", 0)),
                        c_first=mark["c_first"] if mark["c_first"] is not None else first_commit["tokens_before_first_commit"] + mark["c_tokens"] if first_commit else None, usd=0.0, turns=0)  # local.report.cost-per-landing-by-step: the step keeps what this generation spent
            _live(name, 0.0)  # the cost row now holds it; the successor starts from nothing
            gen += 1
            slim_handoff(handoff, name, gen - 1)
            b = Path(worktree) / f".builder-brief-{name}-{gen}.txt"
            b.write_text(successor_brief(name, gen, worktree, handoff))
            pane = procs.start(root, worktree, b, name, model, tmux_session, **xs)
            journal.append("worker", task=name, pane=pane, model=model, kind=kind, worktree=str(worktree), generation=gen, **label)
            out(f"{name}: handoff, generation {gen} started")
            started = last_change = procs.now()
            seen, state, told, unsaid, nudged, sent_turn = None, {}, set(), 0, False, -1
            sent = {"prompts": -1, "text": "", "at": procs.now(), "words": "", "again": 0}
            base0, first_commit = procs.head(), None
            continue
    if state.get("file") not in retired:  # #8415: a session's own tokens are recorded once
        journal.append("cost", task=name, model=model, provider=provider, usd=round(watcher.cost_of(state, spend, model), 4),
                       tokens=state.get("tokens", 0), turns=state.get("turns", 0), seconds=int(procs.now() - started), end=end,
                       generation=gen, **label, **reading_of(first_commit))
    _live(name, None)
    out(f"{name}: {end}")
    return end
