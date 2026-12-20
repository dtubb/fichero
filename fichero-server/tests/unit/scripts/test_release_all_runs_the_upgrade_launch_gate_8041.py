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


def test_the_gate_only_runs_where_the_staged_engine_variable_is_assigned():
    """publish-release.sh runs `--skip-dmg --github`: no engine rebuild, so ENGINE_APP_STAGE is unset under `set -u`.
    The gate must not read it there (a publish-only run would abort with "unbound variable")."""
    text = (ROOT / "scripts" / "release-all.sh").read_text()
    gate_comment = text.index("# ── Upgrade-launch gate")
    guard = text[gate_comment:].split("\nif ", 1)[1].split("; then", 1)[0]
    assert guard == '[ "$SKIP_DMG" = false ]'
    assign = text.index('ENGINE_APP_STAGE="$ROOT_DIR/fichero-server/build')
    rebuild = text.index('if [ "$SKIP_DMG" = false ] || [ "$RUN_MAC_TESTFLIGHT" = true ]')
    assert rebuild < assign < gate_comment


def _gate_functions(tmp_path):
    text = (ROOT / "scripts" / "release-all.sh").read_text()
    body = text.split("# >>> gated-dmgs\n", 1)[1].split("# <<< gated-dmgs", 1)[0]
    rel = tmp_path / "releases"
    rel.mkdir()
    return rel, f'RELEASE_DIR="{rel}"; DMG_PATH="{rel}/Fichero.dmg"; DEV_DMG_PATH="{rel}/Fichero-dev.dmg"\n{body}\n'


def _run(script):
    import subprocess

    return subprocess.run(["bash", "-c", script], capture_output=True, text=True)


def test_a_publish_only_run_refuses_a_dmg_the_gate_did_not_record(tmp_path):
    rel, funcs = _gate_functions(tmp_path)
    (rel / "Fichero-dev.dmg").write_bytes(b"built by an older run")
    refused = _run(funcs + "dmgs_were_gated")  # no record at all
    assert refused.returncode == 1 and "no upgrade-launch gate record" in refused.stderr
    assert _run(funcs + "record_gated_dmgs; dmgs_were_gated").returncode == 0
    (rel / "Fichero-dev.dmg").write_bytes(b"rebuilt after the gate")
    stale = _run(funcs + "dmgs_were_gated")
    assert stale.returncode == 1 and "Fichero-dev.dmg was not built and gated" in stale.stderr


def test_the_gate_clears_the_record_and_publish_checks_it():
    text = (ROOT / "scripts" / "release-all.sh").read_text()
    gate = text.index("# ── Upgrade-launch gate")
    block = text[gate : text.index("# fail_part REASON")]
    assert block.index('rm -f "$GATED_DMGS"') < block.index("upgrade_launch_gate.py") < block.index("record_gated_dmgs\n")
    publish = text.index("publish_part() {")
    assert "dmgs_were_gated ||" in text[publish : publish + 200]


def test_mode_both_launches_the_replayable_and_the_poisoned_wal(monkeypatch):
    """engine.unreplayable-wal-is-set-aside: release-all.sh passes `--mode both` with no --wal, so both cases must run."""
    import sys

    sys.path.insert(0, str(ROOT / "fichero-server" / "scripts"))
    import upgrade_launch_gate as gate

    seen = []
    monkeypatch.setattr(gate, "launch_check", lambda engine, wal, budget=120: seen.append(wal) or [])
    monkeypatch.setattr(gate, "kill_check", lambda engine, budget=120: [])
    assert gate.main(["--engine", "src", "--mode", "both"]) == 0
    assert seen == ["replayable", "poisoned"]
    seen.clear()
    gate.main(["--engine", "src", "--mode", "launch"])
    assert seen == ["replayable"]
