"""`research.plan.source-register` (#6958): shelfmark, institution, state and the duplicate refusal.

Spec: `docs/contributor_manual/specs/ui/research.md`. Driven through the real `/api/research/sources` route.
"""
from __future__ import annotations


def _project(client):
    return client.post("/api/research/projects", json={"name": "Folder"}).json()


def _source(client, project, **extra):
    body = {"project_id": project["id"], "source_type": "url", "label": "A deed", **extra}
    return client.post("/api/research/sources", json=body)


def test_a_source_keeps_shelfmark_institution_and_starts_found(client):
    project = _project(client)
    row = _source(client, project, shelfmark="MS 12", institution="British Library").json()
    assert (row["shelfmark"], row["institution"], row["state"]) == ("MS 12", "British Library", "found")


def test_a_state_outside_the_four_is_refused(client):
    assert _source(client, _project(client), state="lost").status_code == 422


def test_a_repeated_shelfmark_is_refused_and_names_the_row(client):
    project = _project(client)
    first = _source(client, project, shelfmark="MS 12").json()
    second = _source(client, project, shelfmark="MS 12", label="Same again")
    assert second.status_code == 409
    assert first["id"] in second.json()["detail"]


def test_a_repeated_url_is_refused_and_names_the_row(client):
    project = _project(client)
    first = _source(client, project, url="https://example.org/a").json()
    second = _source(client, project, url="https://example.org/a", label="Same again")
    assert second.status_code == 409
    assert first["id"] in second.json()["detail"]


def test_the_same_shelfmark_in_another_project_is_accepted(client):
    first, other = _project(client), _project(client)
    assert _source(client, first, shelfmark="MS 12").status_code == 200
    assert _source(client, other, shelfmark="MS 12").status_code == 200


def test_rows_with_no_shelfmark_or_url_do_not_repeat_each_other(client):
    project = _project(client)
    assert _source(client, project, source_type="folder", path="/a").status_code == 200
    assert _source(client, project, source_type="folder", path="/b").status_code == 200
