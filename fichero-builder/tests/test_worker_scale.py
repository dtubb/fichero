"""#9403: with [queue].workers_max, queue.follow_capacity sets the writer count from the 15-minute load, swap and unreachable runners;
harness.toml is never rewritten. Fake readings drive every step."""
from __future__ import annotations

import pytest

from fichero_builder import journal, queue, worker_count

T0 = 1_800_000_000.0
CALM = {"swap_pct": 10.0, "down": []}


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "ONLY", [()])
    monkeypatch.setattr(queue, "LANES_MAX", [0])
    monkeypatch.setattr(queue, "LANES_MIN", [1])
    monkeypatch.setattr(queue, "WRITERS", [0])
    monkeypatch.setattr(worker_count, "LAST", [0.0])
    (tmp_path / "harness.toml").write_text("[queue]\nworkers = 6\nworkers_max = 8\n[machines.pro]\nrole = \"land\"\ncores = 8\nram_gb = 32\ncheck_slots = 1\nbuild_slots = 0\ntest_workers = 2\nmin_free_gb = 30\nwork_root = \"/w\"\nchecks_beside_build = 0\n")
    return tmp_path


def step(root, n, at, load=10.0, **press):
    """One tick: follow_capacity with nothing waiting, a quiet machine, and the fake 15-minute load and runner/swap readings."""
    r = {**CALM, **press}
    worker_count.load15 = lambda: load
    worker_count.pressure = lambda: r
    return queue.follow_capacity(root, n, slots=4, per_core=0.1, spent=0, swap_mb=0.0, pressure="normal", now=at, free_mb=1e5, rss_mb=200.0)


@pytest.fixture(autouse=True)
def _restore(monkeypatch):
    monkeypatch.setattr(worker_count, "load15", worker_count.load15)
    monkeypatch.setattr(worker_count, "pressure", worker_count.pressure)


def rows():
    return [r["detail"] for r in journal.read() if r.get("event") == "capacity"]


def test_load_over_the_ceiling_takes_one_writer_off_with_the_reason_and_the_file_is_untouched(world):
    before = (world / "harness.toml").read_text()
    assert step(world, 6, T0, load=31.0) == 5
    assert "writers 6 -> 5: load15: 31 over the ceiling 30" in rows()[0]
    assert [r["reason"] for r in journal.read() if r.get("event") == "capacity"] == ["load15"], "the reason field is a label only"
    assert (world / "harness.toml").read_text() == before


def test_swap_over_85_percent_and_an_unreachable_runner_each_take_one_off(world):
    assert step(world, 6, T0, swap_pct=86.0) == 5 and "swap85: 86% over 85%" in rows()[0]
    assert step(world, 6, T0 + 600, down=["pro-tester"]) == 4 and "unreachable: pro-tester" in rows()[1]


def test_no_flapping_one_step_per_ten_minutes(world):
    assert step(world, 6, T0, load=40.0) == 5
    assert step(world, 6, T0 + 599, load=40.0) == 5 and len(rows()) == 1
    assert step(world, 6, T0 + 600, load=40.0) == 4 and len(rows()) == 2


def test_never_below_two(world):
    n = [step(world, 6, T0 + 600 * i, load=99.0) for i in range(8)]
    assert n[-1] == 2 and min(n) == 2


def test_up_one_only_under_half_the_ceiling_never_over_workers_max_and_one_per_ten_minutes(world):
    assert step(world, 6, T0 + 600, load=16.0) == 6, "16 is over half of 30: no step"
    assert step(world, 6, T0 + 600, load=10.0) == 7 and "writers 6 -> 7" in rows()[-1]
    assert step(world, 6, T0 + 1000, load=10.0) == 7, "one step per 10 minutes"
    assert step(world, 6, T0 + 1200, load=10.0) == 8
    assert step(world, 6, T0 + 1800, load=10.0) == 8, "workers_max"


def test_without_workers_max_nothing_moves(world):
    (world / "harness.toml").write_text("[queue]\nworkers = 6\n")
    assert step(world, 6, T0, load=99.0) == 0 and rows() == []


