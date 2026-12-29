"""Lane order and starvation for the lanes phase (#8315): which lanes have work, which priority lane ticks first, which queued heads wait too long."""

IDLE_STEPS = ("landed", "parked", "closed-out")  # a step in one of these states needs no tick
PRIORITY: list = [()]  # [loop].priority: lanes whose queued head takes the next free writer slot before any other lane
DEMAND: list = [False]  # set by order() at the start of each lanes phase: a priority head was waiting then, so the whole phase yields to it even after it starts
RESERVED: list = [0]  # #9156: set by order(): how many priority heads are waiting; a lower lane's start leaves that many slots free
STARVED_TOLD: set = set()  # (lane, step) already named in a `starved` alert
BLOCKED_FREE_MIN: list = [20.0]  # [loop].blocked_free_minutes (#8635): a step blocked on a person this long is named by the starved alert as freed; since #8698 a blocked step holds no slot at all
ORDERS: list = [{}]  # #8699: issue number -> the GitHub Order at the last project_sync, read from its cache by the tick (never fetched)
SLOT_HOLDERS = ("sent", "fixing", "queued", "red")  # #8698 (ruling 2026-12-28): a blocked step waits for an answer and holds no writer slot; it counts again once written


def load_orders(state) -> None:
    """#8699: the tick's build order, read from the project_sync cache under `state`; never fetched from GitHub during the tick."""
    from fichero_builder import project_sync
    ORDERS[0] = project_sync.Cache(state / "project-sync.db").orders()


def step_order(s: dict | None) -> int | None:
    """#8699: the lowest cached Order of a step's issues; None when none of them has one in the cache."""
    vals = [ORDERS[0][n] for n in (s or {}).get("issues") or [] if n in ORDERS[0]]
    return min(vals) if vals else None


def build_order(lane: dict) -> int | None:
    """#8699: the cached Order of the lane's cursor step."""
    return step_order(lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None)


STARVED_S = 2 * 3600  # a queued head with no writer this long raises one alert naming what holds the slots


def queued_head(lane: dict) -> dict | None:
    s = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None
    return s if s and s["state"] == "queued" else None


def has_work(lane: dict, handles: dict, needs_clean_up) -> bool:
    """The lanes phase ticks only a lane with a step not landed, parked or closed out, a live session, a stop to carry out, or a tree to remove."""
    return bool(lane["id"] in handles or lane.get("stop_at") or any(s["state"] not in IDLE_STEPS for s in lane["steps"]) or needs_clean_up(lane))


def priority_ready(lane: dict, handles: dict, priority: tuple) -> bool:
    """A priority lane with a queued head and no session of its own: it ticks first, so it wins the next free writer slot."""
    return lane["id"] in priority and lane["id"] not in handles and queued_head(lane) is not None


def demand(lanes: list, handles: dict, priority: tuple) -> bool:
    """local.flow.priority-admission: an eligible (not paused) priority head waits with no session of its own."""
    return any(priority_ready(x, handles, priority) and not x.get("paused") for x in lanes)


def yields(lane: dict, handles: dict) -> bool:
    """A non-priority lane with a session, under priority demand: its slot goes to priority (a continuation waits, a validated DONE closes)."""
    return lane["id"] in handles and lane["id"] not in PRIORITY[0] and lane.get("kind") != "external" and DEMAND[0]


def reserved_for(lane: dict) -> int:
    """#9156: the slots a lower lane leaves to the waiting priority heads; a priority lane reserves none."""
    return 0 if lane["id"] in PRIORITY[0] else RESERVED[0]


def keep_handoff(state, lane: dict, s: dict, text: str) -> None:
    """A closing session's handoff text is kept under `state` for the step's next session (the tree's HANDOFF.md is that session's to rewrite)."""
    keep = state / f"handoff-{lane['id']}-{s['step']}.md"
    keep.write_text(text)
    s["handoff"] = str(keep)


def yield_idle(ordered: list, handles: dict, procs, workers_n: int, q) -> None:
    """#9156: a priority head waits and every worker is held: the lowest-priority sent holder idle at its prompt or between pieces (a handoff
    newer than its last write; a session mid tool call has none) is closed and its step queued to resume from that handoff. One lane a tick.
    `q` is the queue module."""
    if not RESERVED[0] or q._working(handles) < workers_n:
        return
    for lane in reversed(ordered):
        s = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else {}
        if lane["id"] in handles and reserved_for(lane) and lane.get("kind") != "external" and s.get("state") == "sent" and (text := procs.handoff_of(lane)):
            keep_handoff(q.journal.STATE, lane, s, text)
            q._close_idle(lane, s, handles, procs, "a priority head waits for the slot")
            q._reopen_brief(lane, s)
            s.update(state="queued", why="its slot went to a priority head: it resumes from its handoff", entered_at=q._now())
            return q.store(lane)


