"""local.train.size-follows-the-last-result: the size of the next train, and the most steps one train of an area takes."""
from __future__ import annotations

from fichero_builder import train_areas


def cap(cfg, area: str = "") -> int:
    """The most steps a train of `area` takes: `[train.<area>].max_steps`, else `[train].max_steps` (no area, or one without a table)."""
    return train_areas.overlay(cfg, area).max_steps


def verdict(res) -> str:
    """The result the size and the 4-of-5 gate read: a red whose search sent its culprits back and landed the rest is `red-landed`."""
    return "red-landed" if res.result == "red" and res.landed else res.result


def next_size(size: int, result: str, cfg, area: str = "") -> int:
    """A train that is green (a dropped conflict included) doubles the size up to the area's cap (2026-11-26: trains of 4, 6 and 8 all
    failed; only trains of 1 were green); a `red-landed` (every culprit named and sent back, the rest landed) keeps it; unresolved,
    timed out or an error halves it. local.train.size-has-a-floor (#7762): with `[train].size_min` the result is never under
    min(size_min, cap), so one red does not leave the next trains riding alone; 1 (the default) is no floor. The search inside a red
    train and the lone ride of an unresolved step are not the size's and stay as they are."""
    top = cap(cfg, area)
    floor = min(cfg.size_min, top)
    if result == "red-landed":
        return max(floor, size)
    return max(floor, min(top, size * 2) if result in ("green", "conflict") else max(1, size // 2))


def size_after(size: int, res, cfg, area: str = "") -> int:
    """The next train's size: unchanged after a base red (no step was to blame) or an infra or interrupted result, else next_size."""
    return size if res.base_red or res.tooling or res.result in ("infra", "interrupted") else next_size(size, verdict(res), cfg, area)


def remember(mem: tuple, size: int, res, cfg, area: str = "") -> None:
    """Put a train's verdict on the area's recent list (the last five) and its size_after in the size slot; `mem` is (size list, recent list)."""
    sizes, recent = mem
    recent.append(verdict(res))
    del recent[:-5]
    sizes[0] = size_after(size, res, cfg, area)


def credit_dirs(row: dict, rows: list) -> dict:
    """#8422: a whole-tests rerun that came back green credits the dirs of the red whole-tests run on the same candidate (only flaky cases failed in it; the rerun of those cases records none)."""
    if row["name"] == "whole-tests" and row["ok"]:
        row["dirs"] = sorted({*(row.get("dirs") or ()), *(d for r in rows if r.get("name") == row["name"] and not r.get("ok") and r.get("on") == row["on"] for d in r.get("dirs") or ())})
    return row
