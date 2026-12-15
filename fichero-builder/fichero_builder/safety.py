"""Phase 0 of the builder throughput plan (#7762, docs/contributor_manual/specs/harness/builder-throughput.md): a deploy of the
builder never stops the line.

- local.safe.known-good-sha: the state dir's `builder-good.json` holds the last builder code sha that ran `[loop].good_after_min`
  minutes with at least one landing and no canary condition.
- `builder rollback` writes the state dir's `follow.pin`; the loop's follow (queue.follow_landed) moves its checkout to the pinned
  sha, re-execs, and follows no newer tip while the pin stands; `--release` removes the pin.
- local.safe.canary-reverts: after a re-exec onto a sha that is not the known-good one, four conditions are watched; `[loop].canary`
  decides what a trip does ("off": nothing, "alert": one alert, "revert": the alert and a rollback, at most once in 6 hours).

A trip never touches a worker session, a check or a train: it writes an alert row and, at most, the pin file."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from fichero_builder import journal

GOOD_FILE = "builder-good.json"
PIN_FILE = "follow.pin"
RUN_FILE = "builder-running.json"  # {sha, since}: when the running sha first ran (a re-exec onto the same sha keeps it)
CANARY_FILE = "canary.json"  # {reverted_at}: the 6-hour limit on automatic rollbacks survives a re-exec
REVERT_EVERY_S = 6 * 3600
NO_LANDING_S = 90 * 60
SLOW_TICK_S = 60.0
SLOW_TICKS = 3
MARKERS = (b'"state": "landed"', b'"state": "lane-error"', b'"state": "slots-cfg-refused"')


def _read(name: str) -> dict:
    try:
        d = json.loads((journal.STATE / name).read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _write(name: str, d: dict) -> None:
    journal.STATE.mkdir(parents=True, exist_ok=True)
    tmp = journal.STATE / f".{name}.tmp"
    tmp.write_text(json.dumps(d, sort_keys=True) + "\n")
    tmp.replace(journal.STATE / name)


def good() -> dict:
    """The known-good record: {sha, at, since, landings}; {} when none was recorded."""
    return _read(GOOD_FILE)


def pin() -> dict:
    """The rollback pin: {sha, from, at, why}; {} when the loop follows the tip."""
    return _read(PIN_FILE) if (journal.STATE / PIN_FILE).is_file() else {}


def pinned() -> bool:
    return (journal.STATE / PIN_FILE).is_file()


def head_sha(root) -> str:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def _stamp(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))


def live_root() -> str:
    try:
        return (journal.STATE / "live-root").read_text().strip()
    except OSError:
        return ""


def rollback(root, to: str = "", release: bool = False, why: str = "by hand") -> tuple[int, str]:
    """`builder rollback`: pin the loop's follow to the known-good sha (or `to`); `release` removes the pin and the next follow goes to
    the tip. The loop does the checkout and the re-exec at its next follow (queue.follow_landed); this writes only the state dir."""
    st = journal.STATE
    if release:
        if not pinned():
            return 0, "no rollback pin: the loop follows the tip"
        old = pin()
        (st / PIN_FILE).unlink(missing_ok=True)
        (st / "follow.tip").unlink(missing_ok=True)  # the tip is followed again even if it did not move meanwhile
        (st / "follow.now").touch()
        journal.append("loop", state="rollback-released", sha=old.get("sha", ""), detail=f"the rollback pin to {old.get('sha', '')[:9]} is removed: the next follow goes to the tip")
        return 0, f"released the pin to {old.get('sha', '')[:9]}: the loop follows the tip at its next follow"
    sha = to or good().get("sha", "")
    if not sha:
        return 1, f"REFUSED: no known-good sha recorded yet ({st / GOOD_FILE}); name one with --to <sha>"
    if root:
        r = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(root), "rev-parse", "-q", "--verify", f"{sha}^{{commit}}"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            sha = r.stdout.strip()
        elif to:
            return 1, f"REFUSED: {to} is not a commit in {root}"
    head = head_sha(root) if root else ""
    _write(PIN_FILE, {"sha": sha, "from": head, "at": _stamp(time.time()), "why": why})
    st.mkdir(parents=True, exist_ok=True)
    (st / "follow.now").touch()
    journal.append("loop", state="rollback-pinned", sha=sha, detail=f"rollback from {head[:9] or '?'} to {sha[:9]} ({why}): the loop's next follow moves its checkout there and holds it")
    return 0, f"pinned the loop to {sha[:9]} (from {head[:9] or '?'}): it moves there at its next follow and re-execs; `builder rollback --release` follows the tip again"


def ignored_key_row(keys: list[str], seen: set) -> None:
    """While the pin stands, a [check] key the pinned code does not know is left out with one `rules` row naming it."""
    for k in keys:
        if k not in seen:
            seen.add(k)
            journal.append("rules", state="ignored-while-rolled-back", key=k, detail=f"[check].{k} is unknown to the rolled-back code: left out while the rollback pin stands")


class Watch:
    """The loop's known-good recorder and canary, one per process (a re-exec starts a new one: the canary's window opens there)."""

    def __init__(self, root, now: float | None = None, sha: str | None = None):
        self.root = str(root)
        self.started = time.time() if now is None else now
        self.sha = head_sha(root) if sha is None else sha
        self.slow = 0
        self.tripped: dict[str, str] = {}  # condition -> what: each trips once a process (the no-landing one once a spell)
        self.waiting_since = 0.0
        run = _read(RUN_FILE)
        if run.get("sha") != self.sha and self.sha:
            run = {"sha": self.sha, "since": self.started}
            _write(RUN_FILE, run)
        self.since = float(run.get("since", self.started))

    def _rows(self) -> list[dict]:
        return journal.read_cached(markers=MARKERS)

    def tick(self, took: float, waiting: bool, now: float | None = None, mode: str = "", canary_min: float = 30.0,
             good_after_min: float = 60.0, alert=None) -> list[str]:
        """One tick: `took` the tick's seconds, `waiting` a step sat in `done` or `train` this tick. Returns the conditions tripped now."""
        now = time.time() if now is None else now
        rows = self._rows()
        start, since = _stamp(self.started), _stamp(self.since)
        landings = [r for r in rows if r.get("event") == "queue" and r.get("state") == "landed"]
        last_landing = max((r.get("ts", "") for r in landings), default="")
        good_sha = good().get("sha", "")
        watch_deploy = bool(self.sha) and self.sha != good_sha and now - self.started < canary_min * 60
        self.slow = self.slow + 1 if took > SLOW_TICK_S else 0
        found: dict[str, str] = {}
        if watch_deploy:
            errs = [r for r in rows if r.get("ts", "") >= start and r.get("event") == "loop" and r.get("state") == "lane-error"]
            if errs:
                found["lane-error"] = f"{len(errs)} lane-error row(s) since the re-exec onto {self.sha[:9]} (first: {errs[0].get('lane', '?')} at {errs[0].get('ts', '')})"
            refused = [r for r in rows if r.get("ts", "") >= start and r.get("event") == "slots" and r.get("state") == "slots-cfg-refused"]
            if refused:
                found["slots-cfg-refused"] = f"{len(refused)} slots-cfg-refused row(s) since the re-exec onto {self.sha[:9]}: {str(refused[-1].get('detail', ''))[:150]}"
            if self.slow >= SLOW_TICKS:
                found["slow-ticks"] = f"{self.slow} ticks in a row over {SLOW_TICK_S:g} s since the re-exec onto {self.sha[:9]} (last {took:.0f} s)"
        if waiting:
            self.waiting_since = self.waiting_since or now
            quiet_from = max(self.waiting_since, time.mktime(time.strptime(last_landing, "%Y-%m-%dT%H:%M:%S")) if last_landing else 0.0)
            if now - quiet_from >= NO_LANDING_S:
                found["no-landing"] = f"no landing for {int((now - quiet_from) // 60)} min while a step waited in done or train the whole time (last landing {last_landing or 'none'})"
        else:
            self.waiting_since = 0.0
            self.tripped.pop("no-landing", None)  # a new spell may trip again
        if last_landing and _stamp(now - NO_LANDING_S) <= last_landing:
            self.tripped.pop("no-landing", None)
        new = [k for k in found if k not in self.tripped]
        for k in new:
            self.tripped[k] = found[k]
            self._trip(k, found[k], mode, good_sha, now, alert)
        deploy_trips = [k for k in self.tripped if k != "no-landing"]
        if (self.sha and not deploy_trips and "no-landing" not in found and now - self.since >= good_after_min * 60
                and sum(1 for r in landings if r.get("ts", "") >= since) >= 1):
            n = sum(1 for r in landings if r.get("ts", "") >= since)
            g = good()
            if g.get("sha") != self.sha or int(g.get("landings", 0)) < n:
                _write(GOOD_FILE, {"sha": self.sha, "at": _stamp(now), "since": since, "landings": n})
                if g.get("sha") != self.sha:
                    journal.append("loop", state="known-good", sha=self.sha, landings=n, detail=f"{self.sha[:9]} ran {int((now - self.since) // 60)} min with {n} landing(s) and no canary condition: the known-good sha")
        return new

    def _trip(self, cond: str, what: str, mode: str, good_sha: str, now: float, alert) -> None:
        mode = (mode or "off").lower()
        if mode not in ("alert", "revert"):
            return
        journal.append("loop", state="canary", condition=cond, sha=self.sha, mode=mode, detail=what[:300])
        reverted = ""
        if mode == "revert" and good_sha and good_sha != self.sha and not pinned():
            last = float(_read(CANARY_FILE).get("reverted_at", 0) or 0)
            if now - last >= REVERT_EVERY_S:
                rc, msg = rollback(self.root, good_sha, why=f"canary: {cond}")
                if rc == 0:
                    _write(CANARY_FILE, {"reverted_at": now, "sha": self.sha, "to": good_sha, "condition": cond})
                    reverted = f"; rolled back to the known-good {good_sha[:9]}"
            else:
                reverted = f"; no rollback: one was made {int((now - last) // 60)} min ago (at most one in 6 h)"
        if alert is not None:
            alert("-", "canary", f"canary {cond} on builder code {self.sha[:9]}: {what}{reverted}", str(journal.path()), [])

