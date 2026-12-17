"""One of six modalities, stated by default, searchable (#7937)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from fichero_server.models.statement_shape import Modality

from ._shape_helpers import claim, graph_of


def test_the_six_values_and_the_default():
    assert [m.value for m in Modality] == ["stated", "reported", "hearsay", "conditional", "intended", "obliged"]
    assert claim().modality is Modality.stated


def test_a_value_outside_the_six_is_refused():
    with pytest.raises(ValidationError):
        claim(modality="doubtful")  # doubt is epistemic_status, not a modality


def test_a_bequest_is_found_as_intended_and_not_as_stated():
    g = graph_of(claim(id="c1", modality="intended"), claim(id="c2"))
    q = 'PREFIX fichero: <https://fichero.app/ns#> SELECT ?c WHERE { ?c fichero:modality "%s" }'
    assert [str(r.c).rsplit("/", 1)[-1] for r in g.query(q % "intended")] == ["c1"]
    assert len(list(g.query(q % "stated"))) == 1
