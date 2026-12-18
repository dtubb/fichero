#!/usr/bin/env python3
"""UX walkthrough: use the BUILT app over the seeded library, journey by journey, and leave evidence a model can review (#8044).

Run it as fichero-ux in its Aqua session. It starts the spawn-per-run engine and the app exactly as scripts/ux_smoke.py does
(hermetic launch contract), then runs the named JOURNEYS through the app's AppleScript verbs. After EVERY step it saves a
whole-window screenshot, the engine.log tail and any crash report that appeared since the run began, and appends the step to
index.md in the results dir (step, screenshot, what should be on screen, result). A step that raises is recorded as FAILED and
the walkthrough goes on, so one broken journey does not hide the others. The review prompt is scripts/ux_walkthrough_review.md.

Usage: python3 scripts/ux_walkthrough.py --app /path/to/Fichero.app [--out DIR]
Exit codes: 0 every step ran and no crash report appeared · 1 a step failed or a crash report appeared · 2 usage.
"""

from __future__ import annotations

import argparse
import signal
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ux_smoke  # noqa: E402  (the launch contract and the osascript helpers live there)

ENGINE_LOG = Path.home() / "Library/Containers/app.fichero.fichero/Data/Library/Logs/Fichero/engine.log"
REPORTS_DIR = Path.home() / "Library/Logs/DiagnosticReports"
LOG_TAIL_LINES = 40


@dataclass
class Ctx:
    """What a step may use. `app_proc` is replaced on relaunch."""
    app: Path
    ready: dict
    app_proc: subprocess.Popen | None = None
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Step:
    journey: str
    name: str
    expect: str  # what should be on screen after it, for the reviewing model
    run: Callable[[Ctx], None]
    photograph: bool = True  # False when no window can exist after the step (quit)


def verb(command: str) -> str:
    """Run one AppleScript verb against the app; raise with its error text when it fails."""
    code, out, err = ux_smoke.tell(command)
    if code != 0:
        raise RuntimeError(f"{command}: {err or out}")
    return out


def system_events(*lines: str) -> None:
    code, out, err = ux_smoke.osascript(*lines)
    if code != 0:
        raise RuntimeError(f"System Events: {err or out}")


def doc_ids(ctx: Ctx) -> list[str]:
    ids = [v for k, v in ctx.ready["keys"].items() if k.startswith("doc_")]
    if not ids:
        raise RuntimeError(f"seed keys carry no doc_* ids: {ctx.ready['keys']}")
    return ids


def open_library(ctx: Ctx) -> None:
    verb(f'open project "{ctx.ready["library"]}"')
    time.sleep(3)


def open_one(ctx: Ctx) -> None:
    verb(f'open node "{doc_ids(ctx)[0]}"')
    time.sleep(2)


def open_several(ctx: Ctx) -> None:
    for node in doc_ids(ctx):  # no wait between them: the crash path was opening several fast
        verb(f'open node "{node}"')
    time.sleep(2)


def scroll_thumbnails(ctx: Ctx) -> None:
    verb("show pane library")
    for _ in range(8):  # Page Down in the frontmost window; needs the Accessibility grant fichero-ux has for XCUITest
        system_events('tell application "System Events" to key code 121')
        time.sleep(0.3)


def run_workflow(ctx: Ctx) -> None:
    workflow = ctx.ready["full_ids"].get("workflow-nodes")
    if not workflow:
        raise RuntimeError(f"seed carries no workflow-nodes id: {ctx.ready['full_ids']}")
    ctx.extra["thread"] = verb(f'run workflow "{workflow}" on documents {{"{doc_ids(ctx)[0]}"}}')
    time.sleep(3)


def stop_workflow(ctx: Ctx) -> None:
    verb(f'stop run "{ctx.extra["thread"]}"')


def open_settings(ctx: Ctx) -> None:
    system_events('tell application "System Events" to keystroke "," using command down')
    time.sleep(2)


def close_settings(ctx: Ctx) -> None:
    system_events('tell application "System Events" to keystroke "w" using command down')


def quit_app(ctx: Ctx) -> None:
    verb("quit")
    if ctx.app_proc is not None:
        ctx.app_proc.wait(timeout=30)


def relaunch(ctx: Ctx) -> None:
    ctx.app_proc = ux_smoke.launch_app(ctx.app, ctx.ready)
    ux_smoke.wait_scriptable()
    open_library(ctx)


JOURNEYS: list[Step] = [
    Step("first-look", "open library", "The library window with the seeded folders and documents listed; no error banner.", open_library),
    Step("one-pdf", "open a document", "The first seeded document selected and shown in the preview or reader pane.", open_one),
    Step("many-pdfs", "open several documents quickly", "The last document opened is shown; the window is responsive, nothing blank.", open_several),
    Step("thumbnails", "scroll the thumbnail grid", "The library pane scrolled down; thumbnails drawn, none stuck as grey placeholders.", scroll_thumbnails),
    Step("workflow", "run a workflow", "The Activity pane or status shows the run started on the seeded document.", run_workflow),
    Step("workflow", "stop the workflow", "The run shown as stopped or cancelled; no stuck spinner.", stop_workflow),
    Step("settings", "open Settings", "The Settings window in front with its tabs drawn.", open_settings),
    Step("settings", "close Settings", "Back to the library window.", close_settings),
    Step("quit-relaunch", "quit", "No window: the app has quit. Only the engine log tail is evidence here.", quit_app, photograph=False),
    Step("quit-relaunch", "relaunch", "The library window again, with the same documents; reached without an error dialog.", relaunch),
]


