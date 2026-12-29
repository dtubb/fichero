"""dev-workflows.ux.controls-work (#8710): Pause, Resume and Stop reach the verb the page's buttons call, one console row pair each."""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from fichero_builder import console, journal


@pytest.fixture
def live(tmp_path, monkeypatch):
    """A console on an ephemeral loopback port over a temp state dir; the verbs go to a fake runner that records argv."""
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(console, "ROOT", tmp_path)
    monkeypatch.setattr(console.queue, "load", lambda: [])
    ran = []
    monkeypatch.setattr(console, "run_verb", lambda argv: ran.append(argv) or (0, "ok"))
    srv = console.server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", ran
    srv.shutdown()


def _post(url, path, body, token):
    req = urllib.request.Request(url + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Builder-Token": token})
    try:
        r = urllib.request.urlopen(req, timeout=5)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _wait(pred):
    for _ in range(200):
        if pred():
            return True
        time.sleep(0.02)
    return False


def test_pause_resume_and_stop_each_reach_the_verb_and_write_one_console_row_pair(live):
    """POST /api/action with the console's token: each of pause, resume and stop calls its `queue` verb once and writes
    one `started` and one `ended` console row for that verb."""
    url, ran = live
    wanted = [("pause", ["queue", "pause", "--lane", "b"]),
              ("resume", ["queue", "resume", "--lane", "b"]),
              ("stop", ["queue", "stop", "--lane", "b"])]
    for n, (verb, want) in enumerate(wanted, 1):
        code, body = _post(url, "/api/action", {"verb": verb, "args": {"lane": "b"}}, console.TOKEN)
        assert code == 200 and body["ok"], (verb, body)
        assert _wait(lambda: len(ran) == n), (verb, ran)
        assert ran[-1][3:3 + len(want)] == want, (verb, ran[-1])
    assert _wait(lambda: sum(1 for r in journal.read() if r["event"] == "console" and r.get("state") == "ended") == 3), "each one ended row"
    rows = [r for r in journal.read() if r["event"] == "console"]
    for verb, _want in wanted:
        assert [r["state"] for r in rows if r["verb"] == verb] == ["started", "ended"], (verb, rows)
        assert all(r["ok"] for r in rows if r["verb"] == verb and r["state"] == "ended"), verb
