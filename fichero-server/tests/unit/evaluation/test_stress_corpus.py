"""The stress corpus fetch (#8300 step 1.3): a local file server stands in for the upstream; no outside connection."""
from __future__ import annotations

import copy
import hashlib
import http.server
import json
import threading
from pathlib import Path
from typing import Any

import pytest

from fichero_server.evaluation import stress_corpus as sc

FILES = {"p1.png": b"image-one", "p1.xml": b"<PcGts/>", "p2.png": b"image-two", "p2.xml": b"<PcGts>2</PcGts>",
         "p3.png": b"image-three", "p3.xml": b"<PcGts>3</PcGts>"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture()
def upstream(tmp_path):
    root = tmp_path / "up" / "rev1"
    root.mkdir(parents=True)
    for name, data in FILES.items():
        (root / name).write_bytes(data)
    handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(root.parent), **k)  # noqa: E731
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", root
    server.shutdown()


def row(url: str, set_id: str = "demo-set", **changes: Any) -> dict:
    pages = ["p1", "p2", "p3"]
    entry = {"id": set_id, "name": "Demo", "url": url, "status": "VERIFIED", "stress": {
        "cells": ["script.demo", "mix.demo"], "pin": "rev1", "pages": pages, "licence_id": "CC-BY-4.0",
        "language": "xx", "script": "Xxxx", "direction": "ltr", "hand": "print", "doc_type": "register", "max_mb": 1,
        "convention": {f: "x" for f in sc.CONVENTION_FIELDS},
        "files": {p: {"path": f"{p}.png", "sha256": sha(FILES[f"{p}.png"]),
                      "truth": {"path": f"{p}.xml", "sha256": sha(FILES[f"{p}.xml"])}} for p in pages}}}
    entry = copy.deepcopy(entry)
    for path, value in changes.items():
        node = entry
        *head, last = path.split(".")
        for key in head:
            node = node[key]
        node[last] = value
    return entry


class FakeEngine:
    env: dict = {}

    def __init__(self, work: Path):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None


class FakeCli:
    """Records every command; `import` makes a document of each staged image."""
    log: list[tuple] = []
    docs: list[str] = []

    def __init__(self, env: dict, library: str):
        self.library = library

    def run(self, *args: str, library: bool = True, check: bool = True):
        FakeCli.log.append(args)
        if args[0] == "library":
            Path(args[2]).mkdir(parents=True, exist_ok=True)
            return {"status": "created"}
        if args[0] == "import":
            FakeCli.docs += sorted(p.name for p in Path(args[1]).iterdir())
            return {}
        if args[:2] == ("docs", "list-documents"):
            return {"items": [{"id": f"id-{n}", "name": n, "doc_type": "page"} for n in FakeCli.docs]}
        return {}


@pytest.fixture(autouse=True)
def _reset():
    FakeCli.log, FakeCli.docs = [], []


def run(entries, tmp_path, cells=("script",)):
    return sc.fetch(entries, list(cells), tmp_path / "cache", tmp_path / "scratch", engine_factory=FakeEngine, cli_factory=FakeCli)


def test_fetch_downloads_only_listed_files_and_checks_hashes(upstream, tmp_path):
    url, root = upstream
    (root / "unlisted.png").write_bytes(b"never asked for")
    results = run([row(url + "/")], tmp_path)
    assert results == [{"set": "demo-set", "status": "fetched", "pages": ["p1", "p2", "p3"], "reasons": []}]
    assert sorted(p.name for p in (tmp_path / "cache").iterdir()) == sorted(sha(d) for d in FILES.values())
    imports = [a for a in FakeCli.log if a[0] == "import-page"]
    assert len(imports) == 3 and all("--ground-truth" in a for a in imports)
    meta = json.loads((tmp_path / "scratch" / "sets" / "demo-set" / "truth" / "p1.truth.json").read_text())
    assert meta["licence"] == "CC-BY-4.0" and meta["pin"] == "rev1" and meta["convention"]["level"] == "x"
    # a second fetch reads the cache: the server is not needed
    (root / "p1.png").unlink()
    assert run([row(url)], tmp_path)[0]["status"] == "fetched"


