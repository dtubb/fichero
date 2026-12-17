"""#8041/#8049: release-all.sh runs the upgrade-launch gate on the staged engine before anything is published."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def test_the_gate_runs_on_the_staged_engine_before_the_publish_step():
    text = (ROOT / "scripts" / "release-all.sh").read_text()
    gate = text.index("fichero-server/scripts/upgrade_launch_gate.py")
    publish = text.index('"$ROOT_DIR/scripts/create-github-release.sh"')
    assert gate < publish
    assert '--engine "$ENGINE_APP_STAGE" --mode both' in text
    assert "exit 1" in text[gate : gate + 400]


def test_the_daily_checks_run_both_gate_tests():
    daily = (ROOT / "harness.toml").read_text()
    for name in ("test_upgrade_launch_gate_8041.py", "test_upgrade_launch_gate_8049.py"):
        assert name in daily
