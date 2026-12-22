"""`recipes-run.scoped.*` (#8323): a project holds a recipe per language/script, each page gets the one whose rule matches it."""

from __future__ import annotations

import pytest

from fichero_server.recipes import scoped
from fichero_server.recipes.scoped import PageFacts

SPANISH = {"id": "es", "name": "Spanish", "scope": {"language": "Spanish", "script": "Latn"}, "recipe": {"steps": []}}
LATIN = {"id": "la", "name": "Latin", "scope": {"language": "Latin", "script": "Latn"}, "recipe": {"steps": []}}
CHINESE = {"id": "zh", "name": "Chinese folder", "scope": {"script": "Hant", "folder_id": "f-zh"}, "recipe": {"steps": []}}
LATIN_SCRIPT = {"id": "latn", "name": "Any Latin script", "scope": {"script": "Latn"}, "recipe": {"steps": []}}

MIXED = [PageFacts("p1", "Spanish", "Latn"), PageFacts("p2", "Latin", "Latn"), PageFacts("p3", "Spanish", "Latn"),
         PageFacts("p4", "Chinese", "Hant", folders=("f-zh",)), PageFacts("p5", "Greek", "Grek"), PageFacts("p6", None, None)]


def test_a_mixed_folder_splits_by_language_and_script():
    got = scoped.assign(MIXED, [SPANISH, LATIN, CHINESE])
    assert got.by_recipe == {"es": ["p1", "p3"], "la": ["p2"], "zh": ["p4"]}
    assert got.unmatched == ["p5", "p6"]


def test_a_page_set_by_hand_keeps_its_recipe_whatever_its_language():
    got = scoped.assign(MIXED, [SPANISH, LATIN], pins={"p1": "la", "p5": "es"})
    assert got.by_recipe["la"] == ["p1", "p2"] and got.by_recipe["es"] == ["p3", "p5"]
    assert got.why["p1"] == "Latin: set by hand"


def test_a_pin_to_a_recipe_the_project_does_not_have_is_refused():
    with pytest.raises(ValueError, match="does not have"):
        scoped.assign(MIXED, [SPANISH], pins={"p1": "nope"})


def test_an_unmatched_language_uses_the_default_and_is_listed_as_having_no_recipe():
    got = scoped.assign([PageFacts("p5", "Greek", "Grek"), PageFacts("p6")], [SPANISH, LATIN])
    assert got.by_recipe == {} and got.unmatched == ["p5", "p6"]
    assert got.why["p5"] == "no recipe for this language (Greek)"
    assert "not determined" in got.why["p6"]


def test_the_most_specific_rule_wins_and_the_earlier_of_two_equals():
    got = scoped.assign([PageFacts("p1", "Latin", "Latn")], [LATIN_SCRIPT, LATIN])
    assert got.by_recipe == {"la": ["p1"]}  # language + script beats script alone, whatever the order
    twin = {**SPANISH, "id": "es2"}
    assert scoped.assign([PageFacts("p1", "Spanish", "Latn")], [SPANISH, twin]).by_recipe == {"es": ["p1"]}


def test_a_folder_rule_is_the_most_specific():
    page = PageFacts("p4", "Chinese", "Hant", folders=("f-root", "f-zh"))
    assert scoped.assign([page], [LATIN_SCRIPT, CHINESE, {**CHINESE, "id": "zh-any", "scope": {"script": "Hant"}}]).by_recipe == {"zh": ["p4"]}


def test_matching_ignores_case_and_a_rule_naming_a_hand_needs_that_hand():
    hand = {"id": "sec", "name": "Secretary", "scope": {"language": "spanish", "hand": "secretary"}, "recipe": {"steps": []}}
    pages = [PageFacts("a", "Spanish", "Latn", hand="Secretary"), PageFacts("b", "Spanish", "Latn")]
    got = scoped.assign(pages, [SPANISH, hand])
    assert got.by_recipe == {"sec": ["a"], "es": ["b"]}


def test_the_plan_says_how_many_pages_go_where_and_what_it_costs_before_it_starts():
    plan = scoped.plan_split(MIXED, [SPANISH, LATIN, CHINESE], cost_of=lambda e, ids: round(0.5 * len(ids), 2))
    assert [(r["recipe_id"], r["pages"], r["cost_usd"]) for r in plan["recipes"]] == [("es", 2, 1.0), ("la", 1, 0.5), ("zh", 1, 0.5)]
    assert plan["no_recipe"]["pages"] == 2 and plan["no_recipe"]["words"] == "no recipe for this language"
    assert plan["words"] == ("6 pages: 2 to Spanish, 1 to Latin, 1 to Chinese folder, "
                             "2 to the project's own recipe (no recipe for this language)")


def test_a_recipe_with_no_pages_has_no_cost():
    plan = scoped.plan_split([PageFacts("p1", "Spanish", "Latn")], [SPANISH, LATIN], cost_of=lambda e, ids: 1.0)
    assert [r["cost_usd"] for r in plan["recipes"]] == [1.0, None]


