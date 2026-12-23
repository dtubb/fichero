"""The dates pass's note (volume years, page date) is context, never content (#8456)."""

from fichero_server.histdate import years_from_name
from fichero_server.workflows.tools.extract_svo_only import _SECTION_BY_KEY, ground_date_items
from fichero_server.workflows.tools.extractors import _build_section_prompt


def test_a_download_stamp_is_no_volume_year():
    assert years_from_name("drive-download-20261222T132325Z-1-001") == []
    assert years_from_name("scan_20261222132325") == []
    assert years_from_name("Libro 1764-1770") == [1764, 1765, 1766, 1767, 1768, 1769, 1770]
    assert years_from_name("NCM_Diary_19150108-19180628") == [1915, 1916, 1917, 1918]


def test_a_date_row_not_on_the_page_is_dropped():
    page = "Die 7 ianuarii anno 1764 quieuit frater."
    rows = [
        {"date": "7 ianuarii", "date_normalized": "1764-01-07", "verb": "quieuit", "object": "frater"},
        {"date": "2026", "date_normalized": "2026", "verb": "cubre", "object": "el volumen cubierto"},
        {"date": "2026-01-07", "date_normalized": "2026-01-07", "verb": "re quieuit", "object": "ab omni opere"},
    ]
    assert [r["date_normalized"] for r in ground_date_items(rows, page)] == ["1764-01-07"]


def test_a_yearless_heading_keeps_its_row_when_its_words_are_on_the_page():
    page = "7 ianuarii. Quieuit frater."
    rows = [{"date": "7 ianuarii", "date_normalized": "1764-01-07", "verb": "quieuit", "object": "frater"}]
    assert ground_date_items(rows, page) == rows


def test_a_page_without_a_date_gets_no_row_from_the_note():
    page = "Ab omni opere quieuit Deus."
    rows = [{"date": "2026", "date_normalized": "2026", "verb": "belongs to", "object": "a volume covering 2026"}]
    assert ground_date_items(rows, page) == []


def test_no_section_prompt_defaults_to_spanish():
    import fichero_server.workflows.tools.extractors as ex

    assert "Spanish" not in _build_section_prompt(_SECTION_BY_KEY["dates"], "the same language as the source document")
    src = open(ex.__file__).read()
    assert '_build_section_prompt(section, "Spanish")' not in src


def test_a_latin_page_resolves_to_its_language_never_spanish():
    from types import SimpleNamespace

    from fichero_server.llm.language_policy import LanguagePolicy, resolve_language

    policy = LanguagePolicy(mode="many", languages=("la", "it"))
    page = SimpleNamespace(language=None, metadata={})
    got = resolve_language(document=page, text="Die septima ianuarii quieuit frater", policy=policy, project_language="la")
    assert got.language == "la"


def test_a_folder_names_no_year_at_or_after_its_import():
    """histnorm.dates.volume-name-is-declared (#8482): a year the import wrote is not the volume's."""
    from datetime import datetime, timezone
    from types import SimpleNamespace

    from fichero_server.workflows.tools.date_extract import declared_years

    def folder(name):
        return SimpleNamespace(name=name, created_at=datetime(2026, 12, 22, tzinfo=timezone.utc))

    assert declared_years(folder("Export 2026-12-22")) == []
    assert declared_years(folder("Libro 1764-1770")) == list(range(1764, 1771))
    assert declared_years(folder("drive-download-20261222T132325Z-1-001")) == []
