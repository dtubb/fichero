"""A person's grammatical gender as a value with basis and source, for agreement only (#6845).

spec: kg-paragraph-realisation (`kg.para.gender-is-evidence`)
"""
from __future__ import annotations

from fichero_server.knowledge.readable import _page_gender
from fichero_server.models.knowledge import KnowledgeEntity


def _entity(name, gender=None):
    return KnowledgeEntity(canonical_name=name, metadata={"gender": gender} if gender else {})


def test_gender_is_never_guessed_from_a_name():
    assert _page_gender(_entity("María Soto")) is None
    assert _page_gender(_entity("Juan Pérez")) is None
    assert _page_gender(_entity("María Soto", {"value": "f", "basis": "guessed", "source": None})) is None
    assert _page_gender(_entity("María Soto", {"value": "f", "basis": "read", "source": None})) is None
    assert _page_gender(_entity("María Soto", {"value": "x", "basis": "set", "source": None})) is None
    assert _page_gender(None) is None


def test_a_set_gender_and_a_sourced_read_gender_are_held():
    assert _page_gender(_entity("María Soto", {"value": "f", "basis": "set", "source": None})) == "f"
    assert _page_gender(_entity("Juan Pérez", {"value": "m", "basis": "read", "source": "doc-1"})) == "m"
