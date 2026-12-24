#!/usr/bin/env python3
"""View harness (#8302, #8316): walk a stress-corpus library in the running app, one page per script, and check what each view shows.

  python -m fichero_server.evaluation.view_harness walk --project LIB.fichero --pages PAGES.json --shots DIR --out REPORT.json

Runs on a machine with a GUI session. For each page it opens the node through the app's AppleScript dictionary (the `ui_control`
verbs of fichero-mcp), shows each view (Source with segments, Reader, Inspector Content, Segments pane) and saves the app's own
screenshot of it under --shots (a path the sandboxed app can write: its container's tmp folder). A manifest row per view names the page,
script, pane, pass shown, line count and file. The checks read the ENGINE's facts about the page, not pixels:

  direction      the Reader's direction is the one the page's script is written in, and so is each line's;
  pass-shown     when a person's or a ground-truth pass exists, the pass shown is one of them, not a machine pass;
  uncovered      the share of the text area no line covers stays at or under `max_uncovered`;
  wrong-script   a line whose letters are not in the expected script is flagged.

Each failure is a report row with the screenshots of that page attached. A vision-model review is optional, capped to `vision_cap`
pages, and never offered a screenshot of a private library. Nothing here names a script or a language: they are data in the pages file."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable

#: The views of a page: (name, how to bring it up). `pane` is a `show pane` / `screenshot of pane` name; `tab` an Inspector tab.
VIEWS = (
    {"view": "source", "pane": "preview"},
    {"view": "reader", "pane": "reader"},
    {"view": "inspector-content", "pane": "inspector", "tab": "Content"},
    {"view": "segments", "pane": "segments"},
)
GROUND_TRUTH_KINDS = ("ground_truth", "person")
DEFAULT_MAX_UNCOVERED = 0.5


# --- the checks (engine facts in, failure rows out) -------------------------------------------------------------------------

def expected_direction(script: str | None) -> str | None:
    from fichero_server.llm.language_policy import DIRECTION_RTL, _RTL_SCRIPTS

    if not script:
        return None
    return DIRECTION_RTL if script in _RTL_SCRIPTS else "ltr"


def _union_area(boxes: list[list[float]]) -> float:
    """Area covered by the union of [x, y, w, h] boxes (coordinate compression: exact, no raster)."""
    rects = [(x, y, x + w, y + h) for x, y, w, h in boxes if w > 0 and h > 0]
    xs = sorted({v for r in rects for v in (r[0], r[2])})
    total = 0.0
    for x0, x1 in zip(xs, xs[1:]):
        spans = sorted((r[1], r[3]) for r in rects if r[0] <= x0 and r[2] >= x1)
        covered, top = 0.0, None
        for a, b in spans:
            if top is None or a > top:
                covered += b - a
                top = b
            elif b > top:
                covered += b - top
                top = b
        total += covered * (x1 - x0)
    return total


def check_direction(facts: dict) -> list[dict]:
    want = expected_direction(facts.get("script"))
    if want is None:
        return []
    out = []
    if facts.get("reader_direction") != want:
        out.append({"check": "direction", "detail": f"Reader shows {facts.get('reader_direction')!r}, script {facts['script']} is {want}"})
    wrong = [ln["id"] for ln in facts.get("lines", []) if ln.get("direction") not in (None, want)]
    if wrong:
        out.append({"check": "direction", "detail": f"{len(wrong)} line(s) not {want}: {', '.join(wrong[:5])}"})
    return out


def check_pass_shown(facts: dict) -> list[dict]:
    passes = {p["id"]: p.get("kind") for p in facts.get("passes", [])}
    truth = [pid for pid, kind in passes.items() if kind in GROUND_TRUTH_KINDS]
    shown = facts.get("shown_pass")
    if truth and shown not in truth:
        return [{"check": "pass-shown", "detail": f"shows {passes.get(shown, shown)!r} pass {shown!r} over {truth[0]!r}"}]
    return []


def check_uncovered(facts: dict, max_uncovered: float = DEFAULT_MAX_UNCOVERED) -> list[dict]:
    area = facts.get("text_area")
    if not area or area[2] * area[3] <= 0:
        return []
    ax, ay, aw, ah = area
    clipped = []
    for ln in facts.get("lines", []):
        x, y, w, h = ln["bbox"]
        x0, y0, x1, y1 = max(x, ax), max(y, ay), min(x + w, ax + aw), min(y + h, ay + ah)
        if x1 > x0 and y1 > y0:
            clipped.append([x0, y0, x1 - x0, y1 - y0])
    share = 1 - _union_area(clipped) / (aw * ah)
    if share > max_uncovered:
        return [{"check": "uncovered", "detail": f"{share:.0%} of the text area has no line (limit {max_uncovered:.0%}); {len(facts.get('lines', []))} lines"}]
    return []


def check_wrong_script(facts: dict) -> list[dict]:
    from fichero_server.llm.language_policy import script_of_text

    script = facts.get("script")
    if not script:
        return []
    bad = [ln["id"] for ln in facts.get("lines", []) if (found := script_of_text(ln.get("text"))) and found != script]
    if bad:
        return [{"check": "wrong-script", "detail": f"{len(bad)} line(s) read outside {script}: {', '.join(bad[:5])}"}]
    return []


def check_page(facts: dict, max_uncovered: float = DEFAULT_MAX_UNCOVERED) -> list[dict]:
    return (check_direction(facts) + check_pass_shown(facts) + check_uncovered(facts, max_uncovered)
            + check_wrong_script(facts))


# --- the walk (the app's verbs and the engine's facts are injected) ---------------------------------------------------------

def walk(pages: list[dict], ui: Any, facts_of: Callable[[str], dict], shots: Path, *, settle: float = 8.0,
         sleep: Callable[[float], None] = time.sleep, max_uncovered: float = DEFAULT_MAX_UNCOVERED,
         vision_review: Callable[[Path], str] | None = None, vision_cap: int = 0, private: bool = False) -> dict:
    """Open each page and each view, shoot it, and check the page's facts. `ui` has the verbs of fichero_mcp.ui_control."""
    manifest: list[dict] = []
    failures: list[dict] = []
    for page in pages:
        pid = page["page_id"]
        facts = facts_of(pid)
        ui.open_node(pid)
        sleep(settle)
        files = []
        for view in VIEWS:
            if view.get("tab"):
                ui.show_inspector_tab(view["tab"])
            ui.show_pane(view["pane"])
            target = shots / f"{pid}-{view['view']}.png"
            error = None
            try:
                ui.screenshot(target, view["pane"])
            except Exception as exc:  # a failed shot is a finding, the walk goes on
                error = str(exc)
            files.append(str(target))
            manifest.append({"page_id": pid, "script": facts.get("script"), "view": view["view"], "pane": view["pane"],
                             "pass_shown": facts.get("shown_pass"), "line_count": len(facts.get("lines", [])),
                             "file": str(target), "error": error})
            if error:
                failures.append({"page_id": pid, "check": "screenshot", "detail": error, "screenshots": [str(target)]})
        for found in check_page(facts, max_uncovered):
            failures.append({"page_id": pid, **found, "screenshots": files})
    review = _vision(manifest, vision_review, vision_cap, private)
    return {"manifest": manifest, "failures": failures, "vision": review,
            "pages": len(pages), "passed": not failures}


