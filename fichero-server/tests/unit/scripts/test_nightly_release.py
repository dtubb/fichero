"""scripts/nightly_release.py: the rules of scripts/nightly-release.sh (release.nightly.* in
docs/contributor_manual/specs/harness/release-and-versioning.md). No Apple, GitHub, tmutil or disk call is real here."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "nightly_release.py"
_SPEC = importlib.util.spec_from_file_location("nightly_release", _SCRIPT)
nr = importlib.util.module_from_spec(_SPEC)
sys.modules["nightly_release"] = nr
_SPEC.loader.exec_module(nr)

SHA = "a" * 40
OTHER = "b" * 40


# version guard
def test_a_version_not_newer_than_the_live_appcast_is_refused():
    assert nr.newer_problem("2026.11.30", ["2026.11.22", "2026.11.29"]) is None
    assert "not newer" in nr.newer_problem("2026.11.29", ["2026.11.22", "2026.11.29"])
    assert "not newer" in nr.newer_problem("2026.11.22.2", ["2026.11.29"])


def test_a_same_day_sub_number_is_newer_and_a_blind_feed_is_refused():
    assert nr.newer_problem("2026.11.29.2", ["2026.11.29"]) is None
    assert "no version" in nr.newer_problem("2026.11.30", [])


def test_appcast_versions_reads_the_short_version_strings():
    xml = "<item><sparkle:shortVersionString>2026.11.22</sparkle:shortVersionString></item>"
    assert nr.appcast_versions(xml) == ["2026.11.22"]


# existing-tag guard
def test_a_tag_on_another_commit_is_refused_and_the_candidates_own_tag_is_not():
    assert nr.tag_problem("2026.11.30", None, SHA) is None
    assert nr.tag_problem("2026.11.30", SHA, SHA) is None
    assert "exists on bbbbbbbbb" in nr.tag_problem("2026.11.30", OTHER, SHA)


def test_the_publish_guard_checks_the_tag_before_the_feed():
    assert "exists on" in nr.version_problem("2026.11.30", SHA, ["2026.11.22"], OTHER)
    assert nr.version_problem("2026.11.30", SHA, ["2026.11.22"], None) is None


# resume from stage
def test_a_run_resumes_at_the_first_stage_not_done(tmp_path):
    f = tmp_path / "state.json"
    st = nr.freeze(f, SHA, "2026.11.30")
    assert st["candidate"] == SHA and nr.next_stage(st) == "pause"
    for s in ("pause", "disk", "version", "verify"):
        nr.mark_done(st, s)
    nr.save(f, st)
    assert nr.next_stage(nr.load(f)) == "build", "the build failed on disk: nothing before it runs again"
    for s in nr.STAGES:
        nr.mark_done(st, s)
    assert nr.next_stage(st) is None


def test_an_unknown_stage_is_refused():
    with pytest.raises(ValueError):
        nr.mark_done({"done": []}, "deploy")


def test_the_build_resumes_with_skip_app_build_only_once_the_app_is_staged():
    assert "--skip-app-build" not in nr.build_args(False)
    assert nr.build_args(True)[-1] == "--skip-app-build"
    assert nr.build_args(False) == ["--dev", "--github", "--public", "--skip-testflight"]


# lanes
def test_only_lanes_with_open_work_that_are_not_paused_get_paused():
    lanes = [{"id": "a", "paused": False, "steps": [{"state": "queued"}]},
             {"id": "b", "paused": True, "steps": [{"state": "queued"}]},
             {"id": "c", "paused": False, "steps": [{"state": "landed"}]}]
    assert nr.lanes_to_pause(lanes) == ["a"]


# disk list
def _items(tmp_path):
    api = tmp_path / "w" / "wt-a" / "fichero-api-client" / ".build"
    pip = tmp_path / "pip"
    idx = tmp_path / "idx"
    for d in (api, pip, idx / "wt-live", idx / "wt-gone"):
        d.mkdir(parents=True)
        (d / "f").write_text("x")
    items = nr.free_list(api_client_roots=[api], jcm_indexes=idx, live_trees={"wt-live"}, pip_cache=pip, sparkle=None,
                         release_tree=tmp_path / "rel", app_staged=False)
    return items, api, pip, idx


def test_the_list_has_only_the_named_regenerable_things(tmp_path):
    items, api, pip, idx = _items(tmp_path)
    assert [i.path for i in items] == [None, api, idx / "wt-gone", pip], "no live worktree's index, no Intermediates before the app is staged"
    staged = nr.free_list(api_client_roots=[], jcm_indexes=None, live_trees=set(), pip_cache=pip, sparkle=None,
                          release_tree=tmp_path / "rel", app_staged=True)
    assert staged[-1].path == tmp_path / "rel" / "fichero" / "build" / "xcode" / "Build" / "Intermediates.noindex"


def test_free_removes_only_listed_paths_logging_each_with_its_size_and_stops_when_enough(tmp_path):
    items, api, pip, idx = _items(tmp_path)
    levels = iter([5.0, 5.0, 12.0, 12.0])
    removed, thinned, log = [], [], []
    ok, have = nr.free(items, 10, free_gb=lambda: next(levels), size=lambda p: 2.5, remove=removed.append,
                       thin=lambda: thinned.append(1), log=log.append)
    assert ok and have == 12.0
    assert thinned == [1] and removed == [api], "stopped as soon as enough was free"
    assert any("freeing SwiftPM cache wt-a (2.5 GB)" in line for line in log)


def test_not_enough_after_the_whole_list_says_how_much_is_missing(tmp_path):
    items, *_ = _items(tmp_path)
    ok, have = nr.free(items, 10, free_gb=lambda: 4.0, size=lambda p: 1.0, remove=lambda p: None, thin=lambda: None, log=lambda s: None)
    assert not ok and "6.0 GB are missing" in nr.disk_message(ok, have, 10)


@pytest.mark.parametrize("bad", ["venv-integration", ".venv", "owner/Library/Developer/Xcode/DerivedData", "x/venv-a/lib"])
def test_a_path_off_the_list_or_under_a_never_name_is_refused_before_anything_is_removed(tmp_path, bad):
    items, api, *_ = _items(tmp_path)
    rm = []
    forbidden = nr.Item("x", tmp_path / bad)
    with pytest.raises(ValueError, match="not on the free-list"):
        nr.free([items[1], forbidden], 99, free_gb=lambda: 1.0, size=lambda p: 0, remove=rm.append, thin=lambda: None,
                log=lambda s: None, allowed=[*items, forbidden])
    assert rm == [], "the refusal comes before the first removal"
    with pytest.raises(ValueError, match="not on the free-list"):
        nr.free([forbidden], 99, free_gb=lambda: 1.0, size=lambda p: 0, remove=rm.append, thin=lambda: None, log=lambda s: None, allowed=items)
    assert rm == []


def test_state_file_round_trips_json(tmp_path):
    f = tmp_path / "s" / "state.json"
    nr.freeze(f, SHA, "2026.11.30")
    assert json.loads(f.read_text())["version"] == "2026.11.30"
