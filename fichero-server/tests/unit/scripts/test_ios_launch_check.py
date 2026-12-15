"""scripts/ios_launch_check.py: the decision logic of the iOS launch check before the release uploads (#7764).
No simulator or Apple call is real here."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "ios_launch_check.py"
_SPEC = importlib.util.spec_from_file_location("ios_launch_check", _SCRIPT)
ilc = importlib.util.module_from_spec(_SPEC)
sys.modules["ios_launch_check"] = ilc
_SPEC.loader.exec_module(ilc)


def test_alive_after_the_wait_is_green():
    assert ilc.decide(runtime=True, built=True, alive=True, crashes=[])[0] == 0


def test_a_process_gone_before_the_wait_is_red():
    code, line = ilc.decide(runtime=True, built=True, alive=False, crashes=[])
    assert code == 1 and "not running" in line


def test_a_crash_report_is_red_even_when_the_process_looks_alive(tmp_path):
    report = tmp_path / "Fichero-2026-12-14.ips"
    report.write_text("{}")
    code, line = ilc.decide(runtime=True, built=True, alive=True, crashes=[report])
    assert code == 1 and report.name in line


def test_no_simulator_runtime_is_its_own_loud_red_never_a_pass():
    code, line = ilc.decide(runtime=False, built=True, alive=True, crashes=[])
    assert code == 3 and "-downloadPlatform iOS" in line


def test_a_failed_build_is_exit_2():
    assert ilc.decide(runtime=True, built=False, alive=False, crashes=[])[0] == 2


def test_pick_device_takes_an_available_iphone_on_an_ios_runtime():
    listing = {"devices": {
        "com.apple.CoreSimulator.SimRuntime.watchOS-11-0": [{"name": "iPhone Watch", "udid": "W", "isAvailable": True}],
        "com.apple.CoreSimulator.SimRuntime.iOS-26-0": [
            {"name": "iPad Pro", "udid": "P", "isAvailable": True},
            {"name": "iPhone 17", "udid": "OFF", "isAvailable": False},
            {"name": "iPhone 17 Pro", "udid": "OK", "isAvailable": True}]}}
    assert ilc.pick_device(listing) == "OK"
    assert ilc.pick_device({"devices": {}}) is None


def test_crash_reports_are_only_fichero_ones_written_after_the_launch(tmp_path):
    old, new, other = tmp_path / "Fichero-old.ips", tmp_path / "Fichero-new.ips", tmp_path / "Safari-new.ips"
    for p in (old, new, other):
        p.write_text("x")
    os.utime(old, (100, 100))
    assert ilc.crash_reports(tmp_path, 1000) == [new]
    assert ilc.crash_reports(tmp_path / "missing", 0) == []


def test_the_crash_report_is_copied_to_the_attach_dir(tmp_path):
    report = tmp_path / "Fichero-x.ips"
    report.write_text("boom")
    out = ilc.attach([report], tmp_path / "att")
    assert [p.read_text() for p in out] == ["boom"]


def test_release_all_runs_the_launch_check_before_the_ios_archive_and_stops_the_part_when_red():
    text = (_SCRIPT.parent / "release-all.sh").read_text()
    body = text[text.index("ios_testflight() {"):]
    assert body.index("ios_launch_check.py") < body.index("-archivePath")
    assert 'fail_part "iOS launch check' in body[:body.index("-archivePath")]


def test_release_all_checks_the_scheme_configuration_and_tier_it_archives():
    text = (_SCRIPT.parent / "release-all.sh").read_text()
    body = text[text.index("ios_testflight() {"):]
    call = body[body.index("ios_launch_check.py"):body.index("-archivePath")]
    assert '--scheme "$IOS_SCHEME" --configuration "$IOS_CONFIG" --tier "$IOS_ARCHIVE_FEATURE_TIER"' in call
