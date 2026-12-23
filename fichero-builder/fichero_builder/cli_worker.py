"""Headless CLI workers on other providers (#8216): `codex` (`codex exec`) and `antigravity` (`agy --print`), run in the jailed worktree
under their own sandbox flag. Same contract as a Claude Code worker: the brief is the prompt, the worker works in the worktree and ends
with DONE <sha> or WAITING. A CLI has one prompt: a later message (a fix round) starts it again with the words as its prompt, on the
same tree. Binary, extra arguments and the routing switch are `harness.toml` [cli_workers]; the model name is the [models] role's, never
code. Imports nothing from the engine but `session` (the same state shape every worker kind returns)."""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

from fichero_builder import session

HARNESS = {"codex": "Codex", "antigravity": "Antigravity"}  # provider -> the HARNESS words of the Written-By trailer
KIND = {"codex": "codex", "antigravity": "agy"}  # provider -> `builder run --kind`
PROVIDER = {v: k for k, v in KIND.items()}
KINDS = tuple(PROVIDER)
ADMITTED: tuple[str, ...] = ()  # providers whose adapter has run one real step to READY (spec adapter admission); empty until a real-run row says otherwise
NO_MODEL = ("", "default")  # a role whose model is "default" starts the CLI on its own efficient default
TOKENS = re.compile(r"tokens? used[:\s]+([\d,]+)|([\d,]+)\s+tokens?\b", re.I)
HOLD_S = 3600  # overflow holds this long after Claude Code's last usage-limit park, unless [cli_workers].overflow_hold_min says otherwise
QUOTA_FILE = "quota-hit.json"
LINGER = 3  # ticks a finished CLI stays "alive": the loop reads its last text, nudges a missing DONE line


def argv(provider: str, model: str, prompt: str, cfg: dict | None = None, sandbox: str = "workspace-write", before: tuple[str, ...] = ()) -> list[str]:
    """The CLI's command line; `cfg` is [cli_workers] (its `<provider>.bin` and `<provider>.args` override the program and add arguments).
    `sandbox` and `before` (codex: arguments ahead of the prompt) let a read-only review use the same line."""
    row = (cfg or {}).get(provider) or {}
    flag = [] if model in NO_MODEL else [("-m" if provider == "codex" else "--model"), model]
    base = row.get("bin") or ("codex" if provider == "codex" else "agy")
    extra = list(row.get("args") or [])
    if provider == "codex":
        return [base, "exec", "--sandbox", sandbox, *flag, *before, *extra, prompt]
    if provider == "antigravity":
        return [base, "--print", prompt, "--sandbox", *flag, *extra]
    raise ValueError(f"no CLI worker for provider {provider!r}")


def prompt_text(brief: str, trailer: str) -> str:
    """The brief, then the two rules a CLI worker does not get from a system prompt."""
    return (f"{brief.rstrip()}\n\nEvery commit message ends with exactly this last line: {trailer}\n"
            "End your turn with the line DONE <short sha of the branch head>, or WAITING: <dependency|tool|brief|owner>: <one line> when you need an answer.")


def admitted_kind(provider: str, role: str) -> str:
    """`builder run --kind` for a CLI provider; RuntimeError (the step does not start) until its adapter is in ADMITTED."""
    if provider not in ADMITTED:
        raise RuntimeError(f"[models].{role} runs on {provider!r}, whose adapter has not run one real step to READY (adapter admission): the step does not start")
    return KIND[provider]