def test_the_ceiling_comes_from_the_land_machine(world):
    (world / "harness.toml").write_text("[queue]\nworkers = 6\nworkers_max = 8\n[machines.pro]\nrole = \"land\"\ncores = 8\nram_gb = 32\ncheck_slots = 1\nbuild_slots = 0\ntest_workers = 2\nmin_free_gb = 30\nwork_root = \"/w\"\nchecks_beside_build = 0\nload_ceiling = 50\n")
    assert step(world, 6, T0, load=40.0) == 6 and rows() == [], "40 is under 50 and over half of it"
    assert step(world, 6, T0 + 600, load=51.0) == 5


def test_swap_and_runners_are_not_read_inside_the_ten_minute_hold(world):
    step(world, 6, T0, load=40.0)

    def boom():
        raise AssertionError("read inside the hold")
    worker_count.pressure = boom
    assert queue.follow_capacity(world, 6, slots=4, per_core=0.1, spent=0, swap_mb=0.0, pressure="normal", now=T0 + 60, free_mb=1e5, rss_mb=200.0) == 5


def test_lanes_max_is_the_cap_when_set(world):
    queue.LANES_MAX[0] = 6
    assert step(world, 6, T0, load=10.0) == 6


def test_workers_max_is_the_floor_of_two_even_when_lanes_max_is_also_set(world):
    queue.LANES_MAX[0] = 6
    n = [step(world, 6, T0 + 600 * i, load=99.0) for i in range(8)]
    assert n[-1] == 2 and min(n) == 2


def test_a_calm_tick_that_moves_nothing_does_not_use_up_the_gap(world):
    assert step(world, 8, T0, load=10.0) == 8, "calm at workers_max: no step"
    assert step(world, 8, T0 + 60, load=40.0) == 7, "load over the ceiling 60 s later: one off"


def test_the_helpers_are_pure(world):
    worker_count.load15 = lambda: 10.0
    assert worker_count.calm(world, T0) and worker_count.calm(world, T0) and worker_count.LAST == [0.0]
    worker_count.load15 = lambda: 99.0
    assert worker_count.pressure_why(world, T0) and worker_count.LAST == [0.0]


def test_workers_zero_is_stop_even_with_workers_max_set(world):
    (world / "harness.toml").write_text("[queue]\nworkers = 0\nworkers_max = 8\n")
    assert worker_count.workers_max(world) == 0
    assert step(world, 0, T0, load=10.0) == 0 and rows() == [], "no floor of 2: the count stays the file's 0"


def test_the_old_swap_tight_rule_does_not_use_up_the_gap_of_the_new_rules(world):
    worker_count.load15 = lambda: 10.0
    worker_count.pressure = lambda: CALM
    queue.follow_capacity(world, 6, slots=4, per_core=0.1, spent=0, swap_mb=6000.0, pressure="critical", now=T0, free_mb=1e5, rss_mb=200.0)
    assert [r["reason"] for r in journal.read() if r.get("event") == "capacity"] == ["swap"] and worker_count.LAST == [0.0]
    assert step(world, 5, T0 + 60, load=40.0) == 4, "the new load rule still acts 60 s after a swap-tight step"


def test_the_new_swap_rule_has_its_own_label(world):
    step(world, 6, T0, swap_pct=90.0)
    assert [r["reason"] for r in journal.read() if r.get("event") == "capacity"] == ["swap85"] and worker_count.LAST == [T0]


def test_the_ceiling_is_the_land_machines_through_machines_declared(world, monkeypatch):
    from fichero_builder import machines
    seen = []
    real = machines.declared
    monkeypatch.setattr(machines, "declared", lambda doc: seen.append(1) or real(doc))
    assert worker_count._ceiling(world) == 30.0 and seen, "no load_ceiling: the default, read through machines.declared"
    (world / "harness.toml").write_text((world / "harness.toml").read_text() + "load_ceiling = 44\n")
    assert worker_count._ceiling(world) == 44.0
    (world / "harness.toml").write_text("[queue]\nworkers = 6\nworkers_max = 8\n")
    assert worker_count._ceiling(world) == worker_count.LOAD_CEILING
