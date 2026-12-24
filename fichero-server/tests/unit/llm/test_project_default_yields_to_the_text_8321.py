"""The project default is the weakest value (#8321): a page whose letters are in another script than the
project's is that script and its direction, detected from the text, and the project's Arabic does not reach it.
"""

from types import SimpleNamespace as Holder

from fichero_server.llm.language_policy import resolve_direction, resolve_script

LATIN = "Ecclesia sancta et populus"
ARMENIAN = "Մարդիկ ազատ են"
ARABIC = "كتاب العلم"


def arabic_project() -> Holder:
    """The project's three facts as Set Up states them (`ProjectFacts` holder)."""
    meta = {"source": "user", "status": "known"}
    return Holder(
        language="Arabic",
        language_meta=meta,
        script="Arab",
        script_meta=meta,
        direction="rtl",
        direction_meta=meta,
    )


def test_latin_text_is_latin_not_the_projects_arabic():
    resolved = resolve_script(project=arabic_project(), text=LATIN)
    assert resolved.language == "Latn"
    assert resolved.source == "detected"


def test_armenian_text_is_armenian_not_the_projects_arabic():
    assert resolve_script(project=arabic_project(), text=ARMENIAN).language == "Armn"


def test_latin_text_is_left_to_right_not_the_projects_rtl():
    resolved = resolve_direction(project=arabic_project(), text=LATIN)
    assert resolved.language == "ltr"


def test_arabic_text_still_takes_the_projects_arabic():
    project = arabic_project()
    assert resolve_script(project=project, text=ARABIC).language == "Arab"
    assert resolve_direction(project=project, text=ARABIC).language == "rtl"


def test_a_page_statement_beats_the_text_and_the_project():
    page = Holder(script="Latn", script_meta={"source": "metadata", "status": "known"})
    assert (
        resolve_script(document=page, project=arabic_project(), text=ARABIC).language
        == "Latn"
    )