def tail(path: Path, n: int = 65536) -> str:
    """The last `n` bytes of the CLI's log: each tick reads the end, never the whole file (ponytail: a `tokens used` line older than that is missed)."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - n))
        cut = f.tell() > 0
        text = f.read().decode(errors="replace")
    return text.split("\n", 1)[-1] if cut and "\n" in text else text  # the window starts mid-line: drop the cut line


def parse_log(text: str, exit_code: int | None, earlier: int = 0) -> dict:
    """The session-state dict `run` reads, from the CLI's output. It is idle once the process has exited; a non-zero exit whose output
    names a quota or a limit is `rate_limited`; tokens are the CLI's own count (the last `tokens used N`), plus earlier runs' (no price: 0 USD)."""
    s = {**session.EMPTY, "tool_calls": session.Counter(), "started": True, "turns": 1}
    hits = TOKENS.findall(text)
    s["tokens"] = earlier + (int((hits[-1][0] or hits[-1][1]).replace(",", "")) if hits else 0)
    s["last_text"] = text[-2000:]
    if exit_code is not None:
        s["idle"] = True
        if exit_code and session.QUOTA.search(text[-2000:]):
            s["rate_limited"] = True
        elif exit_code:
            s["error"] = f"exit {exit_code}: {text[-200:].strip()}"
    return s


def config(root) -> dict:
    import tomllib
    f = Path(root) / "harness.toml"
    return tomllib.loads(f.read_text()).get("cli_workers", {}) if f.is_file() else {}


def cli_procs(*, root, provider: str, model: str, trailer: str, log_dir, cfg: dict | None = None, wall=None, popen=subprocess.Popen):
    """The Procs for `run`: start = the CLI on the brief; read = its log parsed; tell = a fresh run on the words once it has exited."""
    from fichero_builder.run import Procs, _head

    log_dir = Path(log_dir)
    st: dict = {"proc": None, "wt": None, "n": 0, "earlier": 0, "log": None, "exit_reads": 0}

    def launch(prompt: str) -> str:
        log_dir.mkdir(parents=True, exist_ok=True)
        if st["log"]:
            st["earlier"] = parse_log(tail(st["log"]), 0, st["earlier"])["tokens"]
            st["log"].unlink()  # its tokens are carried in `earlier`
        st["n"] += 1
        st["exit_reads"] = 0
        st["log"] = log_dir / f"{provider}-{st['n']}.log"
        with open(st["log"], "wb") as f:
            st["proc"] = popen(argv(provider, model, prompt, cfg), cwd=st["wt"], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                               start_new_session=True)
        return f"{KIND[provider]}:{st['proc'].pid}"

    def start(root_, worktree, brief, name, model_, tmux_session, effort=None) -> str:
        if wall and (bad := wall(root_)):
            raise RuntimeError("; ".join(bad))
        st["wt"] = str(worktree)
        return launch(prompt_text(Path(brief).read_text(), trailer))

    def read():
        if not st["log"]:
            return None
        code = st["proc"].poll()
        st["exit_reads"] += code is not None
        return parse_log(tail(st["log"]), code, st["earlier"])

    def alive(handle) -> bool:
        """Running, or exited less than LINGER reads ago: `run` reads the DONE line (and nudges one that is missing) before it calls the worker gone."""
        if st["proc"] is not None and (st["proc"].poll() is None or st["exit_reads"] <= LINGER):
            return True
        if st["log"]:
            st["log"].unlink(missing_ok=True)  # gone: `run` ends without a stop call, so the last log goes here
            st["log"] = None
        return False

    def tell(handle, words):
        if st["proc"] is not None and st["proc"].poll() is not None:
            launch(prompt_text(words, trailer))

    def stop(handle):
        p = st["proc"]
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        if st["log"]:
            st["log"].unlink(missing_ok=True)  # the run's last log goes with the run; `read` then returns None
            st["log"] = None

    return Procs(start=start, alive=alive, stop=stop, read=read,
                 head=lambda: _head(st["wt"]) if st["wt"] else "", tell=tell)


def provider_usage(rows: list[dict], day: str = "") -> list[dict]:
    """Today's worker sessions per provider from the journal's `cost` rows: sessions, tokens, USD (0 for a subscription CLI)."""
    day = day or time.strftime("%Y-%m-%d")
    out: dict[str, dict] = {}
    for r in rows:
        if r.get("event") == "cost" and str(r.get("ts", "")).startswith(day) and r.get("provider"):
            u = out.setdefault(r["provider"], {"provider": r["provider"], "sessions": 0, "tokens": 0, "usd": 0.0})
            u["sessions"] += 1
            u["tokens"] += int(r.get("tokens") or 0)
            u["usd"] = round(u["usd"] + float(r.get("usd") or 0), 4)
    return sorted(out.values(), key=lambda u: u["provider"])


def note_quota(state_dir, provider: str, now: float | None = None) -> None:
    """Claude Code's worker hit its usage limit: the time is kept for `routed_role`."""
    f = Path(state_dir) / QUOTA_FILE
    try:
        d = json.loads(f.read_text())
    except (OSError, ValueError):
        d = {}
    d[provider] = now or time.time()
    f.write_text(json.dumps(d))


def route(root, lane: dict, step: dict, own_role: str, lane_ids: list[str]) -> None:
    """At a start: `step["routed_role"]` is the switch's role for a lane with none of its own (cleared first, one `routed` row when set)."""
    from fichero_builder import journal
    step.pop("routed_role", None)
    if not own_role and (role := routed_role(config(root), journal.STATE, lane["id"], lane_ids)):
        step["routed_role"] = role
        journal.append("queue", lane=lane["id"], step=step["step"], state="routed", detail=f"[cli_workers] sends this start to the role {role!r}")


def routed_role(cfg: dict, state_dir, lane_id: str, lane_ids: list[str], now: float | None = None) -> str:
    """The [models] role a lane with no role of its own runs on under the switch, else ''. `lanes = N`: the first N lanes (by id) go to
    `role`; `overflow = true`: every lane does while Claude Code's last usage-limit park is within `overflow_hold_min` (default 60) of
    `overflow_role` (default `role`). Off, the default, is ''."""
    if lane_id in sorted(lane_ids)[:int(cfg.get("lanes", 0))] and cfg.get("role"):
        return cfg["role"]
    if cfg.get("overflow") and (role := cfg.get("overflow_role") or cfg.get("role")):
        try:
            hit = json.loads((Path(state_dir) / QUOTA_FILE).read_text()).get("claude-code", 0)
        except (OSError, ValueError):
            return ""
        if (now or time.time()) - hit < 60 * float(cfg.get("overflow_hold_min", HOLD_S / 60)):
            return role
    return ""
