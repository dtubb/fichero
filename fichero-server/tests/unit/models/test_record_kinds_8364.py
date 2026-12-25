"""source.records.shipped-record-kinds (#8364): the auction lot, account entry, inventory line and letter ship as
prototypes with their fields, in the form the EAP kinds have (structured-data.md, Step 2.8)."""

import pytest

from fichero_server.db import Database
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue
from fichero_server.models.prototype_schema import attribute_declarations, ordered_field_keys

RECORD_KINDS = {
    "auction_lot": ["lot", "item", "appraised_value", "buyer", "price_paid", "date", "notary", "witnesses"],
    "account_entry": ["date", "payer_or_payee", "concept", "amount", "currency", "folio"],
    "inventory_line": ["item", "quantity", "weight_or_measure", "condition", "place"],
    "letter": ["sender", "recipient", "date", "place"],
}


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "t.duckdb")
    yield d
    d.close()


def _kinds(db):
    return {v.key: v for v in db.query(ClassificationValue, dimension=ClassificationDimension.document_prototype)}


def test_the_four_record_kinds_ship_as_builtin_prototypes(db):
    kinds = _kinds(db)
    for key in RECORD_KINDS:
        assert key in kinds, key
        assert kinds[key].is_builtin is True, key


@pytest.mark.parametrize("key", sorted(RECORD_KINDS))
def test_each_record_kind_declares_its_fields_in_order(db, key):
    attrs = _kinds(db)[key].attributes
    assert ordered_field_keys(attrs) == RECORD_KINDS[key]
    declared = attribute_declarations(attrs)
    assert set(declared) == set(RECORD_KINDS[key])
    assert all(declared[f].labels.get("en") for f in RECORD_KINDS[key])  # a heading per field


DATED_KINDS = ["auction_lot", "account_entry", "letter"]  # the issue's field lists give these a date


def test_the_dated_record_kinds_have_a_date_field_with_the_date_role(db):
    for key in DATED_KINDS:
        declared = attribute_declarations(_kinds(db)[key].attributes)
        assert declared["date"].type == "date" and declared["date"].role == "date", key


def test_the_inventory_line_has_no_date_field(db):
    # The issue's field list for an inventory line has no date (item, quantity, weight or measure, condition, place).
    assert "date" not in attribute_declarations(_kinds(db)["inventory_line"].attributes)


def test_amounts_and_prices_are_numbers_and_people_are_entity_links(db):
    kinds = _kinds(db)
    auction = attribute_declarations(kinds["auction_lot"].attributes)
    assert auction["appraised_value"].type == "number" and auction["price_paid"].type == "number"
    assert auction["buyer"].type == "entity_ref" and auction["notary"].type == "entity_ref"
    account = attribute_declarations(kinds["account_entry"].attributes)
    assert account["amount"].type == "number"
    assert account["payer_or_payee"].type == "entity_ref"
    letter = attribute_declarations(kinds["letter"].attributes)
    assert letter["sender"].type == "entity_ref" and letter["recipient"].type == "entity_ref"


def test_the_document_prototype_list_gains_the_sale_the_ledger_and_the_inventory(db):
    kinds = _kinds(db)
    assert {"auction_lot", "account_entry", "inventory_line"} <= set(kinds)
    assert "letter" in kinds
