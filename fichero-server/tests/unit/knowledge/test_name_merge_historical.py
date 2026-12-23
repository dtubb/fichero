"""Variant spellings of a historical Spanish name share one key (#8183)."""
from __future__ import annotations

import pytest

from fichero_server.knowledge.dedupe import spelling_key

SAME = [
    ("Yo Pedro Mosquera", "Pedro Mosquera"),
    ("Dn Pedro Mosquera", "Pedro Mosquera"),
    ("Don Pedro Mosquera", "Dn Pedro Mosquera"),
    ("Jphe Mosquera", "Joseph Mosquera"),
    ("Jph Mosquera", "Josef Mosquera"),
    ("Pedro Mosquera1724", "Pedro Mosquera"),
    ("1726Pedro Mosquera", "Pedro Mosquera"),
    ("Yo Dn Jphe de Rojas1731", "Joseph de Roxas"),
]


@pytest.mark.parametrize("a,b", SAME)
def test_these_spellings_are_one_name(a, b):
    assert spelling_key(a) == spelling_key(b) != ""


def test_a_number_standing_alone_stays_part_of_the_name():
    assert spelling_key("Dredge No. 1") != spelling_key("Dredge No. 3")
