"""scripts/stamp_build_info_into_app.sh writes the build identity into Info.plist (#7107).

A dev build's version comes from Version.xcconfig, which can be stale, so the About box needs the
commit, branch, build date, tree state and configuration from the build itself.
"""

from __future__ import annotations

import plistlib
import subprocess
from pathlib import Path

import pytest

# the script writes Info.plist through /usr/libexec/PlistBuddy, which only macOS has; the engine-macos job runs these
pytestmark = pytest.mark.macos_only(reason="stamp_build_info_into_app.sh uses /usr/libexec/PlistBuddy, a macOS tool")

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT = REPO_ROOT / "scripts" / "stamp_build_info_into_app.sh"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _stamp(tmp_path: Path, *, dirty: bool) -> dict:
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / SCRIPT.name).write_bytes(SCRIPT.read_bytes())
    _git(repo, "init", "-q", "-b", "feature-x")
    (repo / "f.txt").write_text("a", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    if dirty:
        (repo / "f.txt").write_text("b", encoding="utf-8")
    plist = tmp_path / "Info.plist"
    plist.write_bytes(plistlib.dumps({"CFBundleName": "x"}))
    subprocess.run(["bash", str(repo / "scripts" / SCRIPT.name), str(plist), "Dev Local"], check=True)
    stamped = plistlib.loads(plist.read_bytes())
    stamped["_head"] = _git(repo, "rev-parse", "--short=10", "HEAD")
    return stamped


def test_clean_tree_is_stamped(tmp_path: Path) -> None:
    stamped = _stamp(tmp_path, dirty=False)
    assert stamped["FicheroBuildSHA"] == stamped["_head"]
    assert stamped["FicheroBuildBranch"] == "feature-x"
    assert stamped["FicheroBuildDirty"] == "NO"
    assert stamped["FicheroBuildConfiguration"] == "Dev Local"
    assert stamped["FicheroBuildDate"].endswith("Z") and "T" in stamped["FicheroBuildDate"]


def test_uncommitted_changes_are_stamped(tmp_path: Path) -> None:
    assert _stamp(tmp_path, dirty=True)["FicheroBuildDirty"] == "YES"
