#!/usr/bin/env python3
"""Launch the iOS app in a simulator before the release run ships it (#7764).

`release-all.sh` runs this before the iOS archive; the nightly's `ios` stage is a `release-all.sh --ios-only` run, so it
runs it too. It builds the scheme, configuration and feature tier the archive uses for the iOS Simulator, boots one iPhone simulator, installs the app and
launches it with `xcrun simctl launch --console-pty`. The check is red when the process is gone before ALIVE_SECONDS
have passed, or when a Fichero crash report appears in DiagnosticReports after the launch; the crash report is copied to
--attach-dir. A Mac with no iOS simulator runtime is a red of its own, never a pass.

Exit codes: 0 alive, 1 not alive or crashed, 2 build or install failed, 3 no iOS simulator runtime.
"""

from __future__ import annotations

import argparse
import json
import plistlib
import shutil
import subprocess
import sys
import time
from pathlib import Path

ALIVE_SECONDS = 20
OK, DEAD, BUILD_FAILED, NO_RUNTIME = 0, 1, 2, 3
REPORTS = Path("~/Library/Logs/DiagnosticReports").expanduser()


def crash_reports(reports_dir: Path, since: float, prefixes: tuple[str, ...] = ("Fichero",)) -> list[Path]:
    """Crash reports (.ips, .crash) whose name starts with one of `prefixes`, written at or after `since` (epoch seconds)."""
    if not reports_dir.is_dir():
        return []
    return sorted(p for p in reports_dir.iterdir()
                  if p.name.startswith(prefixes) and p.suffix in (".ips", ".crash") and p.stat().st_mtime >= since)


def decide(*, runtime: bool, built: bool, alive: bool, crashes: list[Path]) -> tuple[int, str]:
    """The verdict: (exit code, one line). A missing runtime and a failed build come before anything about the launch."""
    if not runtime:
        return NO_RUNTIME, "no iOS simulator runtime on this Mac (install: xcodebuild -downloadPlatform iOS); the launch was not checked"
    if not built:
        return BUILD_FAILED, "the iOS Simulator build or install failed"
    if crashes:
        return DEAD, "crash report: " + ", ".join(p.name for p in crashes)
    if not alive:
        return DEAD, f"the app was not running {ALIVE_SECONDS} s after the launch"
    return OK, f"the app was alive {ALIVE_SECONDS} s after the launch"


def attach(crashes: list[Path], attach_dir: Path) -> list[Path]:
    """Copy each crash report to `attach_dir` so the red carries it."""
    attach_dir.mkdir(parents=True, exist_ok=True)
    return [Path(shutil.copy2(p, attach_dir / p.name)) for p in crashes]


def pick_device(listing: dict) -> str | None:
    """The UDID of an available iPhone on an iOS runtime from `simctl list devices available -j`, else None."""
    for runtime, devices in sorted(listing.get("devices", {}).items(), reverse=True):
        if ".iOS-" not in runtime:
            continue
        for d in devices:
            if d.get("isAvailable", True) and d.get("name", "").startswith("iPhone"):
                return d["udid"]
    return None


def run(cmd):
    return subprocess.run(cmd, text=True, capture_output=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--scheme", required=True)
    ap.add_argument("--configuration", required=True)
    ap.add_argument("--tier", required=True, help="FICHERO_FEATURE_TIER, as the archive sets it")
    ap.add_argument("--derived", required=True, help="derived data dir for the simulator build")
    ap.add_argument("--attach-dir", required=True, help="where a crash report is copied to")
    ap.add_argument("--reports-dir", default=str(REPORTS))
    ap.add_argument("--alive-seconds", type=float, default=ALIVE_SECONDS)
    a = ap.parse_args(argv)

    udid = pick_device(json.loads(run(["xcrun", "simctl", "list", "devices", "available", "-j"]).stdout or "{}"))
    if udid is None:
        print("ios-launch: " + decide(runtime=False, built=False, alive=False, crashes=[])[1], file=sys.stderr)
        return NO_RUNTIME

    build = run(["xcodebuild", "-project", a.project, "-scheme", a.scheme, "-configuration", a.configuration,
                 "-destination", f"id={udid}", "-derivedDataPath", a.derived, "-skipPackagePluginValidation",
                 f"FICHERO_FEATURE_TIER={a.tier}", "build"])
    apps = sorted(Path(a.derived).glob("Build/Products/*-iphonesimulator/*.app"))
    built = build.returncode == 0 and bool(apps)
    failed_log = build.stdout or ""
    alive, crashes = False, []
    if built:
        bundle_id = plistlib.loads((apps[0] / "Info.plist").read_bytes())["CFBundleIdentifier"]
        proc = None
        try:
            boot = run(["xcrun", "simctl", "bootstatus", udid, "-b"])
            install = run(["xcrun", "simctl", "install", udid, str(apps[0])]) if boot.returncode == 0 else boot
            built = boot.returncode == 0 and install.returncode == 0
            if not built:
                failed_log = (install.stdout or "") + (install.stderr or "")
            else:
                since = time.time()
                proc = subprocess.Popen(["xcrun", "simctl", "launch", "--console-pty", "--terminate-running-process", udid, bundle_id],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(a.alive_seconds)
                alive = proc.poll() is None
                crashes = crash_reports(Path(a.reports_dir), since)
        finally:
            if proc is not None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
            run(["xcrun", "simctl", "terminate", udid, bundle_id])
            run(["xcrun", "simctl", "shutdown", udid])
    code, line = decide(runtime=True, built=built, alive=alive, crashes=crashes)
    for p in attach(crashes, Path(a.attach_dir)):
        print(f"ios-launch: crash report attached: {p}", file=sys.stderr)
    print(f"ios-launch: {line}", file=sys.stderr if code else sys.stdout)
    if code == BUILD_FAILED:
        print(failed_log[-3000:], file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
