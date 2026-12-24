"""local.reliable.stuck-run-says-why: what a killed idle Swift run was doing: its last output lines, its processes and its phase."""
from __future__ import annotations

import re
from pathlib import Path

LINES = 40
PS_STATE = "ps -axo pid=,stat=,command="
CASE = re.compile(r"Test Case '([^']+)' started\.|^◇ Test (?!run )(.+?) started\.")
PHASES = (  # the phase a line shows; the newest line that shows one wins
    ("sign", re.compile(r"\bCodeSign\b|\bcodesign\b|Signing Identity|provisioning profile", re.I)),
    ("resolve", re.compile(r"Resolve Package Graph|Computing version for|Fetching from|Updating https|Cloning https|Resolved source packages|Fetching https")),
    ("build", re.compile(r"^(?:CompileSwift|SwiftCompile|CompileC|Ld |Libtool|SwiftDriver|PhaseScriptExecution|ProcessInfoPlistFile|Build description|Planning)")),
)


def _text(row: dict) -> str:
    log = Path(row.get("log") or "/nonexistent")
    return log.read_text(errors="replace") if log.is_file() else f"{row.get('stdout_tail') or ''}\n{row.get('stderr_tail') or ''}"


def evidence(row: dict, procs: list[str]) -> dict:
    """{phase, case, last_lines (the last 40), procs, why}: `why` is the phase and the last line, for the alert. The phase is read from the
    newest output line that shows one (resolve, build, sign, test); `unknown` when none does."""
    lines = [ln for ln in _text(row).splitlines() if ln.strip()][-LINES:]
    phase, case = "unknown", ""
    for ln in reversed(lines):
        if m := CASE.search(ln):
            phase, case = "test", m.group(1) or m.group(2)
            break
        if hit := next((p for p, rx in PHASES if rx.search(ln)), ""):
            phase = hit
            break
    last = lines[-1][:200] if lines else "no output"
    return {"phase": phase, "case": case, "last_lines": lines, "procs": procs,
            "why": f"phase {phase}{f' ({case})' if case else ''}; last line: {last}"}


SAMPLE = "sample {pid} 1 2>&1 | awk '/Call graph:/{{on=1}} on && n < 12 {{print; n++}}'"  # a 1 s sample: the first lines of its call graph


def waits_on(ssh, host: str, pids: list[int]) -> str:
    """local.train.stall-says-what-it-waits-on (#8552): the tree's top process (the most %CPU, then the newest pid) as "pid state %CPU
    command", and the first call-graph lines of a 1 s `sample` of it; read before the kill."""
    seen = ssh(host, "ps -o pid=,stat=,pcpu=,command= -p " + ",".join(map(str, pids)), 30, probe=True)
    rows = []
    for ln in (seen.stdout.decode(errors="replace").splitlines() if not seen.returncode else []):
        f = ln.split(None, 3)
        if len(f) == 4 and f[0].isdigit() and re.fullmatch(r"[\d.]+", f[2]):
            rows.append((float(f[2]), int(f[0]), f[1], f[3]))
    if not rows:
        return "waits on: unknown (ps named none of its processes)"
    cpu, pid, stat, cmd = max(rows)
    got = ssh(host, SAMPLE.format(pid=pid), 30, probe=True)
    frames = " / ".join(x.strip() for x in got.stdout.decode(errors="replace").splitlines() if x.strip() and "Call graph" not in x)
    return f"waits on: pid {pid} {stat} {cpu:g}% {cmd[:160]}; sample: {frames[:600] if not got.returncode and frames else 'none read'}"


def kill(ssh, host: str, pids: list[int]) -> tuple[bool, list[str], str]:
    """`waits_on`, then each of `pids` on `host` recorded as "pid state command" and killed -9: (killed, the records, what it waited on)."""
    waits = waits_on(ssh, host, pids)
    seen = ssh(host, PS_STATE, 30, probe=True)
    procs = []
    for ln in (seen.stdout.decode(errors="replace").splitlines() if not seen.returncode else []):
        f = ln.split(None, 2)
        if len(f) == 3 and f[0].isdigit() and int(f[0]) in pids:
            procs.append(f"{f[0]} {f[1]} {f[2]}"[:240])
    return not ssh(host, "kill -9 " + " ".join(map(str, pids)), 30, probe=True).returncode, procs, waits
