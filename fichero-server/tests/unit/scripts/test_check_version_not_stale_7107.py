"""scripts/check_version_not_stale.py fails when Version.xcconfig is older than the newest v* tag (#7107)."""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT = REPO_ROOT / "scripts" / "check_version_not_stale.py"


def _repo(tmp_path: Path, marketing: str, tags: list[str]) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                       capture_output=True)

    git("init", "-q")
    (tmp_path / "fichero" / "Configs").mkdir(parents=True)
    (tmp_path / "fichero" / "Configs" / "Version.xcconfig").write_text(
        f"MARKETING_VERSION = {marketing}\nCURRENT_PROJECT_VERSION = 1\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "init")
    for tag in tags:
        git("tag", tag)
    return tmp_path


def _run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["python3", str(SCRIPT), "--root", str(root)], capture_output=True, text=True)


def test_version_older_than_the_newest_tag_fails(tmp_path: Path) -> None:
    result = _run(_repo(tmp_path, "2026.11.12", ["v2026.11.9", "v2026.11.27"]))
    assert result.returncode == 1
    assert "2026.11.12" in result.stderr and "v2026.11.27" in result.stderr


def test_version_at_or_past_the_newest_tag_passes(tmp_path: Path) -> None:
    assert _run(_repo(tmp_path, "2026.11.27-beta", ["v2026.11.27"])).returncode == 0


def test_a_sub_numbered_tag_is_newer_than_its_date(tmp_path: Path) -> None:
    assert _run(_repo(tmp_path, "2026.11.27", ["v2026.11.27.2"])).returncode == 1


def test_no_tags_fails_loudly(tmp_path: Path) -> None:
    result = _run(_repo(tmp_path, "2026.11.27", []))
    assert result.returncode == 1 and "no v* tag" in result.stderr