def test_fetch_refuses_a_changed_upstream_and_a_cap(upstream, tmp_path):
    url, root = upstream
    (root / "p2.png").write_bytes(b"changed under its pin")
    [result] = run([row(url)], tmp_path)
    assert result["status"] == "refused" and "upstream changed under its pin" in result["reasons"][0]
    assert not [a for a in FakeCli.log if a[0] == "import"]
    big = {"p1.png": b"x" * 2048}
    (root / "p1.png").write_bytes(big["p1.png"])
    capped = row(url, **{"stress.max_mb": 0.001, "stress.files.p1.sha256": sha(big["p1.png"])})
    [result] = run([capped], tmp_path / "again")
    assert "over max_mb" in result["reasons"][0]


def test_fetch_refuses_unverified_row_and_goes_on(upstream, tmp_path):
    url, _ = upstream
    bad = [row(url, "unverified", status="UNVERIFIED"), row(url, "nc", **{"stress.licence_id": "CC-BY-NC-4.0"}),
           row(url, "nopin", **{"stress.pin": ""}), row(url, "good")]
    by_set = {r["set"]: r for r in run(bad, tmp_path)}
    assert by_set["good"]["status"] == "fetched"
    assert "not VERIFIED" in by_set["unverified"]["reasons"][0]
    assert "not on the allowed list" in by_set["nc"]["reasons"][0]
    assert any("stress.pin is missing" in r for r in by_set["nopin"]["reasons"])
    assert {r["status"] for k, r in by_set.items() if k != "good"} == {"refused"}


def test_fetch_asks_by_cell_axis_or_all(upstream, tmp_path):
    url, _ = upstream
    entries = [row(url, "a"), row(url, "b", **{"stress.cells": ["hand.demo"]})]
    assert [e["id"] for e in sc.select(entries, ["script.demo"])] == ["a"]
    assert [e["id"] for e in sc.select(entries, ["hand"])] == ["b"]
    assert [e["id"] for e in sc.select(entries, ["all"])] == ["a", "b"]
    assert sc.select(entries, ["scrip"]) == []


def test_fetch_writes_only_the_scratch_library(upstream, tmp_path):
    url, _ = upstream
    work = tmp_path / "work"
    work.mkdir()
    before = {p for p in tmp_path.rglob("*")}
    sc.fetch([row(url)], ["all"], work / "cache", work / "scratch", engine_factory=FakeEngine, cli_factory=FakeCli)
    new = {p for p in tmp_path.rglob("*")} - before
    assert all(str(p).startswith(str(work)) for p in new)
    libs = [a[2] for a in FakeCli.log if a[0] == "library"]
    assert libs == [str((work / "scratch").resolve() / "stress.fichero")]
    assert sc.fetch([row(url)], ["all"], work / "cache", work / "scratch", rebuild=True,
                    engine_factory=FakeEngine, cli_factory=FakeCli)[0]["status"] == "fetched"


def test_fetcher_rules_match_the_catalogue_guard():
    """The engine cannot import scripts/, so the guard keeps its own copy of the rules: they must not drift."""
    import importlib.util
    from pathlib import Path

    from fichero_server.evaluation import stress_corpus as sc

    script = Path(__file__).resolve().parents[4] / "scripts" / "check_stress_catalogue.py"
    spec = importlib.util.spec_from_file_location("check_stress_catalogue_drift", script)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    for name in ("AXES", "ALLOWED_LICENCES", "CONVENTION_FIELDS", "STRESS_FIELDS", "MIN_PAGES"):
        assert getattr(sc, name) == getattr(guard, name), name
    for name in ("PRIVATE_WORDS", "CELL_ID", "SHA256"):
        assert getattr(sc, name).pattern == getattr(guard, name).pattern, name
    entry = {"id": "x", "name": "n", "url": "u", "status": "DRAFT", "stress": {"cells": ["bad"], "pages": ["a"]}}
    assert sc.judge_entry(entry) == guard.judge_entry(entry)


def test_fetch_passes_the_egress_gate_before_any_connection(upstream, tmp_path, monkeypatch):
    url, _ = upstream
    monkeypatch.setenv("FICHERO_LOCAL_ONLY", "1")
    monkeypatch.setattr(sc.urllib.request, "urlopen", lambda *a, **k: pytest.fail("a connection opened past the gate"))
    [result] = run([row(url)], tmp_path)
    assert result["status"] == "refused" and "Local-only mode is on" in result["reasons"][0]
    assert not (tmp_path / "cache").exists() or not any((tmp_path / "cache").iterdir())
