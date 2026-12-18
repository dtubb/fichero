"""An act with more than two participants is one event and one statement per role (#7937)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from fichero_server.knowledge.statement_shape import goods_only
from fichero_server.models.statement_shape import Amount, AmountPart, SEED_EVENT_ROLES

from ._shape_helpers import PAGES, claim, graph_of, span


def test_the_seed_roles_are_the_general_ones():
    assert set(SEED_EVENT_ROLES) == {"agent", "object", "recipient", "from", "beneficiary", "before", "witness",
                                     "appraiser", "instrument", "place"}


def test_a_sale_is_one_event_and_a_statement_per_role_found_by_one_query():
    page = PAGES[0][1]
    roles = [("agent", "Juan"), ("object", "la mina"), ("recipient", "Pedro"), ("before", "el notario")]
    g = graph_of(*[claim(id=f"c{i}", event_id="ev-1", role=r, evidence_spans=[span(page, w, r)])
                   for i, (r, w) in enumerate(roles)])
    rows = list(g.query("""PREFIX fichero: <https://fichero.app/ns#>
        SELECT ?r WHERE { ?c fichero:inEvent <https://fichero.app/ns#event/ev-1> ; fichero:role ?r }"""))
    assert sorted(str(r.r) for r in rows) == ["agent", "before", "object", "recipient"]


def test_a_role_the_list_lacks_is_kept_in_the_sources_words_with_no_key():
    page = PAGES[3][1]
    c = claim(role_as_written="υπογράφων", evidence_spans=[span(page, "Πέτρο", "role")])
    assert c.role is None and c.role_as_written == "υπογράφων"
    g = graph_of(c)
    assert g.query('PREFIX fichero: <https://fichero.app/ns#> ASK { ?c fichero:roleAsWritten "υπογράφων" }').askAnswer


def test_a_plain_triple_needs_no_event():
    assert claim().event_id is None and claim().role is None


def test_an_amount_is_parts_of_one_unit_system_not_one_value():
    a = Amount(parts=[AmountPart(number=3, unit_id="peso"), AmountPart(number=4, unit_id="real")],
               as_written="tres pesos y cuatro reales", total_smallest_unit=28)
    assert len(a.parts) == 2 and a.total_smallest_unit == 28


def test_a_person_listed_among_goods_is_not_goods():
    slave_like = claim(id="p", role="object", listed_as_property=True)
    goods = claim(id="g", role="object")
    assert [c.id for c in goods_only([slave_like, goods])] == ["g"]


def test_the_property_flag_needs_a_role():
    with pytest.raises(ValidationError):
        claim(listed_as_property=True)
