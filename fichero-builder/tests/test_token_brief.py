"""#8216: a step's brief names its likely files and symbols, and a worker that reads many whole files before a first commit is nudged to the code index."""
from __future__ import annotations

import subprocess
from collections import Counter
from pathlib import Path

from fichero_builder import journal, run

HEALTHY = {"started": True, "idle": False, "context": 1, "tokens": 10, "cost_usd": 0.0, "turns": 1, "rate_limited": False, "error": "", "transient": False}


def _repo(tmp_path):
    wt = tmp_path / "wt"
    (wt / "src").mkdir(parents=True)
    (wt / "src" / "m.py").write_text("def alpha():\n    pass\n\n\nclass Beta:\n    pass\n")
    subprocess.run(["git", "init", "-q", str(wt)], check=True)
    return wt


def test_the_brief_copy_lists_the_existing_files_it_names_with_their_symbols(tmp_path):
    wt = _repo(tmp_path)
    b = tmp_path / "b.txt"
    b.write_text("Fix src/m.py and src/ghost.py; the spec is docs/spec.md.\n")
    text = run.with_done_line(b, wt, "w").read_text()
    assert "## Likely code" in text and "- src/m.py: alpha (1), Beta (5)" in text
    assert "ghost" not in text.split("## Likely code")[1]
    assert "DONE <short sha" in text


def test_a_brief_naming_no_existing_code_file_gets_no_block_and_a_block_is_never_doubled(tmp_path):
    wt = _repo(tmp_path)
    b = tmp_path / "b.txt"
    b.write_text("Nothing to find here. DONE <sha>\n")
    assert run.with_done_line(b, wt, "w") == b
    b.write_text("See src/m.py\n")
    first = run.with_done_line(b, wt, "w")
    assert first.read_text().count("## Likely code") == 1
    assert run.with_done_line(first, wt, "w2").read_text().count("## Likely code") == 1


def _watch(tmp_path, monkeypatch, states):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setenv("FICHERO_HARNESS_REG", str(tmp_path / "reg"))
    (tmp_path / "harness.toml").write_text('[spend]\nsession_usd = 1\nday_usd = 5\nwindow = 1000\nprices = { sonnet = [3, 15] }\n')
    brief = tmp_path / "b.txt"
    brief.write_text("step\n")
    (tmp_path / "wt").mkdir()
    told, ss, t = [], list(states), [0.0]

    def read():
        t[0] += 30
        return ss.pop(0) if ss else None
    procs = run.Procs(start=lambda *a, **k: "%1", alive=lambda p: bool(ss), stop=lambda p: None, read=read, head=lambda: "a1", sleep=lambda s: None,
                      now=lambda: t[0], tell=lambda pane, words: told.append(words))
    run.run(tmp_path, tmp_path / "wt", brief, name="w", procs=procs, out=lambda s: None)
    return told, journal.read()


def test_many_whole_file_reads_before_a_first_commit_nudge_once_toward_the_index(tmp_path, monkeypatch):
    many = {**HEALTHY, "tool_calls": Counter({"Read": run.READ_NUDGE + 1})}
    told, rows = _watch(tmp_path, monkeypatch, [many, many, many])
    assert len(told) == 1 and "get_file_outline" in told[0] and str(run.READ_NUDGE + 1) in told[0]
    assert len([r for r in rows if r["event"] == "watch" and r["what"].startswith("nudge: read")]) == 1


def test_few_reads_are_not_nudged(tmp_path, monkeypatch):
    few = {**HEALTHY, "tool_calls": Counter({"Read": run.READ_NUDGE})}
    told, _ = _watch(tmp_path, monkeypatch, [few, few])
    assert told == []


def test_a_brief_with_where_to_start_gets_no_block_a_dotted_path_counts_and_a_path_outside_the_worktree_never_does(tmp_path):
    wt = _repo(tmp_path)
    (tmp_path / "outside.py").write_text("def secret():\n    pass\n")
    b = tmp_path / "b.txt"
    b.write_text("## Where to start\n- src/m.py: alpha (1)\nDONE <sha>\n")
    assert run.with_done_line(b, wt, "w") == b
    b.write_text("Fix src/m.py. Also ../outside.py and ../../wt/../outside.py\n")
    text = run.with_done_line(b, wt, "w").read_text()
    assert "- src/m.py: alpha (1)" in text and "secret" not in text and "outside" not in text.split("## Likely code")[1]


