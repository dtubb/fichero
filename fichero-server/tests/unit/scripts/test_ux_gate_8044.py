"""The UX gate wiring (#8044; spec: ui-testing-strategy `ui-testing.ux-gate`)."""

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
GATE = REPO / "scripts" / "ux_gate.sh"
RELEASE = (REPO / "scripts" / "release-all.sh").read_text()


def test_gate_refuses_any_user_but_fichero_ux():
    done = subprocess.run([str(GATE)], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    assert done.returncode == 2 and "fichero-ux" in done.stderr


def test_gate_is_red_on_a_failed_leg_a_new_crash_report_and_an_engine_restart():
    text = GATE.read_text()
    for needle in ("fail \"XCUITest leg", "ux_smoke.py failed", "new crash report", "engine restarted", "DiagnosticReports"):
        assert needle in text
    assert text.count("\nleg ") == 3 and "ux_smoke.py" in text


def test_gate_runs_the_crash_path_tests_in_the_embedded_plan_and_never_in_the_local_one():
    embedded = (REPO / "fichero" / "Tests" / "plans" / "fichero-embedded.xctestplan").read_text()
    local = (REPO / "fichero" / "Tests" / "plans" / "fichero-ui-general.xctestplan").read_text()
    assert '"CrashPathsUITests"' in embedded
    skipped = local.split("skippedTests")[1]
    assert '"CrashPathsUITests"' in skipped


def test_release_runs_the_gate_before_publish_and_publish_does_not_run_after_a_red_gate():
    gate_at = RELEASE.index('run_part "UX gate" ux_gate_part')
    publish_at = RELEASE.index("run_part Publish publish_part")
    assert gate_at < publish_at
    assert 'grep -q "^UX gate\tOK\t"' in RELEASE
    assert "not published: the UX gate is red" in RELEASE


SOFT = REPO / "scripts" / "ux_gate_soft.sh"


def _soft(cmd):
    env = {"PATH": "/usr/bin:/bin"}
    if cmd is not None:
        env["FICHERO_UX_GATE_CMD"] = cmd
    return subprocess.run([str(SOFT)], capture_output=True, text=True, env=env)


def test_soft_gate_unset_command_is_skipped_and_exits_zero():
    done = _soft(None)
    assert done.returncode == 0 and "UX gate: SKIPPED (no fichero-ux session)" in done.stdout


def test_soft_gate_exit_two_is_skipped(tmp_path):
    exit2 = tmp_path / "exit2.sh"
    exit2.write_text("#!/bin/sh\nexit 2\n")
    exit2.chmod(0o755)
    done = _soft(str(exit2))
    assert done.returncode == 0 and "UX gate: SKIPPED (no fichero-ux session)" in done.stdout


def test_soft_gate_exit_one_is_reported_and_the_release_continues():
    done = _soft("/usr/bin/false")
    assert done.returncode == 0 and "UX gate: RED (exit 1)" in done.stderr


def test_release_uses_the_soft_wrapper():
    assert "scripts/ux_gate_soft.sh" in RELEASE
