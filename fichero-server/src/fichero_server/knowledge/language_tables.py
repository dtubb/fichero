"""A language table is a data file: its loader and the checks on each part of it (#6842).

spec: kg-paragraph-realisation (`kg.para.table-is-data`)
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path


def _fold(text: str) -> str:
    """Case- and accent-fold, the same normalization `svo_quality.py`/
    `spacy_svo.py` already use for closed-list matching in this codebase."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


_TABLE_STRINGS = ("and", "at")


_DATE_PATTERNS = ("day", "month", "year", "span", "about", "after", "before")


def _check_date_words(name: str, dates: object) -> None:
    """A table's `dates` is the seven level patterns, `inferred` (holding `{date}`), `undated` and twelve month names."""
    if not isinstance(dates, dict):
        raise ValueError(f"{name}: dates must be an object")
    for key in (*_DATE_PATTERNS, "inferred", "undated"):
        if not isinstance(dates.get(key), str) or not dates[key]:
            raise ValueError(f"{name}: dates.{key} must be a non-empty string")
    if "as_of" in dates and (not isinstance(dates["as_of"], str) or "{year}" not in dates["as_of"]):
        raise ValueError(f"{name}: dates.as_of must hold {{year}}")
    if "{date}" not in dates["inferred"]:
        raise ValueError(f"{name}: dates.inferred must hold {{date}}")
    if "before_year_one" in dates and (not isinstance(dates["before_year_one"], str) or "{year}" not in dates["before_year_one"]):
        raise ValueError(f"{name}: dates.before_year_one must hold {{year}}")
    months = dates.get("months")
    if not isinstance(months, list) or len(months) != 12 or not all(isinstance(m, str) and m for m in months):
        raise ValueError(f"{name}: dates.months must be twelve names")


_PLACE_WORDS = ("at", "document", "inferred", "relative")


def _check_place_words(name: str, places: object) -> None:
    """A table's `places` is four patterns, each holding `{place}`."""
    if not isinstance(places, dict):
        raise ValueError(f"{name}: places must be an object")
    for key in _PLACE_WORDS:
        if not isinstance(places.get(key), str) or "{place}" not in places[key]:
            raise ValueError(f"{name}: places.{key} must be a string holding {{place}}")


def _check_doubt_words(name: str, doubt: object) -> None:
    """A table's `doubt` is the hedge, the one-source words, `sources` holding `{count}`, twelve number words and
    the two attributions of a dispute."""
    if not isinstance(doubt, dict):
        raise ValueError(f"{name}: doubt must be an object")
    for key in ("hedge", "one_source", "sources", "according_one", "according_other", "according", "a_source"):
        if not isinstance(doubt.get(key), str) or not doubt[key]:
            raise ValueError(f"{name}: doubt.{key} must be a non-empty string")
    if doubt["according"].count("{source}") != 1:
        raise ValueError(f"{name}: doubt.according must hold {{source}} once")
    if "{count}" not in doubt["sources"]:
        raise ValueError(f"{name}: doubt.sources must hold {{count}}")
    if "times" in doubt and (not isinstance(doubt["times"], str) or "{count}" not in doubt["times"]):
        raise ValueError(f"{name}: doubt.times must hold {{count}}")
    numbers = doubt.get("numbers")
    if not isinstance(numbers, list) or len(numbers) != 12 or not all(isinstance(n, str) and n for n in numbers):
        raise ValueError(f"{name}: doubt.numbers must be twelve words")


_FRAME_GENDERS = ("any", "f", "m")


def _check_frames(name: str, frames: object) -> dict[str, dict]:
    """A table's `frames` maps a verb to `{"rest": bool, "forms": {"any"|"f"|"m": {"verb": words, "by": word}}}`;
    returned with the verbs folded."""
    if not isinstance(frames, dict):
        raise ValueError(f"{name}: frames must be an object")
    folded: dict[str, dict] = {}
    for verb, frame in frames.items():
        forms = frame.get("forms") if isinstance(frame, dict) else None
        if not isinstance(forms, dict) or not forms or not set(forms) <= set(_FRAME_GENDERS):
            raise ValueError(f"{name}: frames.{verb}.forms must have forms for any, f or m")
        if not isinstance(frame.get("rest", False), bool):
            raise ValueError(f"{name}: frames.{verb}.rest must be true or false")
        for key, form in forms.items():
            if not isinstance(form, dict) or not all(isinstance(form.get(k), str) and form[k] for k in ("verb", "by")):
                raise ValueError(f"{name}: frames.{verb}.forms.{key} must hold `verb` and `by` words")
        folded[_fold(verb)] = frame
    return folded


def frame_word(tables: dict[str, dict], language: str | None, group: str, key: str) -> str | None:
    """The frame word `group.key` ("doubt.times") of `language`'s table; a table that lacks it takes English's.
    A language with no table gets None: it borrows nothing (`kg.para.no-table-is-verbatim`)."""
    table = tables.get(language or "")
    if table is None:
        return None
    word = (table.get(group) or {}).get(key)
    return word if word is not None else (tables.get("en", {}).get(group) or {}).get(key)


def load_language_tables(directory: Path) -> dict[str, dict]:
    """Every `<language>.json` in `directory`, keyed by language; a file with a missing or mistyped
    key, or named for a language other than its own `language` field, raises ValueError."""
    tables: dict[str, dict] = {}
    for path in sorted(Path(directory).glob("*.json")):
        table = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(table, dict) or table.get("language") != path.stem:
            raise ValueError(f"{path.name}: `language` must be {path.stem!r}")
        if not all(isinstance(table.get(k), str) and table[k] for k in _TABLE_STRINGS):
            raise ValueError(f"{path.name}: {', '.join(_TABLE_STRINGS)} must be non-empty strings")
        prepositions = table.get("prepositions")
        if not isinstance(prepositions, list) or not all(isinstance(w, str) and w for w in prepositions):
            raise ValueError(f"{path.name}: prepositions must be a list of words")
        contractions = table.get("contractions")
        if not isinstance(contractions, dict) or not all(
            isinstance(k, str) and len(k.split()) == 2 and isinstance(v, str) and v for k, v in contractions.items()
        ):
            raise ValueError(f"{path.name}: contractions must map two words to one")
        if not isinstance(table.get("subject_may_drop", False), bool):
            raise ValueError(f"{path.name}: subject_may_drop must be true or false")
        if not isinstance(table.get("repeats_preposition", False), bool):
            raise ValueError(f"{path.name}: repeats_preposition must be true or false")
        articles = table.get("articles", {})
        if not isinstance(articles, dict) or not all(k in ("any", "f", "m") and isinstance(v, str) and v for k, v in articles.items()):
            raise ValueError(f"{path.name}: articles must map any, f or m to a word")
        dating = table.get("dating_verbs", [])
        if not isinstance(dating, list) or not all(isinstance(w, str) and w for w in dating):
            raise ValueError(f"{path.name}: dating_verbs must be a list of verbs")
        places = table.get("places")
        if places is not None:
            _check_place_words(path.name, places)
        dates = table.get("dates")
        if dates is not None:
            _check_date_words(path.name, dates)
        doubt = table.get("doubt")
        if doubt is not None:
            _check_doubt_words(path.name, doubt)
        frames = _check_frames(path.name, table["frames"]) if "frames" in table else {}
        tables[path.stem] = {
            **table,
            "frames": frames,
            "articles": articles,
            "dating_verbs": {_fold(v) for v in dating},
            "prepositions": {_fold(w) for w in prepositions},
            "contractions": {_fold(k): v for k, v in contractions.items()},
        }
    return tables
