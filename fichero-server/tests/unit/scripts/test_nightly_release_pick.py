"""#9185: the nightly release picks the last green integration head and skips, with a reason, when there is none."""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("nightly_release_pick", ROOT / "scripts" / "nightly_release_pick.py")
pick_mod = importlib.util.module_from_spec(_spec)
sys.modules["nightly_release_pick"] = pick_mod
_spec.loader.exec_module(pick_mod)

G = {"train-gate": "success"}


def c(sha, **over):
    return {"sha": sha, "checks": {**G, **over}}


def test_the_newest_green_head_is_picked():
    r = pick_mod.pick([c("c3", **{"train-gate": "failure"}), c("c2"), c("c1")], last_released="c1")
    assert r == {"sha": "c2", "skip": ""}


def test_no_new_green_head_skips_and_says_why():
    r = pick_mod.pick([c("c3", **{"train-gate": "failure"}), c("c2")], last_released="c2")
    assert r["sha"] == "" and "no new green head" in r["skip"] and "c2" in r["skip"]


def test_no_green_head_at_all_names_the_red_checks():
    r = pick_mod.pick([c("c2", **{"train-gate": "failure"}), c("c1", **{"train-gate": "cancelled"})], last_released="")
    assert r["sha"] == "" and "no green head" in r["skip"] and "train-gate" in r["skip"]


def test_a_red_release_check_on_the_picked_head_skips():
    r = pick_mod.pick([c("c2", release="failure")], last_released="c1", release_check="release")
    assert r["sha"] == "" and "release check red" in r["skip"] and "release" in r["skip"]
    assert pick_mod.pick([c("c2", release="success")], last_released="c1", release_check="release")["sha"] == "c2"


def test_a_missing_required_check_is_not_green():
    assert pick_mod.pick([{"sha": "c1", "checks": {"Guards": "success"}}], last_released="")["sha"] == ""


def test_the_workflow_is_scheduled_nightly_a_dry_run_by_default_when_dispatched_and_never_latest_or_testflight():
    # #9256 (manager ruling 2026-12-30): the schedule is on, the owner's launchd job cannot read the dev volume; a dispatch is still a dry run by default
    wf = (ROOT / ".github/workflows/nightly-release.yml").read_text()
    assert re.search(r"^on:\s*\n\s+schedule:\s*\n\s+- cron: '0 7 \* \* \*'\s*\n\s+workflow_dispatch:", wf, re.M)
    assert re.search(r"dry_run:[\s\S]*?default: 'true'", wf)
    # a scheduled run has no inputs: it must read as a dry run, so it publishes nothing until the signing secrets land (#9256)
    assert "DRY: ${{ inputs.dry_run || 'true' }}" in wf and "(inputs.dry_run || 'true') != 'true'" in wf
    assert "runs-on: xcode-27" in wf and "release-all.sh --dev --skip-testflight" in wf
    assert "--public" not in re.sub(r"#.*", "", wf) and "make_latest" not in wf


def test_the_required_check_is_the_one_job_that_lands_on_a_train_candidate():
    wf = ROOT / ".github/workflows"
    t = (wf / "tests.yml").read_text()
    assert "branches: ['lane-*', 'train/**']" in t and "train-gate:\n    name: train-gate" in t
    assert pick_mod.REQUIRED == ("train-gate",)
    # guards.yml and swift.yml are dispatch-run: their check-runs do not sit on integration commits, so they must not be required
    assert "Guards" not in pick_mod.REQUIRED and "Swift (tests)" not in pick_mod.REQUIRED


def test_a_head_with_only_dispatched_checks_is_not_picked():
    # the shape of an integration commit that carries Guards/Swift from a dispatch but no train-gate
    assert pick_mod.pick([{"sha": "c1", "checks": {"Guards": "success", "Swift (tests)": "success"}}], last_released="")["sha"] == ""


def test_the_workflow_skips_drafts_when_it_reads_the_last_release():
    assert "gh release list --exclude-drafts" in (ROOT / ".github/workflows/nightly-release.yml").read_text()


def test_the_workflow_fetches_the_release_check_too_so_a_named_check_can_be_green():
    wf = (ROOT / ".github/workflows/nightly-release.yml").read_text()
    assert "for n in train-gate ${RC:+\"$RC\"}" in wf and "check_name=train-gate&" not in wf
    # the shape that loop builds for a head carrying both checks: the named check is read, not missing
    head = {"sha": "c2", "checks": {"train-gate": "success", "release": "success"}}
    assert pick_mod.pick([head], last_released="c1", release_check="release")["sha"] == "c2"


def test_the_ios_testflight_job_runs_in_the_protected_environment_for_the_owner_and_never_from_a_pull_request():
    # #9261: the iOS upload is its own job on the hosted Mac, internal TestFlight only, with the App Store Connect key from environment secrets
    wf = (ROOT / ".github/workflows/nightly-release.yml").read_text()
    job = wf.split("\n  ios-testflight:\n", 1)[1]
    assert "needs: pick" in job and "runs-on: xcode-27" in job
    assert "environment: nightly-release" in job
    assert "github.actor == github.repository_owner" in job and "inputs.dry_run != 'true'" in job
    # #9256: the schedule is on, and a scheduled run's actor can be the owner; only a dispatch may upload
    assert "github.event_name == 'workflow_dispatch'" in job.split("runs-on:", 1)[0]
    assert "scripts/release-all.sh --dev --ios-only --skip-dmg" in job and "--public" not in job
    for secret in ("APP_STORE_CONNECT_KEY_P8", "APP_STORE_CONNECT_KEY_ID", "APP_STORE_CONNECT_ISSUER_ID"):
        assert f"secrets.{secret}" in job
    # the key file is written under the runner's temp dir and removed even when the build fails
    assert "RUNNER_TEMP" in job and re.search(r"if: always\(\)[\s\S]*rm -f", job)
    assert not re.search(r"^\s*(pull_request|pull_request_target):", wf, re.M)
