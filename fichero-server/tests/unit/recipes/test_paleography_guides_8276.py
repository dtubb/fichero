"""The paleography guides are reviewed data: each one has the same 16 keys, 2-4 cited sources, a .md beside it, the
placeholders it uses listed, and says whether it is measured (#8276)."""

from __future__ import annotations

import re
from importlib import resources

import pytest
import yaml

GUIDES = resources.files("fichero_server.resources") / "paleography"
KEYS = [
    "id", "title", "scripts", "languages", "periods_and_styles", "direction_and_layout", "look_for", "keep_exactly",
    "may_expand", "abbreviations_ligatures_diacritics", "common_misreadings", "damage_gaps_uncertainty",
    "review_checklist", "placeholders", "sources", "measured",
]
#: Guides with no public ground-truth set under the gate's kraken-exp/gt/sets: they say so instead of a score.
NO_SET = {"generic", "inscriptions-and-undeciphered"}


def _names() -> list[str]:
    return sorted(p.name[: -len(".yaml")] for p in GUIDES.iterdir() if p.name.endswith(".yaml"))


def _guide(name: str) -> dict:
    return yaml.safe_load((GUIDES / f"{name}.yaml").read_text(encoding="utf-8"))


def test_there_is_a_guide_for_every_named_tradition_and_a_generic_one():
    assert set(_names()) >= {
        "latin", "old-english", "old-french-occitan", "spanish", "greek", "hebrew", "syriac", "arabic-script",
        "japanese", "classical-chinese", "indic-and-tibetan", "syllabics", "nahuatl", "inscriptions-and-undeciphered",
        "generic",
    }


@pytest.mark.parametrize("name", _names())
def test_a_guide_has_the_sixteen_keys_in_order_and_its_own_id(name):
    guide = _guide(name)
    assert list(guide) == KEYS
    assert guide["id"] == name


@pytest.mark.parametrize("name", _names())
def test_a_guide_cites_two_to_four_published_sources(name):
    sources = _guide(name)["sources"]
    assert 2 <= len(sources) <= 4
    for source in sources:
        assert source.get("author") and source.get("title"), source  # an online standard has no year


@pytest.mark.parametrize("name", _names())
def test_a_guide_has_a_readable_md_beside_it(name):
    assert (GUIDES / f"{name}.md").read_text(encoding="utf-8").startswith("# ")


@pytest.mark.parametrize("name", _names())
def test_a_guide_lists_every_placeholder_it_uses(name):
    guide = _guide(name)
    text = yaml.safe_dump({k: v for k, v in guide.items() if k != "placeholders"}, allow_unicode=True)
    assert set(re.findall(r"\{[a-z_]+\}", text)) <= set(guide["placeholders"])


@pytest.mark.parametrize("name", _names())
def test_a_guide_with_no_ground_truth_set_says_unmeasured(name):
    measured = _guide(name)["measured"]
    if name in NO_SET:
        assert measured == "unmeasured"
    else:
        # ponytail: null until a recorded-answer run against its gt set gives a CER baseline (spec: paleography.measured).
        assert measured is None