def test_every_brief_copy_says_how_to_navigate_with_jcodemunch_once(tmp_path):
    wt = _repo(tmp_path)
    b = tmp_path / "b.txt"
    b.write_text("Fix it.\n")
    text = run.with_done_line(b, wt, "w").read_text()
    assert text.count("resolve_repo") == 1 and "get_symbol_source" in text
    assert run.with_done_line(run.with_done_line(b, wt, "w"), wt, "w").read_text().count("resolve_repo") == 1
    assert run.GREP_RULE in run.without_index_rule(run.with_done_line(b, wt, "w"), wt, "w").read_text()  # the grep fallback replaces this line too


def test_three_handoff_generations_and_two_reopens_stay_bounded(tmp_path, monkeypatch):
    """handoff-slim (#8216): a long handoff is cut with its full text by reference; a reopen brief carries one handoff, never the earlier ones."""
    from fichero_builder import queue, try_run
    monkeypatch.setattr(journal, "STATE", tmp_path)
    wt, sizes = tmp_path / "wt", []
    wt.mkdir()
    h = wt / "HANDOFF.md"
    for gen in range(1, 4):  # the worker writes more each time; the run slims it before the successor reads it
        h.write_text(h.read_text() + "".join(f"note {gen} line {i} " + "x" * 200 + "\n" for i in range(400)) if h.exists() else "head abc\n" * 1000)
        run.slim_handoff(h, "w", gen)
        sizes.append(len(h.read_text()) + len(run.successor_brief("w", gen + 1, wt, h)))
    assert max(sizes) <= try_run.HANDOFF_CHARS + 1000 and len(list(tmp_path.glob("handoff-full-w-*"))) == 2
    brief = tmp_path / "brief.txt"
    brief.write_text("the step\n")
    lane, s = {"id": "L"}, {"step": "1.1", "brief": str(brief)}
    for n in range(2):
        keep = tmp_path / f"keep{n}.md"
        keep.write_text(h.read_text() + f"\nreopen {n}\n" * 3000)
        s["handoff"] = str(keep)
        queue._reopen_brief(lane, s)
        text = Path(s["resume_brief"]).read_text()
        assert len(text) <= try_run.HANDOFF_CHARS + 1000 and text.count(queue.HANDOFF_NOTE) == 1
    for n in range(2, 5):  # more reopens reuse the two names: nothing grows
        keep = tmp_path / f"keep{n}.md"
        keep.write_text(h.read_text() + f"\nreopen {n}\n" * 3000)
        s["handoff"] = str(keep)
        queue._reopen_brief(lane, s)
    assert len(list(tmp_path.glob("handoff-full-L-1.1-*"))) == 2


def test_the_run_slims_the_handoff_before_the_successor_reads_it(tmp_path, monkeypatch):
    """handoff-slim (#8216): the handoff the successor brief names is cut, its full text kept under one of two names."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setenv("FICHERO_HARNESS_REG", str(tmp_path / "reg"))
    (tmp_path / "harness.toml").write_text('[spend]\nsession_usd = 1\nday_usd = 5\nwindow = 1000\nprices = { sonnet = [3, 15] }\n')
    brief, wt = tmp_path / "b.txt", tmp_path / "wt"
    brief.write_text("step\n")
    wt.mkdir()
    (wt / "HANDOFF.md").write_text("head\n" + "x" * 200 + "\n" * 1 + ("line\n" * 5000))
    heads, t, briefs = iter(range(100)), [0.0], []
    ready = {**HEALTHY, "idle": True, "last_text": "HANDOFF READY", "turns": 1}

    def read():
        t[0] += 30
        return {**ready, "turns": int(t[0]), "tokens": int(t[0])} if len(briefs) < 4 else None
    procs = run.Procs(start=lambda root, wt_, b, *a, **k: briefs.append(Path(b).read_text()) or "%1", alive=lambda p: len(briefs) < 4, stop=lambda p: None,
                      read=read, head=lambda: f"c{next(heads)}", sleep=lambda s: None, now=lambda: t[0], tell=lambda pane, words: None)
    run.run(tmp_path, wt, brief, name="w", procs=procs, out=lambda s: None)
    assert briefs and len(list((tmp_path / "state").glob("handoff-full-w-*"))) >= 1
    assert len((wt / "HANDOFF.md").read_text()) <= run.try_run.HANDOFF_CHARS + 1000
    assert len(list((tmp_path / "state").glob("handoff-full-w-*"))) <= 2
