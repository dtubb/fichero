"""dev-workflows.pool.machines-declare-capabilities (#6887): a `[machines]` entry that declares `role` says how much that Mac may run.
Entries without `role` (the measure machines) are not machines here and change nothing; with none, the router routes as before."""
from __future__ import annotations

from dataclasses import dataclass

REQUIRED = ("cores", "ram_gb", "check_slots", "build_slots", "test_workers", "min_free_gb", "work_root", "checks_beside_build")
ROLES = ("runner", "land")


@dataclass(frozen=True)
class Machine:
    name: str
    role: str                 # "runner": checks and builds; "land": git, merges, the journal, the console (a check only when spare)
    cores: int
    ram_gb: int
    check_slots: int          # check rungs at once
    build_slots: int          # builds at once, each under its own lock
    test_workers: int         # pytest-xdist workers per check slot
    min_free_gb: float        # less free on its work disk: no new work
    work_root: str            # the full path of its work dir (on its external disk)
    checks_beside_build: int  # a build only while at most this many checks run; a check beside a build only under it
    ssh: str = ""             # the ssh host its [check].remote / build_remotes entries name (a runner's is required)
    spare: bool = False       # land only: a check may run here when every runner slot is busy and its load is low


def declared(doc: dict) -> tuple[Machine, ...]:
    """The machines of a parsed harness.toml: only `[machines]` entries with `role`. A missing key is an error, never a default.
    Once any entry declares a role, every runner host in [check].remote, build_remote(s) and night_build_remotes must be a runner's
    `ssh`, else ValueError."""
    out = []
    for name, e in (doc.get("machines") or {}).items():
        if not isinstance(e, dict) or "role" not in e:
            continue
        if e["role"] not in ROLES:
            raise ValueError(f"[machines].{name}: role {e['role']!r} is not one of {ROLES}")
        if missing := [k for k in (*REQUIRED, *(("ssh",) if e["role"] == "runner" else ())) if k not in e]:
            raise ValueError(f"[machines].{name}: missing {', '.join(missing)}")
        out.append(Machine(name=name, role=e["role"], ssh=e.get("ssh", ""), spare=bool(e.get("spare", False)), **{k: e[k] for k in REQUIRED}))
    if not out:
        return ()
    c = doc.get("check") or {}
    remote = c.get("remote", [])
    entries = [*([remote] if isinstance(remote, str) else remote), c.get("build_remote", ""), *c.get("build_remotes", ()),
               *c.get("night_build_remotes", ())]
    hosts = {m.ssh for m in out if m.role == "runner"}
    if stray := sorted({h for x in entries if x and x != "local" and (h := x.partition(":")[0]) not in hosts}):
        raise ValueError(f"[machines]: no runner declares the host(s) {stray} that [check] names")
    return tuple(out)
