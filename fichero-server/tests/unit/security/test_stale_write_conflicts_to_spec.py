"""multiuser.no-silent-overwrite (#9433 step 2.6): an update action on a document, note, entity or claim takes
`expected_version`; a stale one answers 409 `version_conflict` with the current row and the agent who wrote it, and changes
nothing; an agent session that names no version is refused. Two agent sessions on one item, through the real route.

Spec: docs/contributor_manual/specs/transport/multiuser-always-on.md, section I.
"""

# ruff: noqa: F811  -- pytest fixtures are passed by name; the parameter shadows the imported fixture on purpose
from datetime import datetime

import pytest

from fichero_server.core.timeutil import version_token
from tests.signed_in import signed_in_client
from tests.unit.security.test_agent_cannot_confirm_to_spec import _agent_headers
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401

#: (domain, create action, create params, update action, params naming the row, a patch, field read back, new value)
DOMAINS = [
    ("note", "note.create", {"body": "first"}, "note.update", "note_id", ("update", "body"), "body"),
    ("entity", "entity.create", {"canonical_name": "First"}, "entity.update", "entity_id", (None, "canonical_name"), "canonical_name"),
    ("document", "document.create", {"name": "First"}, "document.update", "doc_id", ("update", "name"), "name"),
    ("claim", "claim.create", {"text": "First"}, "claim.patch", "claim_id", ("patch", "text"), "text"),
]


def _invoke(harness, headers, name, params):
    return harness.client().post("/api/actions/invoke", headers=headers, json={"name": name, "params": params})


def _update_params(id_key, nest, field, row_id, value, version=None):
    body = {field: value}
    params = {id_key: row_id, **({nest: body} if nest else body)}
    if version is not None:
        params["expected_version"] = version
    return params


def _row(done):
    body = done.json()
    return body.get("result", body)


@pytest.mark.parametrize("domain,create,create_params,update,id_key,where,field", DOMAINS)
def test_stale_write_conflicts_to_spec(domain, create, create_params, update, id_key, where, field, harness, monkeypatch):
    _multiuser_on(harness, monkeypatch)
    ann = _agent_headers(harness, "worker:ann")
    bob = _agent_headers(harness, "worker:bob")
    nest, _ = where

    made = _invoke(harness, ann, create, create_params)
    assert made.status_code == 200, made.text
    row = _row(made)
    seen = version_token(datetime.fromisoformat(row["updated_at"]))

    first = _invoke(harness, ann, update, _update_params(id_key, nest, field, row["id"], "by ann", seen))
    assert first.status_code == 200, first.text

    stale = _invoke(harness, bob, update, _update_params(id_key, nest, field, row["id"], "by bob", seen))
    assert stale.status_code == 409, stale.text
    detail = stale.json()["detail"]
    assert detail["code"] == "version_conflict"
    assert detail["agent"] == "worker:ann"
    assert detail["current"][field] == "by ann"
    assert detail["current_version"] != seen

    retried = _invoke(harness, bob, update, _update_params(id_key, nest, field, row["id"], "by bob", detail["current_version"]))
    assert retried.status_code == 200, retried.text
    assert _row(retried)[field] == "by bob"


@pytest.mark.parametrize("domain,create,create_params,update,id_key,where,field", DOMAINS)
def test_an_agent_write_naming_no_version_is_refused(domain, create, create_params, update, id_key, where, field, harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    ann = _agent_headers(harness, "worker:ann")
    person = signed_in_client(harness, users["owner"], kind="app", name="Fichero")
    nest, _ = where
    row = _row(_invoke(harness, ann, create, create_params))

    refused = _invoke(harness, ann, update, _update_params(id_key, nest, field, row["id"], "blind", None))
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"]["code"] == "version_required"

    # a person's own edit needs no version: the app's own guard is its `expected_updated_at`
    allowed = _invoke(harness, person.headers, update, _update_params(id_key, nest, field, row["id"], "by a person", None))
    assert allowed.status_code == 200, allowed.text
