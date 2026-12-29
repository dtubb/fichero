"""#9184: the mtime manifest keeps nanoseconds, so a cache hit is an incremental build (Xcode's build database compares full precision)."""
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts/ci_mtimes.py"


def _run(cwd, *args):
    subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, check=True, capture_output=True)


def test_an_unchanged_file_gets_its_exact_nanosecond_mtime_back_and_a_legacy_seconds_manifest_still_restores(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    f = tmp_path / "a.swift"
    f.write_text("let a = 1\n")
    subprocess.run(["git", "add", "a.swift"], cwd=tmp_path, check=True)
    ns = 1_577_880_000_123_456_789
    os.utime(f, ns=(ns, ns))
    _run(tmp_path, "save", "m.txt")
    os.utime(f, ns=(1, 1))  # a fresh checkout stamps it now
    _run(tmp_path, "restore", "m.txt")
    assert f.stat().st_mtime_ns == ns
    (tmp_path / "legacy.txt").write_text((tmp_path / "m.txt").read_text().replace(str(ns), "1577880000"))
    _run(tmp_path, "restore", "legacy.txt")
    assert f.stat().st_mtime_ns == 1_577_880_000 * 10**9


def test_a_changed_file_keeps_its_checkout_mtime(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    f = tmp_path / "a.swift"
    f.write_text("let a = 1\n")
    subprocess.run(["git", "add", "a.swift"], cwd=tmp_path, check=True)
    _run(tmp_path, "save", "m.txt")
    f.write_text("let a = 2\n")
    subprocess.run(["git", "add", "a.swift"], cwd=tmp_path, check=True)
    os.utime(f, ns=(5, 5))
    _run(tmp_path, "restore", "m.txt")
    assert f.stat().st_mtime_ns == 5