def test_every_run_of_a_recipe_carries_its_pages_and_which_recipe_and_reader_made_the_line():
    runs = scoped.stamp_runs([{"steps": ["read"], "model": "mcmus"}], SPANISH, ["p1", "p3"])
    assert runs[0]["page_ids"] == ["p1", "p3"]
    assert runs[0]["origin"] == {"recipe_id": "es", "recipe": "Spanish", "reader": "mcmus"}
    assert scoped.stamp_runs([{"steps": ["read"]}], None, ["p5"])[0]["origin"] == {"recipe_id": None, "recipe": None, "reader": None}


@pytest.mark.parametrize("bad, why", [
    ([{"id": "x", "scope": {}, "recipe": {}}], "names a language"),
    ([{"id": "x", "scope": {"language": "Latin", "colour": "red"}, "recipe": {}}], "cannot name colour"),
    ([{"id": "x", "scope": {"language": "L"}, "recipe": {}}, {"id": "x", "scope": {"language": "M"}, "recipe": {}}], "two scoped"),
    ("nope", "a list"),
])
def test_a_scope_that_names_nothing_or_something_unknown_is_refused(bad, why):
    with pytest.raises(ValueError, match=why):
        scoped.check_entries(bad)


def test_the_recipes_and_pins_are_saved_with_the_project_and_read_back(tmp_path):
    scoped.write(tmp_path, [SPANISH, LATIN], {"p1": "la"})
    assert scoped.read(tmp_path) == {"recipes": [SPANISH, LATIN], "pins": {"p1": "la"}}
    assert scoped.read(tmp_path / "other") == {"recipes": [], "pins": {}}
    with pytest.raises(ValueError, match="does not have"):
        scoped.write(tmp_path, [SPANISH], {"p1": "la"})


def test_a_recipe_that_carries_code_or_a_key_is_refused_whatever_its_scope(tmp_path):
    with pytest.raises(ValueError, match="never code or credentials"):
        scoped.write(tmp_path, [{**SPANISH, "recipe": {"steps": [{"api_key": "x"}]}}])
    assert not (tmp_path / "recipe" / scoped.FILE).exists()


def test_a_start_splits_its_runs_by_recipe_and_each_run_keeps_its_own_pages():
    own = [{"steps": ["read"], "card": "workflow", "model": "own-reader"}]
    pages = [PageFacts("p1", "Spanish", "Latn"), PageFacts("p2", "Latin", "Latn"), PageFacts("p5", "Greek", "Grek")]
    es = {**SPANISH, "recipe": {"id": "es-recipe"}}
    runs = scoped.split_runs(own, pages, [es], {}, lambda recipe: [{"steps": ["read"], "card": "workflow", "model": recipe["id"]}])
    assert [(r["origin"]["recipe_id"], r["page_ids"]) for r in runs] == [(None, ["p2", "p5"]), ("es", ["p1"])]
    assert runs[1]["origin"]["reader"] == "es-recipe"
    assert scoped.split_runs(own, pages, [], {}, None) is own


def test_a_run_with_page_ids_keeps_only_those_pages():
    from fichero_server.recipes import runner

    card = {"page_ids": ["p1", "p3"]}
    assert runner._in_the_cards_folders(None, card, ["p1", "p2", "p3"], {}) == ["p1", "p3"]
    assert runner._in_the_cards_folders(None, {"page_ids": []}, ["p1"], {}) == []


def test_a_recipe_is_made_from_a_comparisons_winner_for_a_language():
    from fichero_server.recipes.assemble import Card
    from fichero_server.recipes.bakeoff import BakeoffRefused

    card = Card(id="vl", pin={"hf": "some/vl"}, jobs=frozenset({"read-a-line"}), scripts=None, languages=None,
                material=frozenset({"handwriting"}), runs_on="this-mac", note="Some VL")
    row = {"card": "vl", "granularity": None, "measured": True, "cer": 0.05, "policy": "median", "pages_read": 3,
           "pages_total": 3, "rank": 1, "why": None}
    table = {"id": "bk1", "step": "read-a-line", "lines": 88, "rows": [row]}
    base = {"steps": [{"id": "read", "job": "read-a-line"}]}
    entry = scoped.from_winner(base, table, card, entry_id="la", scope={"language": "Latin", "script": "Latn"},
                               name="Latin", now="2026-12-22")
    assert entry["scope"] == {"language": "Latin", "script": "Latn"} and entry["name"] == "Latin"
    assert entry["recipe"]["steps"][0]["model"] == {"hf": "some/vl"}
    assert entry["recipe"]["overrides"][0]["from_bakeoff"] == "bk1"
    assert base == {"steps": [{"id": "read", "job": "read-a-line"}]}  # the project's own recipe is left as it was
    with pytest.raises(ValueError, match="names a language"):
        scoped.from_winner(base, table, card, entry_id="x", scope={}, now="2026-12-22")
    with pytest.raises(BakeoffRefused):
        scoped.from_winner(base, {**table, "rows": [{**row, "measured": False, "why": "not read"}]}, card,
                           entry_id="x", scope={"language": "Latin"}, now="2026-12-22")
