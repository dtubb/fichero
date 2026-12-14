"""`models.providers.about-and-link` (#6588; owner 2026-12-13: "explain MLX, Apple, spaCy, Kraken, Whisper ... with text about
them from their sites, with links"): every provider and runtime the window shows carries what it is, who makes it and
its own page, through the catalog route."""
from fichero_server.api.routes.ai.providers import get_catalog_provider, list_provider_catalog
from fichero_server.llm.provider_about import ABOUT


def test_every_catalog_entry_but_the_debug_mock_says_what_it_is_who_makes_it_and_links_its_page():
    items = list_provider_catalog().items
    shown = [i for i in items if i.type != "mock"]
    assert shown
    for item in shown:
        assert item.about and item.about.endswith("."), item.type
        assert item.made_by, item.type
        assert item.homepage_url and item.homepage_url.startswith("https://"), item.type
    assert {i.type for i in shown} <= set(ABOUT)


def test_the_runtimes_on_this_mac_are_explained():
    for kind in ("omlx", "apple", "spacy", "kraken", "whisper"):
        entry = get_catalog_provider(kind)
        assert entry.about and entry.homepage_url, kind
    assert get_catalog_provider("kraken").homepage_url == "https://kraken.re"


def test_the_words_say_nothing_technical():
    words = " ".join(a.about for a in ABOUT.values()).lower()
    for term in ("workflow", "node", "provider_type", "endpoint", "api key"):
        assert term not in words, term
