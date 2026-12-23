"""`terms.forms.variants-are-proposals` (#7018): spellings of a word are grouped by a labelled method into proposals; a group
becomes one term only when a person accepts it, and an accepted grouping can be cut."""
from __future__ import annotations

import pytest

from fichero_server.actions.registry import ActionContext, registry
from tests.unit.search._terms_planted import PERSON, plant

pytestmark = pytest.mark.source_model

PAGES = {"v1": (2300000, ["viuda de Juan", "víuda casada", "vjuda y doncella", "viuda"])}


def _get(client, path: str, **params) -> dict:
    response = client.get(f"/api/terms/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _rows(client, folder_id: str) -> dict[str, int]:
    return {r["term"]: r["count"] for r in _get(client, "vocabulary", folder_id=folder_id)["terms"]}


def test_three_spellings_are_three_rows_until_accepted_then_one_and_cut_gives_three_again(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path, PAGES)
    rows = _rows(client, folder_id)
    assert (rows["viuda"], rows["víuda"], rows["vjuda"]) == (2, 1, 1), "three rows before any acceptance"
    proposals = _get(client, "forms", folder_id=folder_id)["proposals"]
    assert len(proposals) == 1 and proposals[0]["forms"] == ["viuda", "vjuda", "víuda"]
    assert proposals[0]["method"]["name"] and proposals[0]["method"]["version"], "a proposal names its method"
    assert _get(client, "forms", folder_id=folder_id)["accepted"] == []

    registry.invoke(db, "terms.forms.accept", {"forms": proposals[0]["forms"]}, PERSON)
    rows = _rows(client, folder_id)
    assert rows["viuda"] == 4 and "víuda" not in rows and "vjuda" not in rows, "one row after acceptance"
    body = _get(client, "forms", folder_id=folder_id)
    assert body["proposals"] == [] and [(g["term"], g["forms"]) for g in body["accepted"]] == [
        ("viuda", ["viuda", "vjuda", "víuda"])]
    assert {f["form"]: f["state"] for f in body["forms"]} == {"viuda": "accepted", "víuda": "accepted",
                                                               "vjuda": "accepted", "de": "single", "juan": "single",
                                                               "casada": "single", "y": "single", "doncella": "single"}
    concordance = _get(client, "concordance", term="viuda", folder_id=folder_id)
    assert concordance["count"] == 4, "the grouped term's count opens to the lines of every spelling"

    registry.invoke(db, "terms.forms.cut", {"term": "viuda"}, PERSON)
    rows = _rows(client, folder_id)
    assert (rows["viuda"], rows["víuda"], rows["vjuda"]) == (2, 1, 1), "cut separates the counts"
    assert len(_get(client, "forms", folder_id=folder_id)["proposals"]) == 1, "a cut grouping is proposed again"


def test_a_proposal_is_not_an_acceptance_and_only_a_person_accepts(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path, PAGES)
    _get(client, "forms", folder_id=folder_id)
    assert _rows(client, folder_id)["víuda"] == 1
    for context in (ActionContext(actor="agent", library_path=None, is_bootstrap=True, via_mcp=True),
                    ActionContext(actor="run", library_path=None, is_bootstrap=True, run_id="r1")):
        with pytest.raises(Exception) as refused:
            registry.invoke(db, "terms.forms.accept", {"forms": ["viuda", "víuda"]}, context)
        assert "person" in str(refused.value)
    assert _rows(client, folder_id)["víuda"] == 1


def test_a_group_the_method_does_not_make_is_refused(db, client, tmp_path):
    plant(db, tmp_path, PAGES)
    for forms in (["viuda", "doncella"], ["viuda"], ["viuda", "viuda"]):
        with pytest.raises(Exception) as refused:
            registry.invoke(db, "terms.forms.accept", {"forms": forms}, PERSON)
        assert "proposal" in str(refused.value) or "two" in str(refused.value)


def test_the_inverse_of_accept_cuts_and_the_inverse_of_cut_accepts_again(db, client, tmp_path):
    from fichero_server.search.term_forms import invert_accept, invert_cut

    folder_id, _ids = plant(db, tmp_path, PAGES)
    done = registry.invoke(db, "terms.forms.accept", {"forms": ["viuda", "víuda"]}, PERSON)
    assert _rows(client, folder_id)["viuda"] == 3
    cut_name, cut_params = invert_accept(None, done.result, PERSON)
    assert cut_name == "terms.forms.cut"
    cut = registry.invoke(db, cut_name, cut_params, PERSON)
    assert _rows(client, folder_id)["viuda"] == 2
    accept_name, accept_params = invert_cut(None, cut.result, PERSON)
    registry.invoke(db, accept_name, accept_params, PERSON)
    assert _rows(client, folder_id)["viuda"] == 3


def test_the_forms_list_is_paged_and_form_count_stays_the_total(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path, PAGES)
    whole = _get(client, "forms", folder_id=folder_id)
    page = _get(client, "forms", folder_id=folder_id, limit=3, offset=2)
    assert whole["form_count"] == len(whole["forms"]) == page["form_count"]
    assert page["forms"] == whole["forms"][2:5]
    assert page["proposals"] == whole["proposals"]
