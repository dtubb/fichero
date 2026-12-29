"""#8514 merge 4: the read-any-hand spec holds exactly the behaviour ids and tag counts of `read-any-hand` and `readers`, once each,
and `_moved.yaml` maps the deleted `readers` path to it. The id list was taken from the two old files before the merge."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import yaml

_REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO / "fichero-builder"))
from fichero_builder.issue_reconcile import parse_bullets  # noqa: E402

_SPECS = "docs/contributor_manual/" + "specs"  # joined: a literal spec path here would read as a spec citation
_NEW = f"{_SPECS}/source/read-any-hand.md"
_OLD = f"{_SPECS}/source/readers.md"


def test_the_read_any_hand_spec_holds_every_old_id_once_and_every_tag_count():
    want = json.loads((Path(__file__).parent / "spec_merge_ids" / "read_any_hand.json").read_text())
    bullets = parse_bullets(_NEW, (_REPO / _NEW).read_text())
    ids = [b.behavior_id for b in bullets]
    assert sorted(ids) == want["ids"]
    assert len(set(ids)) == len(ids)
    assert dict(sorted(Counter(b.tag for b in bullets).items())) == want["tags"]


def test_readers_is_gone_and_mapped_and_the_new_spec_says_readers_are_models_and_has_no_build_order():
    moved = yaml.safe_load((_REPO / _SPECS / "_moved.yaml").read_text())["paths"]
    assert not (_REPO / _OLD).exists()
    assert moved[_OLD] == _NEW
    text = (_REPO / _NEW).read_text()
    assert "> Milestone: read-any-hand" in text
    assert "means models" in text
    assert not [ln for ln in text.splitlines() if ln.startswith(("## Build order", "### Stage ", "#### Step "))]