def crash_reports(since: float) -> list[Path]:
    if not REPORTS_DIR.is_dir():
        return []
    return sorted(p for pat in ("Fichero*.ips", "Fichero*.crash") for p in REPORTS_DIR.glob(pat) if p.stat().st_mtime >= since)


def log_tail(path: Path | None = None, lines: int = LOG_TAIL_LINES) -> str:
    path = path or ENGINE_LOG
    try:
        return "".join(path.read_text(errors="replace").splitlines(keepends=True)[-lines:])
    except OSError as exc:
        return f"(engine.log unreadable: {exc})\n"


def take_screenshot(path: Path) -> None:
    verb(f'screenshot "{path}"')
    if not path.is_file() or path.stat().st_size < 1024:
        raise RuntimeError(f"{path} missing or trivially small")


def run_step(step: Step, ctx: Ctx, out: Path, number: int, since: float, shoot=take_screenshot) -> dict:
    """Run one step, then save its evidence. Never raises: a failure is the step's result."""
    error = ""
    try:
        step.run(ctx)
    except Exception as exc:  # noqa: BLE001 -- the walkthrough records every failure and goes on
        error = f"{type(exc).__name__}: {exc}"
    stem = f"{number:02d}-{step.journey}-{step.name.replace(' ', '-')}"
    shot = out / "screenshots" / f"{stem}.png"
    shot.parent.mkdir(parents=True, exist_ok=True)
    try:
        if not step.photograph:
            raise LookupError
        shoot(shot)
        screenshot = str(shot.relative_to(out))
    except LookupError:
        screenshot = ""
    except Exception as exc:  # noqa: BLE001
        screenshot = ""
        error = error or f"screenshot: {exc}"
    tail = out / "logs" / f"{stem}.engine-tail.txt"
    tail.parent.mkdir(exist_ok=True)
    tail.write_text(log_tail())
    crashes = []
    for report in crash_reports(since):
        target = out / "crash-reports" / report.name
        target.parent.mkdir(exist_ok=True)
        if not target.exists():
            target.write_bytes(report.read_bytes())
        crashes.append(report.name)
    return {"journey": step.journey, "step": step.name, "expect": step.expect, "screenshot": screenshot,
            "engine_tail": str(tail.relative_to(out)), "crashes": crashes,
            "result": "FAILED" if error else "ok", "error": error}


def write_index(records: list[dict], out: Path) -> Path:
    lines = ["# UX walkthrough", "",
             "Review with scripts/ux_walkthrough_review.md: one verdict per journey (works / looks wrong / broken).", "",
             "| # | journey | step | result | screenshot | should be on screen | crash reports |",
             "|---|---|---|---|---|---|---|"]
    for n, r in enumerate(records, 1):
        shot = f"[{r['screenshot']}]({r['screenshot']})" if r["screenshot"] else "none"
        result = r["result"] + (f": {r['error']}" if r["error"] else "")
        lines.append(f"| {n} | {r['journey']} | {r['step']} | {result.replace('|', '/')} | {shot} | {r['expect']} | "
                     f"{', '.join(r['crashes']) or 'none'} |")
    path = out / "index.md"
    path.write_text("\n".join(lines) + "\n")
    return path


def walk(steps: list[Step], ctx: Ctx, out: Path, shoot=take_screenshot) -> int:
    since = time.time()
    records = [run_step(s, ctx, out, n, since, shoot) for n, s in enumerate(steps, 1)]
    print(f"index: {write_index(records, out)}")
    return 1 if any(r["result"] != "ok" or r["crashes"] for r in records) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True)
    parser.add_argument("--out")
    args = parser.parse_args()
    app = Path(args.app).expanduser().resolve()
    if not app.is_dir():
        print(f"usage: --app does not exist: {app}", file=sys.stderr)
        return 2
    out = Path(args.out).resolve() if args.out else Path(f"/tmp/fichero-ux-walkthrough-{uuid.uuid4().hex[:8]}")
    out.mkdir(parents=True, exist_ok=True)
    harness = None
    ctx = None
    try:
        harness, ready = ux_smoke.start_harness()
        ctx = Ctx(app=app, ready=ready, app_proc=ux_smoke.launch_app(app, ready))
        ux_smoke.wait_scriptable()
        return walk(JOURNEYS, ctx, out)
    finally:
        for proc in (ctx.app_proc if ctx else None, harness):
            if proc is not None and proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
