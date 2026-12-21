"""Lane order and starvation for the lanes phase (#8315): which lanes have work, which priority lane ticks first, which queued heads wait too long."""

IDLE_STEPS = ("landed", "parked", "closed-out")  # a step in one of these states needs no tick
PRIORITY: list = [()]  # [loop].priority: lanes whose queued head takes the next free writer slot before any other lane
STARVED_TOLD: set = set()  # (lane, step) already named in a `starved` alert
STARVED_S = 2 * 3600  # a queued head with no writer this long raises one alert naming what holds the slots


def queued_head(lane: dict) -> dict | None:
    s = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None
    return s if s and s["state"] == "queued" else None


def has_work(lane: dict, handles: dict, needs_clean_up: bool) -> bool:
    """The lanes phase ticks only a lane with a step not landed, parked or closed out, a live session, a stop to carry out, or a tree to remove."""
    return bool(lane["id"] in handles or lane.get("stop_at") or needs_clean_up or any(s["state"] not in IDLE_STEPS for s in lane["steps"]))


def priority_ready(lane: dict, handles: dict, priority: tuple) -> bool:
    """A priority lane with a queued head and no session of its own: it ticks first, so it wins the next free writer slot."""
    return lane["id"] in priority and lane["id"] not in handles and queued_head(lane) is not None


def starved(lanes: list, handles: dict, now: float) -> list[tuple]:
    """(lane id, step) of each queued head with no session and no move for more than STARVED_S."""
    return [(x["id"], s["step"]) for x in lanes if x["id"] not in handles and (s := queued_head(x)) and now - s.get("entered_at", now) > STARVED_S]


def holders(lanes: list, handles: dict, writing: tuple) -> list[str]:
    """The lanes whose sessions hold the writer slots."""
    by_id = {x["id"]: x for x in lanes}
    return sorted(k for k in handles if (x := by_id.get(k)) and x["cursor"] < len(x["steps"]) and x["steps"][x["cursor"]]["state"] in writing)


def order(lanes: list, handles: dict, key, ours, needs_clean_up) -> list:
    """The lanes to tick, in order: only `ours` with work, a ready priority lane before every other, then by `key` (green-first)."""
    return sorted((x for x in lanes if ours(x) and has_work(x, handles, needs_clean_up(x))), key=lambda x: (not priority_ready(x, handles, PRIORITY[0]), key(x)))


def starved_text(late: list, held: list) -> str:
    names = ", ".join(f"{a}/{b}" for a, b in late[:12]) + (f" and {len(late) - 12} more" if len(late) > 12 else "")
    return f"{len(late)} lane(s) have a queued head with no writer for over {STARVED_S // 3600} h: {names}; the {len(held)} writer slot(s) are held by: {', '.join(held) or 'none'}"


def starved_alert(handles: dict, lanes: list, now: float, ours, alert, writing: tuple, evidence: str) -> list[str]:
    """One alert naming the lanes whose queued head has had no writer for over 2 h (once each) and what holds the writer slots. The lanes named."""
    late = [x for x in starved([x for x in lanes if ours(x)], handles, now) if x not in STARVED_TOLD]
    if late:
        STARVED_TOLD.update(late)
        alert("-", "starved", starved_text(late, holders(lanes, handles, writing)), evidence, [])
    return [a for a, _ in late]
