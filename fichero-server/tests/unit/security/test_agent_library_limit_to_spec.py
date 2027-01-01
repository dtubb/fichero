"""multiuser.agent-limited-per-library (#9433 step 2.5): the owner limits an agent per library (`none` | `read` | `propose` |
`write`, default `propose`) through the library access override table; `none` answers 404 for that library.

Spec: docs/contributor_manual/specs/transport/multiuser-always-on.md, section I.
"""

# ruff: noqa: F811  -- pytest fixtures are passed by name; the parameter shadows the imported fixture on purpose
import pytest

from tests.unit.security.test_agent_cannot_confirm_to_spec import _agent_headers, _invoke
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401


def _limit(harness, users, label, limit):
    from fichero_server.security import authz

    authz.set_agent_limit(actor=users["owner"], library=harness.library, agent=label, limit=limit)


def _list(harness, headers):
    return harness.client().get("/api/documents", headers=headers)


def test_an_agent_with_no_limit_set_reads_and_is_not_hidden(harness, monkeypatch):
    _multiuser_on(harness, monkeypatch)
    agent = _agent_headers(harness, "worker:default")
    assert _list(harness, agent).status_code == 200


def test_none_answers_404_for_reads_and_actions(harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    agent = _agent_headers(harness, "worker:hidden")
    other = _agent_headers(harness, "worker:other")
    _limit(harness, users, "worker:hidden", "none")
    assert _list(harness, agent).status_code == 404
    assert _invoke(harness, agent, "document.uncopy_from_project").status_code == 404
    assert _list(harness, other).status_code == 200  # the limit is per agent


def test_read_allows_reads_and_refuses_writes(harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    agent = _agent_headers(harness, "worker:reader")
    _limit(harness, users, "worker:reader", "read")
    assert _list(harness, agent).status_code == 200
    refused = _invoke(harness, agent, "document.uncopy_from_project")
    assert refused.status_code == 403, refused.text


@pytest.mark.parametrize("limit", ["propose", "write"])
def test_propose_and_write_are_not_refused_at_the_library_gate(limit, harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    agent = _agent_headers(harness, "worker:writer")
    _limit(harness, users, "worker:writer", limit)
    assert _invoke(harness, agent, "document.uncopy_from_project").status_code not in (403, 404)


def test_an_unknown_limit_is_refused(harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    with pytest.raises(ValueError):
        _limit(harness, users, "worker:x", "admin")


def test_none_hides_the_library_from_an_agent_acting_as_an_editor(harness, monkeypatch):
    from tests.signed_in import signed_in_client

    users = _multiuser_on(harness, monkeypatch)
    session = signed_in_client(harness, users["alice"], kind="app", name="Agent host")
    harness.app_db.conn.execute("UPDATE clients SET agent = ? WHERE id = ?", ["worker:as-editor", session.client.id])
    assert _list(harness, session.headers).status_code == 200
    _limit(harness, users, "worker:as-editor", "none")
    assert _list(harness, session.headers).status_code == 404
