"""Fetching from IIIF servers politely (#5398 slice 2): the archives' servers are not ours."""
from __future__ import annotations

import threading
import time

import pytest

from fichero_server.media.iiif_fetch import FetchFailed, PoliteFetcher, image_url, retry_after_seconds


def test_an_image_is_asked_for_at_the_size_the_reader_needs():
    """WHY: a full-size archive image can be 50 MB; a reader needs about 2,000 px, and the Image API
    scales it on the server, so only that crosses the network."""
    assert image_url("https://iiif.example/img/1/", longest=2000) == "https://iiif.example/img/1/full/!2000,2000/0/default.jpg"
    assert image_url("https://iiif.example/img/1") == "https://iiif.example/img/1/full/max/0/default.jpg"


def test_a_429_storm_is_waited_out_as_the_server_asks():
    """WHY: a server that says 429 with Retry-After is asking us to wait that long. Ignoring it is how a
    harvester gets an archive's server blocked for everyone; the fetch must wait and then succeed."""
    answers = [(429, {"retry-after": "7"}, b"")] * 4 + [(200, {}, b"image")]
    slept: list[float] = []
    fetcher = PoliteFetcher(get=lambda url, timeout: answers.pop(0), sleep=slept.append, base_delay=0.01)
    t0 = time.monotonic()
    assert fetcher.fetch("https://bl.example/iiif/p1/full/!2000,2000/0/default.jpg") == b"image"
    assert fetcher.stats["throttled"] == 4 and fetcher.stats["requests"] == 5
    assert sum(slept) >= 4 * 7 - 1 and time.monotonic() - t0 < 5  # waited (in the fake clock) as asked


def test_a_request_that_is_wrong_is_not_repeated():
    """WHY: a 404 or 403 is not a busy server; retrying it six times is six wasted requests to an
    archive. It fails at once, naming the status."""
    calls = []
    fetcher = PoliteFetcher(get=lambda url, timeout: calls.append(url) or (404, {}, b""), sleep=lambda s: None)
    with pytest.raises(FetchFailed) as failed:
        fetcher.fetch("https://bl.example/missing")
    assert failed.value.status == 404 and len(calls) == 1


def test_it_gives_up_after_its_retries_and_says_how():
    fetcher = PoliteFetcher(get=lambda url, timeout: (503, {}, b""), retries=3, sleep=lambda s: None, base_delay=0.0)
    with pytest.raises(FetchFailed, match="gave up after 4 tries"):
        fetcher.fetch("https://bl.example/busy")


def test_no_more_than_the_cap_are_in_flight_to_one_host():
    """WHY: a reading job runs many threads; the per-host cap is what keeps them from becoming a flood
    on one archive's server."""
    in_flight, peak, lock = [0], [0], threading.Lock()

    def get(url, timeout):
        with lock:
            in_flight[0] += 1
            peak[0] = max(peak[0], in_flight[0])
        time.sleep(0.01)
        with lock:
            in_flight[0] -= 1
        return 200, {}, b"x"

    fetcher = PoliteFetcher(get=get, per_host=2, min_gap=0.0)
    threads = [threading.Thread(target=fetcher.fetch, args=(f"https://bl.example/{i}",)) for i in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert peak[0] == 2


def test_retry_after_may_be_a_date():
    assert retry_after_seconds("Wed, 21 Oct 2015 07:28:00 GMT", now=1445412470.0) == pytest.approx(10.0)
    assert retry_after_seconds("not a date") is None


class _FakeClock:
    """A clock the fetcher's sleep advances, so pacing is tested without real waiting."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def test_requests_to_one_host_start_at_least_the_gap_apart():
    """WHY (iiif.fetch.paced): a cap on concurrency alone still lets two requests fire back to back, over
    and over; an archive wants a steady rhythm. Ten requests to one host never start closer than the gap."""
    clock, starts = _FakeClock(), []
    fetcher = PoliteFetcher(get=lambda url, timeout: starts.append(clock()) or (200, {}, b"x"), sleep=clock.sleep, clock=clock)
    for n in range(10):
        fetcher.fetch(f"https://eap.example/iiif/{n}/info.json")
    assert fetcher.min_gap == 1.0
    assert all(b - a >= 1.0 - 1e-9 for a, b in zip(starts, starts[1:]))
    assert fetcher.stats["paced_waited"] >= 9.0 and fetcher.stats["gap"] == 1.0


def test_two_hosts_do_not_slow_each_other():
    clock, starts = _FakeClock(), {}
    fetcher = PoliteFetcher(get=lambda url, timeout: starts.setdefault(url, clock()) and (200, {}, b"x"), sleep=clock.sleep, clock=clock)
    fetcher.fetch("https://a.example/1")
    fetcher.fetch("https://b.example/1")
    assert starts["https://b.example/1"] == starts["https://a.example/1"]


def test_a_host_can_ask_for_a_slower_gap_and_a_429_lengthens_it():
    clock, starts = _FakeClock(), []
    answers = [(429, {"retry-after": "5"}, b""), (200, {}, b"x"), (200, {}, b"x")]
    fetcher = PoliteFetcher(get=lambda url, timeout: starts.append(clock()) or answers.pop(0), sleep=clock.sleep, clock=clock,
                            base_delay=0.0, host_gaps={"slow.example": 3.0})
    fetcher.fetch("https://slow.example/1")
    assert starts[1] - starts[0] >= 5.0  # the Retry-After
    assert fetcher.gap_for("slow.example") > 3.0  # lengthened after the 429
    fetcher.fetch("https://slow.example/2")
    assert starts[2] - starts[1] > 3.0
    clock.now += 10_000
    assert fetcher.gap_for("slow.example") == 3.0  # and it relaxes after a while


def test_a_host_that_did_not_answer_is_not_asked_again_for_a_minute():
    """WHY (iiif.fetch.unreachable-host-is-remembered): a dead host cost every thumbnail three tries of
    60 s each. After one fetch gives up on a host that never answered, requests to it fail at once with
    the same reason for 60 s, then it is tried again; other hosts are not affected."""
    clock, calls = _FakeClock(), []

    def get(url, timeout):
        calls.append(url)
        if "dead.example" in url:
            raise OSError("timed out")
        return 200, {}, b"x"

    fetcher = PoliteFetcher(get=get, sleep=clock.sleep, clock=clock, retries=2, base_delay=0.0, min_gap=0.0)
    with pytest.raises(FetchFailed):
        fetcher.fetch("https://dead.example/a")
    assert len(calls) == 3
    with pytest.raises(FetchFailed) as second:
        fetcher.fetch("https://dead.example/b")
    assert len(calls) == 3  # no request was made
    assert "timed out" in str(second.value) and second.value.status is None
    assert fetcher.fetch("https://alive.example/a") == b"x"
    clock.now += 61
    with pytest.raises(FetchFailed):
        fetcher.fetch("https://dead.example/c")
    assert len(calls) == 7  # alive (1) + three tries again