def _vision(manifest: list[dict], review: Callable[[Path], str] | None, cap: int, private: bool) -> list[dict]:
    """A small capped sample of screenshots to a vision model; none for a private library (it never leaves the machine)."""
    if review is None or private or cap <= 0:
        return []
    seen, out = set(), []
    for row in manifest:
        if row["page_id"] in seen or row["error"]:
            continue
        seen.add(row["page_id"])
        out.append({"page_id": row["page_id"], "file": row["file"], "review": review(Path(row["file"]))})
        if len(out) >= cap:
            break
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("walk")
    w.add_argument("--project", required=True)
    w.add_argument("--pages", required=True, help="JSON list of {page_id, facts} (facts as the engine reports them)")
    w.add_argument("--shots", required=True)
    w.add_argument("--out", required=True)
    w.add_argument("--max-uncovered", type=float, default=DEFAULT_MAX_UNCOVERED)
    args = ap.parse_args(argv)
    from fichero_mcp import ui_control

    pages = json.loads(Path(args.pages).read_text(encoding="utf-8"))
    by_id = {p["page_id"]: p["facts"] for p in pages}
    Path(args.shots).mkdir(parents=True, exist_ok=True)
    ui_control.open_project(args.project)
    report = walk(pages, ui_control, by_id.__getitem__, Path(args.shots), max_uncovered=args.max_uncovered)
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{report['pages']} pages, {len(report['failures'])} failures -> {args.out}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
