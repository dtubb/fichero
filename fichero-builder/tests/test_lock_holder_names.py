"""#8306: the background Swift probe and canary name themselves in the build lock file, and give way to a waiting train."""
import os
import threading
import time

from fichero_builder import check_tool, journal


def _cfg(tmp_path):
    return check_tool.Config(build_lock=str(tmp_path / "build.lock"))


def _holder_seen_by(tmp_path, monkeypatch, fn):
    seen = []

    def fake_tests(root, cfg, *a, **k):
        with check_tool.build_lock(cfg):
            seen.append((tmp_path / "build.lock").read_text())
        return {"ok": True}
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(check_tool, "swift_tests", fake_tests)
    monkeypatch.setattr(check_tool, "swift_canary", lambda root, cfg, h, cold: fake_tests(root, cfg))
    monkeypatch.setattr(check_tool, "_state_json_write", lambda *a, **k: None)
    fn()
    return seen[0]


def test_the_swift_probe_names_itself_as_the_lock_holder(tmp_path, monkeypatch):
    def tick():
        t = threading.Thread(target=check_tool._in_thread, args=(set(), "swift-probe", check_tool.swift_probe, tmp_path, _cfg(tmp_path)))
        t.start()
        t.join()
    assert _holder_seen_by(tmp_path, monkeypatch, tick) == f"{os.getpid()} swift-probe"


def test_the_swift_canary_names_itself_as_the_lock_holder(tmp_path, monkeypatch):
    monkeypatch.setattr(check_tool, "_build_hosts", lambda cfg: ("h",))
    monkeypatch.setattr(check_tool, "on_this_mac", lambda h: False)
    held = _holder_seen_by(tmp_path, monkeypatch, lambda: check_tool.swift_canaries(tmp_path, _cfg(tmp_path), True))
    assert held == f"{os.getpid()} swift-canary"


def test_an_unkeyed_thread_is_named_by_its_thread_name_never_unnamed(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    out = []

    def run():
        with check_tool.build_lock(_cfg(tmp_path)):
            out.append((tmp_path / "build.lock").read_text())
    t = threading.Thread(target=run, name="some-background-tick")
    t.start()
    t.join()
    assert out == [f"{os.getpid()} some-background-tick"]


def test_a_background_holder_gives_way_to_a_waiting_train(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(check_tool, "BUILD_YIELD_S", 0.05)
    cfg = _cfg(tmp_path)
    lp = tmp_path / "build.lock"
    want = lp.with_name(lp.name + f".train-{os.getpid()}-1")
    want.write_text("train x")
    got = []

    def bg():
        check_tool._KEY[0] = "swift-probe"
        with check_tool.build_lock(cfg):
            got.append(time.time())
    t = threading.Thread(target=bg)
    t.start()
    time.sleep(0.4)
    assert not got  # the train is waiting: the probe does not take the lock
    want.unlink()
    t.join(5)
    assert got
