"""`languages.script-map` (#8431): for any language the engine returns its scripts, each script's Unicode ranges and
a display font, from standard data (Unicode Scripts.txt, CLDR languageData and likely subtags), through the real route."""
from __future__ import annotations

from fichero_server.recipes import names, script_map


def _codes(tag: str) -> list[str]:
    return [s["code"] for s in script_map.scripts_for_language(tag)]


def test_balinese_is_written_in_latin_and_balinese():
    assert {"Latn", "Bali"} <= set(_codes("ban"))
    assert _codes("ban")[0] == "Latn"  # the usual script first


def test_old_javanese_offers_balinese_and_javanese():
    assert {"Bali", "Java"} <= set(_codes("kaw"))


def test_japanese_is_the_composite_of_han_hiragana_katakana():
    (jpan,) = script_map.scripts_for_language("ja")
    assert jpan["code"] == "Jpan"
    ranges = [tuple(r) for r in jpan["ranges"]]
    for point in (ord("漢"), ord("あ"), ord("ア")):
        assert any(low <= point <= high for low, high in ranges)


def test_an_iso_639_3_code_and_a_script_tag_resolve():
    assert {"Latn", "Bali"} <= set(_codes("ban-Latn"))
    assert _codes("jav") == _codes("jv")


def test_every_script_in_unicode_has_a_range():
    for line in names.SCRIPTS_FILE.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            code, _n, _name, _fr, pva, unicode_version, _date = line.split(";")
            if pva and unicode_version and code not in ("Zzzz", "Zsym", "Zsye"):
                assert script_map.ranges_of(code), code


def test_a_scripts_font_is_the_engines_script_facts_answer():
    from fichero_server.recipes.derived import script_facts

    for tag in ("ban", "kaw", "ja", "ar", "sr"):
        for entry in script_map.scripts_for_language(tag):
            assert entry["font"] == script_facts(entry["code"])["font"], (tag, entry["code"])
            assert "fallback_font" not in entry
    latn = next(s for s in script_map.scripts_for_language("ban") if s["code"] == "Latn")
    assert latn["font"] is None, "the system font draws Latin; the map does not name a Noto family"


def test_an_unknown_language_has_no_scripts():
    assert script_map.scripts_for_language("zzzzz") == []


def test_the_route_returns_the_map(client):
    r = client.get("/api/recipes/languages/kaw/scripts")
    assert r.status_code == 200, r.text
    body = r.json()
    assert {s["code"] for s in body["scripts"]} >= {"Bali", "Java"}
    bali = next(s for s in body["scripts"] if s["code"] == "Bali")
    assert [0x1B00, 0x1B4C] in bali["ranges"] and bali["font"] is None and "fallback_font" not in bali and bali["name"] == "Balinese"
    assert client.get("/api/recipes/languages/zzzzz/scripts").json()["scripts"] == []
    assert client.get("/api/recipes/languages/" + "a" * 36 + "/scripts").status_code == 422
    assert client.get("/api/recipes/languages/ban_x/scripts").status_code == 422
