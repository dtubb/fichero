"""`designer.filter.coverage-band` (#4948, Step 4.1): every card carries a coverage band per project language and script,
and says where it came from: Loove for a language or vision-language model, the character set for a Kraken or Tesseract
reader, else the heuristic ("unknown"). A model that cannot write the script is refused; the band is a rank slot, never a
refusal by itself; a measurement on the project's pages outranks it. Lookups are injected: no network."""
from __future__ import annotations

from dataclasses import replace

from fichero_server.recipes.assemble import Answers, Card, _choose, _refusal
from fichero_server.recipes.coverage_band import band_of, with_coverage

CYRILLIC = Answers(purposes=("transcribe",), languages=frozenset({"ru"}), scripts=frozenset({"Cyrl"}),
                   materials=("print",), material="print", cloud_allowed=True)
VLM = Card(id="vlm", pin={"hf": "org/vlm"}, jobs=frozenset({"read-a-page"}), scripts=None, languages=None,
           material=frozenset({"print"}), runs_on="this-mac")
KRAKEN = Card(id="kraken", pin={"kraken": "x"}, jobs=frozenset({"read-a-line"}), scripts=frozenset({"Cyrl"}),
              languages=None, material=frozenset({"print"}), charset=frozenset("абвгдеёжзийклмнопрстуфхцчшщъыьэюя"))


def _loove(score):
    return lambda provider, model, language: score


def test_loove_score_makes_the_band_for_a_model_with_a_tokenizer_and_says_so():
    for score, band in ((0.97, "covered"), (0.80, "covered"), (0.55, "unknown"), (0.2, "poor")):
        b = band_of(VLM, CYRILLIC, loove=_loove(score))
        assert (b.band, b.source) == (band, "loove")
    assert "Loove" in band_of(VLM, CYRILLIC, loove=_loove(0.97)).words


def test_no_tokenizer_is_unknown_by_the_heuristic_never_a_guess():
    b = band_of(VLM, CYRILLIC, loove=_loove(None))
    assert (b.band, b.source) == ("unknown", "heuristic")


def test_a_kraken_codec_is_judged_on_its_characters_against_the_inventory():
    inventory = frozenset("абв")
    assert band_of(KRAKEN, CYRILLIC, inventory=inventory).band == "covered"
    b = band_of(KRAKEN, CYRILLIC, inventory=frozenset("абв") | {"ѣ", "ѳ", "ѵ"})
    assert (b.band, b.source) == ("poor", "character-set")
    assert "3" in b.words


def test_without_an_inventory_the_script_exemplars_are_the_data():
    assert band_of(KRAKEN, CYRILLIC).band == "covered"
    latin_only = replace(KRAKEN, charset=frozenset("abc"))
    assert band_of(latin_only, CYRILLIC).band == "poor"


def test_a_codec_that_writes_none_of_the_script_is_refused_before_any_call():
    latin_only = replace(KRAKEN, charset=frozenset("abc"))
    refused = _refusal("read-a-line", with_coverage([latin_only], CYRILLIC)[0], CYRILLIC, "print")
    assert refused is not None and refused[0] == "cannot-write-characters"
    assert _refusal("read-a-line", KRAKEN, CYRILLIC, "print") is None  # poor or covered is never a refusal


def test_band_ranks_candidates_and_a_measurement_outranks_it():
    good = replace(VLM, id="good", coverage="covered", coverage_source="loove")
    unknown = replace(VLM, id="a-unknown")
    poor = replace(VLM, id="a-poor", coverage="poor", coverage_source="loove")
    pick = lambda *cards: _choose("read-a-page", list(cards), CYRILLIC).card.id  # noqa: E731
    assert pick(poor, unknown, good) == "good"
    assert pick(poor, unknown) == "a-unknown"
    measured = replace(poor, cer_measured_here=0.05)
    assert pick(good, measured) == "a-poor"


def test_with_coverage_sets_every_card_from_the_injected_lookup():
    cards = with_coverage([VLM, KRAKEN], CYRILLIC, loove=_loove(0.95))
    assert {c.id: (c.coverage, c.coverage_source) for c in cards} == {
        "vlm": ("covered", "loove"), "kraken": ("covered", "character-set")}


def test_the_candidates_route_serves_each_cards_band_and_source(client, monkeypatch, tmp_path):
    from fichero_server.recipes import coverage_band, discovery
    from tests.unit.recipes.test_recipe_execution_to_spec import engine  # noqa: F401

    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))
    monkeypatch.setattr(discovery, "_harvest", lambda: {})
    monkeypatch.setattr(coverage_band, "cached_loove", lambda provider, model, language: "excellent")
    card = Card(id="mlx:hf/acme/hands@main", pin={"hf": "acme/hands", "revision": "main"}, jobs=discovery.READER_JOBS,
                languages=frozenset({"ru"}), scripts=None, material=frozenset({"print"}), source="hugging-face",
                note="acme/hands", size_gb=2.0)
    discovery.keep_hub([card], frozenset({"ru"}))
    r = client.get("/api/recipes/candidates", params={"scripts": "Cyrl", "languages": "ru", "material": "print"})
    assert r.status_code == 200, r.text
    item = next(c for c in r.json()["items"] if c["pin"].get("hf") == "acme/hands")
    assert (item["coverage"], item["coverage_source"]) == ("covered", "loove")
    assert "Loove" in item["coverage_words"]
