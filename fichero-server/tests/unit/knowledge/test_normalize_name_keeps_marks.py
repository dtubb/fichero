"""`normalize_name` keeps the marks that make one name another, and still folds Latin accents (#8184)."""
from __future__ import annotations

import pytest

from fichero_server.knowledge.dedupe import normalize_name

DISTINCT = [
    ("राम", "रिम"),            # Devanagari vowel signs
    ("कि", "की"),
    ("মানিক", "মনিক"),          # Bengali (an abugida)
    ("محمد", "مُحَمَّد"),        # Arabic vowel marks
    ("كتب", "كُتِب"),
    ("Nguyễn", "Nguyen"),      # Vietnamese tone and shape marks
    ("Trần Thị Bích", "Tran Thi Bich"),
]

SAME = [
    ("Quibdó", "Quibdo"),
    ("Jiménez", "Jimenez"),
    ("Gonçalez", "Goncalez"),
    ("Jorge\nCardenas", "Jorge Cardenas"),
    ("Laura C. Hall", "Laura C Hall"),
    ("Μαρία", "Μαριά"),
]


@pytest.mark.parametrize("a,b", DISTINCT)
def test_names_that_differ_by_a_script_mark_have_different_keys(a, b):
    assert normalize_name(a) != normalize_name(b)


@pytest.mark.parametrize("a,b", SAME)
def test_latin_accent_and_punctuation_variants_share_a_key(a, b):
    assert normalize_name(a) == normalize_name(b)


def test_a_name_in_an_abugida_is_not_split_at_its_vowel_signs():
    assert normalize_name("राम") == "राम"
