#!/usr/bin/env python3
"""UX walkthrough: use the BUILT app through named journeys and record what it looks like (#8044, part 2).

Run in the fichero-ux session. Launches the app on the fixture library with the same hermetic launch contract as
ux_smoke.py, drives each journey step through the app's AppleScript verbs (System Events keystrokes only where no verb
exists: Settings, thumbnail scrolling), and after EVERY step saves a whole-window screenshot, the engine.log tail and any
new crash report. It writes index.md in the results dir (step, screenshot, what should be on screen). A model then reads
the index and the screenshots with scripts/ux_walkthrough_review_prompt.md and writes a verdict per journey.

Usage: python3 scripts/ux_walkthrough.py --app /path/to/Fichero.app [--out DIR] [--journey NAME ...]
Exit: 0 every step ran, 1 a step errored (the index still lists it), 2 usage.
"""

from __future__ import annotations

import argparse
import shutil
import signal
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ux_smoke  # noqa: E402  (the hermetic launch contract lives there)

ENGINE_LOG = Path.home() / "Library/Containers/app.fichero.fichero/Data/Library/Logs/Fichero/engine.log"
REPORTS_DIR = Path.home() / "Library/Logs/DiagnosticReports"
LOG_TAIL_LINES = 40


@dataclass(frozen=True)
class Step:
    name: str
    action: str  # tell | keys | quit | relaunch
    arg: str  # AppleScript command (may use {library} {letter} {photo} {workflow}) or System Events lines
    expect: str  # what should be on screen afterwards
    settle: float = 2.0


@dataclass(frozen=True)
class Journey:
    name: str
    steps: tuple[Step, ...]


@dataclass
class StepResult:
    journey: str
    step: Step
    ok: bool
    detail: str
    screenshot: str = ""
    log_tail: str = ""
    new_crashes: list[str] = field(default_factory=list)


OPEN_LIBRARY = Step("open library", "tell", 'open project "{library}"',
                    "Library pane lists the fixture library's folders and documents; no error banner.", 3.0)
JOURNEYS: tuple[Journey, ...] = (
    Journey("open-library", (OPEN_LIBRARY,)),
    Journey("open-a-pdf", (
        OPEN_LIBRARY,
        Step("open the letter", "tell", 'open node "{letter}"',
             "The letter is selected; Preview/Reader shows its pages, not a blank or spinner."),
    )),
    Journey("open-several", (
        OPEN_LIBRARY,
        Step("open the letter", "tell", 'open node "{letter}"', "The letter shows in the Reader."),
        Step("open the photo", "tell", 'open node "{photo}"',
             "The photo replaces the letter; the letter is not stuck on screen."),
        Step("select both", "tell", 'select nodes {{"{letter}", "{photo}"}}', "Both rows highlighted in the Library."),
    )),
    Journey("scroll-thumbnails", (
        OPEN_LIBRARY,
        Step("open the letter", "tell", 'open node "{letter}"', "Thumbnails visible for the letter's pages."),
        Step("scroll thumbnails down", "keys", "repeat 15 times\nkey code 125\nend repeat",
             "Thumbnails moved down smoothly; none blank, none overlapping."),
        Step("scroll thumbnails up", "keys", "repeat 15 times\nkey code 126\nend repeat",
             "Back at the top; same thumbnails as before."),
    )),
    Journey("run-workflow", (
        OPEN_LIBRARY,
        Step("run the nodes workflow", "tell", 'run workflow "{workflow}" on documents {{"{letter}"}}',
             "Activity pane shows the run starting; no error dialog.", 4.0),
    )),
    Journey("open-settings", (
        OPEN_LIBRARY,
        Step("open Settings", "keys", 'keystroke "," using command down',
             "A Settings window with readable, un-truncated controls."),
        Step("close Settings", "keys", 'keystroke "w" using command down',
             "Settings closed; the main window is intact."),
    )),
    Journey("quit-relaunch", (
        OPEN_LIBRARY,
        Step("quit", "quit", "", "The app has quit cleanly (no window; no crash report)."),
        Step("relaunch", "relaunch", "", "The app is back with the same library open, not a blank window.", 5.0),
    )),
)


