"""The site's Download button links the newest release's DMG by tag (/releases/latest skips pre-releases)."""
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "gen_site_releases.py"


def test_the_download_button_links_the_newest_release_by_tag(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "RELEASE_NOTES.md").write_text("## 2026.12.03\n\n- new\n\n## 2026.11.30\n\n- old\n")
    subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp_path, check=True, capture_output=True)
    latest = (tmp_path / "docs" / "_latest.md").read_text()
    assert "releases/download/v2026.12.03/Fichero-dev.dmg" in latest
    assert "releases/latest" not in latest
