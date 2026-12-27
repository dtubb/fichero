"""#8514 merge 3: the reader-and-preview spec is one file holding exactly the behaviour ids and tag counts of the six files it replaced,
and `_moved.yaml` maps every old path to it. The id list was taken from the old files before they were deleted."""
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
_NEW = f"{_SPECS}/ui/reader-and-preview.md"
_OLD = [f"{_SPECS}/{n}.md" for n in (
    "ui/reader-view", "ui/preview-surface", "ui/preview-magnifier", "ui/reading-markup-annotations", "source/editable-reader",
    "ui/reader-overlay-frame-identity")]


def test_the_reader_and_preview_spec_holds_every_old_id_once_and_every_tag_count():
    want = json.loads((Path(__file__).parent / "spec_merge_ids" / "reader_and_preview.json").read_text())
    bullets = parse_bullets(_NEW, (_REPO / _NEW).read_text())
    ids = [b.behavior_id for b in bullets]
    assert sorted(ids) == want["ids"]
    assert len(set(ids)) == len(ids)
    assert dict(sorted(Counter(b.tag for b in bullets).items())) == want["tags"]


def test_every_old_path_is_gone_and_mapped_to_the_new_one_and_the_new_one_has_no_build_order():
    moved = yaml.safe_load((_REPO / _SPECS / "_moved.yaml").read_text())["paths"]
    for old in _OLD:
        assert not (_REPO / old).exists(), old
        assert moved[old] == _NEW
    text = (_REPO / _NEW).read_text()
    assert "> Milestone: " in text
    assert not [ln for ln in text.splitlines() if ln.startswith(("## Build order", "### Stage ", "#### Step "))]
