"""#8308: an abandoned train thread that is still alive holds neither the re-exec nor a drain; a train's ssh ends at its deadline."""
import subprocess
import threading
import time

from fichero_builder import check_tool, queue


def _alive():
    stop = threading.Event()
    t = threading.Thread(target=stop.wait, args=(30,), daemon=True)
    t.start()
    return t, stop


def test_an_abandoned_alive_train_thread_does_not_count_as_a_running_train(monkeypatch):
    first, stop1 = _alive()
    second, stop2 = _alive()
    monkeypatch.setattr(queue, "TRAIN_THREAD", [first])
    monkeypatch.setattr(queue, "FIRST_TID", ["t-1"])
    monkeypatch.setattr(queue, "SECOND", {"thread": second, "tid": "t-2"})
    monkeypatch.setattr(queue, "ABANDONED", set())
    monkeypatch.setattr(queue, "RESUME", {})
    try:
        assert queue.train_running()
        queue.ABANDONED.add("t-1")
        assert queue.train_running(), "the second is still live"
        queue.ABANDONED.add("t-2")
        assert not queue.train_running(), "both abandoned: a re-exec may go"
    finally:
        stop1.set()
        stop2.set()


def test_a_train_threads_ssh_is_bounded_by_the_trains_deadline(monkeypatch):
    seen = []
    monkeypatch.setattr(check_tool, "_host_marked", lambda h: False)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: seen.append(k["timeout"]) or subprocess.CompletedProcess([], 0, b"", b""))
    check_tool._ssh("h", "true", 600)
    check_tool.TRAIN_LIMIT.at = time.time() + 20
    try:
        check_tool._ssh("h", "true", 600)
    finally:
        check_tool.TRAIN_LIMIT.at = None
    assert seen[0] == 600 and seen[1] <= 20
