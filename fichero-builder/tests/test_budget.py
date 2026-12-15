"""dev-workflows.run.watch-tick: free memory before a job, a spawn cap, backoff with jitter."""
from __future__ import annotations

import pytest

from fichero_builder import budget


def test_room_for_refuses_critical_pressure_and_short_memory():
    ok, why = budget.room_for("pi", {"pi": 0}, {"free_mb": 50000, "pressure": "critical", "load1": 1})
    assert not ok and "critical" in why
    ok, why = budget.room_for("pi", {"pi": 1000}, {"free_mb": 100, "pressure": "normal", "load1": 1})
    assert not ok and why == "pi needs 1000 MB, 100 MB free"
    assert budget.room_for("pi", {"pi": 1000}, {"free_mb": 9000, "pressure": "normal", "load1": 1})[0]


def test_swap_mb_reads_used_from_vm_swapusage_and_none_when_unread(monkeypatch):
    monkeypatch.setattr(budget, "_out", lambda a: "total = 2048.00M  used = 1023.25M  free = 1024.75M  (encrypted)")
    assert budget.swap_mb() == 1023.25
    monkeypatch.setattr(budget, "_out", lambda a: "total = 6.00G  used = 1.50G  free = 4.50G")
    assert budget.swap_mb() == 1536.0
    monkeypatch.setattr(budget, "_out", lambda a: "")
    assert budget.swap_mb() is None


def test_backoff_grows_with_full_jitter_and_a_cap():
    assert [budget.backoff(i, rng=lambda: 1.0) for i in range(6)] == [2.0, 4.0, 8.0, 16.0, 32.0, 64.0]
    assert [budget.backoff(3, rng=lambda: 0.0), budget.backoff(3, rng=lambda: 0.5)] == [8.0, 12.0]
    assert budget.backoff(20, rng=lambda: 1.0) == 120.0


def test_never_spawns_past_the_cap():
    sp = budget.Spawns({"coders": 1, "test_runs": 1})
    sp.add("coders", "coder-a")
    assert sp.can("coders", "coder-b") == (False, "coders cap 1 reached")
    assert sp.can("coders", "coder-a") == (False, "coders coder-a already running")
    with pytest.raises(RuntimeError):
        sp.add("coders", "coder-b")
    sp.remove("coders", "coder-a")
    assert sp.can("coders", "coder-b")[0]


def test_machine_reads_this_mac():
    m = budget.machine()
    assert m["free_mb"] >= 0 and m["pressure"] in ("normal", "warn", "critical", "?") and m["load1"] >= 0


def test_swap_is_tight_only_with_memory_pressure_or_growth_or_over_the_hard_bound():
    """#7762: the iMac sat at 4403 MB of swap with 71% of its memory free and gave no check slot. The total in use refuses nothing
    by itself: over SWAP_MB_MAX it takes memory pressure, or growth since the reading before; over SWAP_MB_HARD it always refuses.
    A reading with neither a pressure nor a growth keeps the old rule."""
    over = budget.SWAP_MB_MAX + 307
    assert budget.swap_tight(over, "normal", 0.0) == "" and budget.swap_tight(over, "normal") == ""
    assert budget.swap_tight(over, "?", 10.0) == "", "pressure unread, the swap steady: not tight"
    assert "memory pressure warn" in budget.swap_tight(over, "warn", 0.0)
    assert "grew" in budget.swap_tight(over, "normal", budget.SWAP_GROWTH_MB + 1)
    assert "no memory pressure or growth reading" in budget.swap_tight(over)
    assert budget.swap_tight(budget.SWAP_MB_MAX, "critical", 9999.0) == "", "under the bound the swap never refuses"
    assert "hard bound" in budget.swap_tight(budget.SWAP_MB_HARD + 1, "normal", 0.0)
    assert all("swap in use" in budget.swap_tight(budget.SWAP_MB_HARD + 1, p) for p in ("normal", "warn", "?"))


def test_pressure_reads_the_kernel_level(monkeypatch):
    monkeypatch.setattr(budget, "_out", lambda args: "2\n")
    assert budget.pressure() == "warn"
    monkeypatch.setattr(budget, "_out", lambda args: "")
    assert budget.pressure() == "?"
