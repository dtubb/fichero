"""The field's baselines on the same pages (#7357, `hands.claim.baselines-run-on-the-same-pages`). Offline."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]


def _load(name):
    spec = importlib.util.spec_from_file_location(f"blind_hands_{name}", REPO_ROOT / "scripts" / "blind_hands" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


b = _load("baselines")


def _hand(track="open_blind", licence="CC-BY-4.0", leave=True):
    return {"id": "h", "track": track, "licence": licence, "may_leave_this_mac": leave, "held_out": ["p1", "p2"]}


BASES = [{"kind": "specialist", "model": "kraken-x", "prompt": ""},
         {"kind": "open_vlm", "model": "qwen-vl", "prompt": "read"},
         {"kind": "cloud", "model": "anthropic/best", "prompt": "read the page"}]


def test_a_cloud_baseline_on_a_private_hand_makes_no_request_and_says_not_run():
    seen = []
    rows = b.run_hand(_hand("private", "private", False), BASES, lambda v, pages: seen.append(v["kind"]) or ["t"])
    cloud = [r for r in rows if r["kind"] == "cloud"]
    assert len(cloud) == 2 and all(r["status"] == "not run: the pages do not leave this Mac" for r in cloud)
    assert "cloud" not in seen and seen == ["specialist", "open_vlm"]


def test_two_baselines_on_one_hand_score_the_same_page_list():
    asked = []
    rows = b.run_hand(_hand(), BASES, lambda v, pages: asked.append(tuple(pages)) or ["t"])
    assert len(set(asked)) == 1 and asked[0] == ("p1", "p2")
    assert all(r["pages"] == ["p1", "p2"] for r in rows)


def test_a_cloud_baseline_is_asked_without_and_with_examples_and_each_row_names_its_prompt():
    rows = b.run_hand(_hand(), BASES, lambda v, pages: ["t"])
    cloud = [r for r in rows if r["kind"] == "cloud"]
    assert [r["examples"] for r in cloud] == [False, True]
    assert all(len(r["prompt_sha256"]) == 64 and r["model"] and r["could_have_seen"] == "open_blind" for r in rows)


def test_a_non_commercial_hand_is_not_sent_to_the_cloud():
    rows = b.run_hand(_hand(licence="CC-BY-NC-4.0", leave=False), BASES, lambda v, pages: ["t"])
    assert {r["status"] for r in rows if r["kind"] == "cloud"} == {b.NOT_RUN}
