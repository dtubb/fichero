"""The three tracks of the blind-hands manifest (#7356, `hands.bench.three-tracks-one-manifest`). Offline."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("blind_hands_manifest", REPO_ROOT / "scripts" / "blind_hands" / "manifest.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def _hand(hid, track="open_blind", **kw):
    h = {"id": hid, "script": "caroline", "period": "12th c.", "licence": "CC-BY-4.0", "may_leave_this_mac": True,
         "track": track, "pool": [f"{hid}-p1"], "held_out": [f"{hid}-p2"],
         "manuscripts": {f"{hid}-p1": f"{hid}-msA", f"{hid}-p2": f"{hid}-msB"}}
    if track == "public":
        h.update(benchmark="READ-2016", split="test", benchmark_test_pages=[f"{hid}-p2"])
    h.update(kw)
    return h


def _doc(*hands):
    return {"version": 1, "page_list_sha256": m.page_list_digest(list(hands)), "hands": list(hands)}


def test_a_hand_with_no_track_refuses():
    h = _hand("a")
    del h["track"]
    with pytest.raises(m.ManifestError, match="no track"):
        m.validate(_doc(h), require_tracks=True)


def test_a_hand_in_an_unknown_track_refuses():
    with pytest.raises(m.ManifestError, match="track"):
        m.validate(_doc(_hand("a", track="secret")), require_tracks=True)


def test_a_public_hand_names_its_benchmark_and_split():
    h = _hand("a", "public")
    del h["benchmark"]
    with pytest.raises(m.ManifestError, match="benchmark"):
        m.validate(_doc(h), require_tracks=True)


def test_a_public_hand_whose_held_out_pages_are_not_the_test_pages_refuses():
    h = _hand("a", "public", benchmark_test_pages=["other-page"])
    with pytest.raises(m.ManifestError, match="test pages"):
        m.validate(_doc(h), require_tracks=True)
    assert m.validate(_doc(_hand("a", "public")), require_tracks=True)


def test_a_private_hand_may_not_leave_the_mac():
    h = _hand("a", "private", licence="private")
    with pytest.raises(m.ManifestError, match="private"):
        m.validate(_doc(h), private=True, require_tracks=True)  # may_leave_this_mac is true
    h["may_leave_this_mac"] = False
    assert m.validate(_doc(h), private=True, require_tracks=True)


def test_the_private_track_is_not_allowed_in_the_committed_file():
    h = _hand("a", "private", may_leave_this_mac=False)
    with pytest.raises(m.ManifestError, match="private"):
        m.validate(_doc(h), require_tracks=True)


def _round_manifest(per_track=8, centuries=5, languages=6, scripts=3):
    hands, n = [], 0
    for track in ("public", "open_blind", "private"):
        for _ in range(per_track):
            n += 1
            hands.append(_hand(f"h{n}", track, may_leave_this_mac=track != "private",
                               licence="private" if track == "private" else "CC-BY-4.0",
                               century=10 + n % centuries, language=f"l{n % languages}", script=f"s{n % scripts}"))
    return _doc(*hands)


def test_a_claim_round_manifest_meets_the_counts():
    assert m.check_claim_round(_round_manifest()) == {"hands": {"public": 8, "open_blind": 8, "private": 8},
                                                      "centuries": 5, "languages": 6, "scripts": 3}


@pytest.mark.parametrize("kw,word", [({"per_track": 7}, "track"), ({"centuries": 4}, "centuries"),
                                     ({"languages": 5}, "languages"), ({"scripts": 2}, "scripts")])
def test_a_claim_round_manifest_that_is_short_says_which_count(kw, word):
    with pytest.raises(m.ManifestError, match=word):
        m.check_claim_round(_round_manifest(**kw))


def test_the_committed_manifest_loads_with_tracks_and_holds_no_private_hand():
    doc = m.load(require_tracks=True)
    assert {h["track"] for h in doc["hands"]} <= {"public", "open_blind"}