def waiting_continuations(lanes: list, handles: dict) -> int:
    """Retained non-priority sessions whose step waits queued for its next brief or fix round: under demand they hold no slot."""
    return sum(1 for x in lanes if queued_head(x) and yields(x, handles))


def starved(lanes: list, handles: dict, now: float) -> list[tuple]:
    """(lane id, step) of each queued head with no session and no move for more than STARVED_S."""
    return [(x["id"], s["step"]) for x in lanes if x["id"] not in handles and (s := queued_head(x)) and now - s.get("entered_at", now) > STARVED_S]


def freed(lane: dict, handles: dict, now: float) -> bool:
    """#8635: a lane whose session is kept but whose cursor step has been blocked for over [loop].blocked_free_minutes holds no writer slot.
    Answered, the step leaves `blocked` (its kept session continues without a slot check) and counts again."""
    s = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None
    return bool(lane["id"] in handles and s and s["state"] == "blocked" and now - s.get("entered_at", now) > BLOCKED_FREE_MIN[0] * 60)


def blocked_holders(lanes: list, handles: dict, now: float) -> list[str]:
    """The lanes whose kept session is freed because its step waits on a person."""
    return sorted(x["id"] for x in lanes if freed(x, handles, now))


def holders(lanes: list, handles: dict, writing: tuple) -> list[str]:
    """The lanes whose sessions hold the writer slots."""
    by_id = {x["id"]: x for x in lanes}
    return sorted(k for k in handles if (x := by_id.get(k)) and x["cursor"] < len(x["steps"]) and x["steps"][x["cursor"]]["state"] in writing)


def order(lanes: list, handles: dict, key, ours, needs_clean_up) -> list:
    """The lanes to tick, in order: only `ours` with work. #8699: by GitHub build order (the cursor step's lowest cached Order; a lane
    with none sorts after every lane that has one), then a ready priority lane before the rest (it breaks ties only), then by `key`."""
    RESERVED[0] = sum(1 for x in lanes if priority_ready(x, handles, PRIORITY[0]) and not x.get("paused"))
    DEMAND[0] = RESERVED[0] > 0

    def rank(x):
        b = build_order(x)
        return (b is None, b or 0, not priority_ready(x, handles, PRIORITY[0]), key(x))
    return sorted((x for x in lanes if ours(x) and has_work(x, handles, needs_clean_up)), key=rank)


def starved_text(late: list, held: list, blocked: list | None = None, ids: list | None = None) -> str:
    names = ", ".join(f"{a}/{b}" for a, b in late[:12]) + (f" and {len(late) - 12} more" if len(late) > 12 else "")
    return f"{len(late)} lane(s) have a queued head with no writer for over {STARVED_S // 3600} h: {names}; the {len(held)} writer slot(s) are held by: {', '.join(held) or 'none'}" \
        + (f"; {len(blocked)} of them blocked on the manager ({', '.join(blocked)}): answer these alerts: {', '.join(ids or []) or 'none open'}" if blocked else "")


def blocked_alert_ids(lanes: list, blocked: list, alert_rows: list) -> list[str]:
    """The ids of the alerts raised for the cursor steps of the blocked lanes."""
    steps = {(x["id"], x["steps"][x["cursor"]]["step"]) for x in lanes if x["id"] in blocked}
    return [r["id"] for r in alert_rows if r.get("event") == "alert" and (r.get("lane"), r.get("step")) in steps]


def starved_alert(handles: dict, lanes: list, now: float, ours, alert, writing: tuple, evidence: str, alert_rows: list | None = None) -> list[str]:
    """One alert naming the lanes whose queued head has had no writer for over 2 h (once each) and what holds the writer slots. The lanes named."""
    late = [x for x in starved([x for x in lanes if ours(x)], handles, now) if x not in STARVED_TOLD]
    if late:
        STARVED_TOLD.update(late)
        blocked = blocked_holders(lanes, handles, now)
        alert("-", "starved", starved_text(late, holders(lanes, handles, writing), blocked, blocked_alert_ids(lanes, blocked, alert_rows or [])), evidence, ["dismiss"] if blocked else [])
    return [a for a, _ in late]


def cleared_steps(lanes: list) -> int:
    """#8279: how many steps a train cleared (`done`, `train_cleared`) still wait to land."""
    return sum(1 for x in lanes for st in x["steps"] if st["state"] == "done" and st.get("train_cleared"))


def land_cleared_passes(load, ordered_lanes, land, passes: int = 20) -> bool:
    """#8279: at most `passes` passes over the lanes in one tick; a cleared step waits for the earlier steps of its train, which may sit in a later lane,
    so go on while that lets steps land. Stops when nothing is left or nothing more landed: the rest waits for its own reasons."""
    busy = False
    for _ in range(passes):
        before = cleared_steps(load())
        busy = any([land(lane) for lane in ordered_lanes()]) or busy
        if cleared_steps(load()) >= before:
            break
    return busy