def render_index(results: list[StepResult]) -> str:
    lines = ["# UX walkthrough", "",
             "| journey | step | result | screenshot | should be on screen |", "|---|---|---|---|---|"]
    for r in results:
        status = "ran" if r.ok else f"ERROR: {r.detail}"
        if r.new_crashes:
            status += f" (CRASH: {', '.join(r.new_crashes)})"
        cells = [r.journey, r.step.name, status, r.screenshot or "(none)", r.step.expect]
        lines.append("| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in cells) + " |")
    lines += ["", "## engine.log tail after each step", ""]
    for i, r in enumerate(results, 1):
        lines += [f"### {i}. {r.journey} / {r.step.name}", "```", r.log_tail.rstrip() or "(empty)", "```"]
    return "\n".join(lines) + "\n"


def tail_lines(path: Path, n: int = LOG_TAIL_LINES) -> str:
    try:
        return "\n".join(path.read_text(errors="replace").splitlines()[-n:])
    except OSError as exc:
        return f"(engine.log unreadable: {exc})"


def new_crash_reports(reports_dir: Path, seen: set[str]) -> list[str]:
    if not reports_dir.is_dir():
        return []
    found = sorted(p.name for p in reports_dir.iterdir()
                   if p.name.startswith("Fichero") and p.suffix in (".ips", ".crash") and p.name not in seen)
    seen.update(found)
    return found


@dataclass
class Runner:
    """Runs journeys through injected effects, so tests need no app. `act(step)` performs a step and returns
    (ok, detail); `shot(path)` saves the window and returns (ok, detail)."""
    out_dir: Path
    act: Callable[[Step], tuple[bool, str]]
    shot: Callable[[Path], tuple[bool, str]]
    log_path: Path = ENGINE_LOG
    reports_dir: Path = REPORTS_DIR
    sleep: Callable[[float], None] = time.sleep
    seen_crashes: set[str] = field(default_factory=set)

    def run(self, journeys: tuple[Journey, ...]) -> list[StepResult]:
        (self.out_dir / "screenshots").mkdir(parents=True, exist_ok=True)
        new_crash_reports(self.reports_dir, self.seen_crashes)  # baseline: only crashes from now on count
        results: list[StepResult] = []
        for journey in journeys:
            for n, step in enumerate(journey.steps, 1):
                ok, detail = self.act(step)
                self.sleep(step.settle)
                rel = f"screenshots/{journey.name}-{n:02d}-{step.name.replace(' ', '-')}.png"
                shot_ok, shot_detail = self.shot(self.out_dir / rel)
                if not shot_ok:
                    detail = "; ".join(x for x in (detail if not ok else "", f"screenshot failed: {shot_detail}") if x)
                    ok = False
                results.append(StepResult(journey.name, step, ok, detail, rel if shot_ok else "",
                                          tail_lines(self.log_path),
                                          new_crash_reports(self.reports_dir, self.seen_crashes)))
        (self.out_dir / "index.md").write_text(render_index(results))
        return results


def _keys_script(body: str) -> list[str]:
    return ['tell application "System Events"', 'tell process "Fichero"', *body.split("\n"), "end tell", "end tell"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True)
    parser.add_argument("--out")
    parser.add_argument("--journey", action="append", help="run only these journeys (repeatable)")
    args = parser.parse_args()
    app = Path(args.app).expanduser().resolve()
    if not app.is_dir():
        print(f"usage: --app does not exist: {app}", file=sys.stderr)
        return 2
    chosen = tuple(j for j in JOURNEYS if not args.journey or j.name in args.journey)
    if not chosen:
        print(f"usage: no such journey; known: {', '.join(j.name for j in JOURNEYS)}", file=sys.stderr)
        return 2
    out_dir = Path(args.out).resolve() if args.out else Path(f"/tmp/fichero-ux-walkthrough-{uuid.uuid4().hex[:8]}")
    out_dir.mkdir(parents=True, exist_ok=True)

    harness, ready = ux_smoke.start_harness()
    keys = {"library": ready["library"], "letter": ready["keys"]["doc_letter"], "photo": ready["keys"]["doc_photo"],
            "workflow": ready["full_ids"]["workflow-nodes"]}
    state = {"app": ux_smoke.launch_app(app, ready)}

    def act(step: Step) -> tuple[bool, str]:
        if step.action == "tell":
            code, _, err = ux_smoke.tell(step.arg.format(**keys))
        elif step.action == "keys":
            code, _, err = ux_smoke.osascript(*_keys_script(step.arg))
        elif step.action == "quit":
            code, _, err = ux_smoke.tell("quit")
            state["app"].wait(timeout=30)
        elif step.action == "relaunch":
            state["app"] = ux_smoke.launch_app(app, ready)
            ux_smoke.wait_scriptable()
            code, _, err = ux_smoke.tell(f'open project "{keys["library"]}"')
        else:
            raise ValueError(f"unknown step action {step.action!r}")
        return code == 0, err

    def shot(path: Path) -> tuple[bool, str]:
        code, _, err = ux_smoke.tell(f'screenshot "{path}"')
        if code != 0 or not path.is_file() or path.stat().st_size < 1024:
            return False, err or "missing or trivially small PNG"
        return True, ""

    try:
        ux_smoke.wait_scriptable()
        results = Runner(out_dir, act, shot).run(chosen)
    finally:
        for proc in (state["app"], harness):
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
    if ENGINE_LOG.is_file():
        shutil.copy(ENGINE_LOG, out_dir / "engine.log")
    bad = [r for r in results if not r.ok or r.new_crashes]
    print(f"UX walkthrough: {len(results)} steps, {len(bad)} errored; index at {out_dir / 'index.md'}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
