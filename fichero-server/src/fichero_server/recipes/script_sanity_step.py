"""The recipe's script-sanity step (`designer.check.script-sanity`, #4948): `script_sanity` run over each page's lines.

Reads each line's counting reading, checks it against the project's scripts (its saved `scripts` answer; the scripts found in
the readings themselves when none is saved) and the private-use sets the step allows (`pua_sets`), and keeps the flags on the
step's account, beside the line they are about. It changes no reading: a flag is shown, never corrected.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from fichero_server.core.timeutil import utc_now
from fichero_server.recipes import script_sanity as ss


#: Each line's counting reading, `(db, rows) -> {segment id: text}`: set by the routes module that owns it (`api/routes/system/recipe_cloud_cap.py`),
#: so the engine layer imports nothing from `api/` (`check_engine_package_layout`).
COUNTING_TEXTS: Any = None


def _page_lines(db: Any, doc_id: str) -> list[tuple[str, str]]:
    from fichero_server.models import Segment

    if COUNTING_TEXTS is None:
        raise RuntimeError("the routes are not loaded: no way to read each line's counting reading")

    rows = [r for r in db.query(Segment, document_id=doc_id) if r.kind == "line" and r.deleted_at is None and not r.is_furniture]
    texts = COUNTING_TEXTS(db, rows)
    return [(r.id, texts[r.id]) for r in rows if texts.get(r.id)]


def _project_scripts(db: Any) -> list[str]:
    from fichero_server.recipes.project import read_project_setup

    answers = read_project_setup(Path(db.path).parent).get("answers") or {}
    return [s for s in answers.get("scripts") or [] if isinstance(s, str)]


def scripts_for(db: Any, texts: list[str]) -> list[str]:
    """The scripts to check `texts` against: the project's saved scripts, else those found in the texts themselves."""
    return _project_scripts(db) or sorted(ss.detect_scripts(texts))


def check_pages(db: Any, documents: list[str], *, pua: list[str] | None = None,
                stop: Callable[[], bool] | None = None) -> dict[str, Any]:
    """The account: `scripts` checked against and where they came from, `pages`, `flagged_lines`, `counts` by kind,
    `share` and `reason` (the penalty `ss.penalty` gives the model test) and `lines` (segment id -> its flags)."""
    pages = {d: _page_lines(db, d) for d in documents}
    declared = _project_scripts(db)
    source = "project"
    if not declared:
        declared = sorted(ss.detect_scripts(t for lines in pages.values() for _i, t in lines))
        source = "found in the readings"
    reports, lines_out = [], {}
    for doc_id, lines in pages.items():
        if stop is not None and stop():
            break
        report = ss.check_page([t for _i, t in lines], declared, pua or ())
        reports.append(report)
        for (segment_id, _text), flags in zip(lines, report.lines):
            if flags:
                lines_out[segment_id] = [{"kind": f.kind, "index": f.index, "text": f.text, "codepoint": f.codepoint,
                                          "detail": f.detail} for f in flags]
    pen = ss.penalty(reports)
    return {"scripts": declared, "scripts_from": source, "pages": len(reports), "flagged_lines": len(lines_out),
            "counts": pen.counts, "share": pen.share, "reason": pen.reason, "lines": lines_out}


def run_step(db: Any, documents: list[str], parent: str, step: dict[str, Any],
             stop: Callable[[], bool] | None = None) -> tuple[str | None, str, str | None]:
    """The recipe run's card: (its job, its end, why). The account rides on the step as `script_sanity`, its run on this
    batch as `spans` (as `leave_out.run_step`); it makes no job and writes no reading."""
    started = utc_now()
    step["script_sanity"] = check_pages(db, documents, pua=list(step.get("pua_sets") or []), stop=stop)
    stopped = stop is not None and stop()
    step["spans"] = [[started.isoformat(), utc_now().isoformat(), 0 if stopped else len(documents)]]
    if stopped:
        return None, "cancelled", "Stopped by you"
    return None, "done", None
