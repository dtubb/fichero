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

G = {"Guards": "success", "Swift (tests)": "success"}


def c(sha, **over):
    return {"sha": sha, "checks": {**G, **over}}


def test_the_newest_green_head_is_picked():
    r = pick_mod.pick([c("c3", **{"Swift (tests)": "failure"}), c("c2"), c("c1")], last_released="c1")
    assert r == {"sha": "c2", "skip": ""}


def test_no_new_green_head_skips_and_says_why():
    r = pick_mod.pick([c("c3", Guards="failure"), c("c2")], last_released="c2")
    assert r["sha"] == "" and "no new green head" in r["skip"] and "c2" in r["skip"]


def test_no_green_head_at_all_names_the_red_checks():
    r = pick_mod.pick([c("c2", Guards="failure"), c("c1", **{"Swift (tests)": "cancelled"})], last_released="")
    assert r["sha"] == "" and "no green head" in r["skip"] and "Guards" in r["skip"]


def test_a_red_release_check_on_the_picked_head_skips():
    r = pick_mod.pick([c("c2", release="failure")], last_released="c1", release_check="release")
    assert r["sha"] == "" and "release check red" in r["skip"] and "release" in r["skip"]
    assert pick_mod.pick([c("c2", release="success")], last_released="c1", release_check="release")["sha"] == "c2"


def test_a_missing_required_check_is_not_green():
    assert pick_mod.pick([{"sha": "c1", "checks": {"Guards": "success"}}], last_released="")["sha"] == ""


def test_the_workflow_is_dispatch_only_a_dry_run_by_default_and_never_latest_or_testflight():
    wf = (ROOT / ".github/workflows/nightly-release.yml").read_text()
    assert re.search(r"^on:\s*\n\s+workflow_dispatch:", wf, re.M) and not re.search(r"^\s*schedule:", wf, re.M)
    assert re.search(r"dry_run:[\s\S]*?default: 'true'", wf)
    assert "runs-on: xcode-27" in wf and "release-all.sh --dev --skip-testflight" in wf
    assert "--public" not in re.sub(r"#.*", "", wf) and "make_latest" not in wf


def test_the_required_names_are_the_job_names_of_the_workflows_that_make_them():
    wf = ROOT / ".github/workflows"
    assert "name: Guards" in (wf / "guards.yml").read_text()
    assert "name: Swift (${{ inputs.mode || 'tests' }})" in (wf / "swift.yml").read_text()
    assert pick_mod.REQUIRED == ("Guards", "Swift (tests)")
