"""A reading guide is one validated file (#9564: `guides.data.one-schema`, `guides.data.every-rule-cites`)."""

from __future__ import annotations

import copy

import pytest
import yaml

from fichero_server.recipes import guides


def _guide() -> dict:
    return {
        "id": "es-account-books",
        "version": 1,
        "title": "Spanish account books",
        "status": "researched",
        "layer": "document-type",
        "suits": {"languoids": ["stan1288"], "scripts": ["Latn", "Qaaa"], "years": [1700, 1900], "document_kinds": ["account-book"]},
        "sources": [
            {"id": "s1", "reference": "A Handbook, 1999", "identifier": "isbn:9780000000002", "read": "pages"},
            {"id": "s2", "reference": "A Paper, 2025", "identifier": "https://example.org/p", "read": "not-read"},
        ],
        "abbreviations": [
            {"id": "abbr-1", "text": "A tilde marks a dropped nasal.", "steps": ["read"],
             "citations": [{"kind": "literature", "source": "s1", "locator": "p. 12"}]},
        ],
        "pitfalls": [
            {"id": "pit-1", "text": "Models modernise spelling.", "steps": ["read", "review"],
             "citations": [{"kind": "observed", "lines": ["line-1", "line-2"]}]},
        ],
    }


def _dump(tmp_path, data):
    path = tmp_path / f"{data.get('id', 'x')}.v{data.get('version', 1)}.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def _refused(tmp_path, data, *names):
    with pytest.raises(guides.GuideError) as err:
        guides.load(_dump(tmp_path, data))
    for name in names:
        assert name in str(err.value)
    return str(err.value)


def test_a_valid_guide_loads_and_a_private_use_script_alone_is_a_fit(tmp_path):
    g = guides.load(_dump(tmp_path, _guide()))
    assert (g["id"], g["version"]) == ("es-account-books", 1)
    data = _guide()
    data["suits"] = {"scripts": ["Qaaa"]}
    assert guides.load(_dump(tmp_path, data))["suits"]["scripts"] == ["Qaaa"]


def test_a_rule_with_no_citation_is_refused_with_the_rule_named(tmp_path):
    data = _guide()
    data["pitfalls"][0]["citations"] = []
    assert _refused(tmp_path, data, "pitfalls", "pit-1", "citations")


def test_a_name_where_an_id_belongs_is_refused_with_the_field_named(tmp_path):
    data = _guide()
    data["suits"]["languoids"] = ["Spanish"]
    assert _refused(tmp_path, data, "suits.languoids", "Spanish")
    data = _guide()
    data["suits"]["scripts"] = ["Latin"]
    assert _refused(tmp_path, data, "suits.scripts")
    data = _guide()
    data["suits"]["hand"] = "The clerk of Lima"
    assert _refused(tmp_path, data, "suits.hand")


def test_an_unknown_key_is_refused_with_the_key_named(tmp_path):
    data = _guide()
    data["flavour"] = "x"
    assert _refused(tmp_path, data, "flavour")
    data = _guide()
    data["abbreviations"][0]["colour"] = "x"
    assert _refused(tmp_path, data, "abbreviations", "abbr-1", "colour")


@pytest.mark.parametrize("field", ["id", "version", "title", "status", "layer", "suits", "sources"])
def test_a_missing_field_is_refused_with_the_field_named(tmp_path, field):
    data = _guide()
    del data[field]
    assert _refused(tmp_path, data, field)


def test_a_status_layer_step_or_source_read_outside_its_list_is_refused(tmp_path):
    for path, value, name in [(("status",), "done", "status"), (("layer",), "town", "layer")]:
        data = _guide()
        data[path[0]] = value
        assert _refused(tmp_path, data, name)
    data = _guide()
    data["abbreviations"][0]["steps"] = ["translate"]
    assert _refused(tmp_path, data, "abbr-1", "steps")
    data = _guide()
    data["sources"][0]["read"] = "skimmed"
    assert _refused(tmp_path, data, "sources", "read")


def test_a_citation_of_an_unknown_source_or_with_no_locator_is_refused(tmp_path):
    data = _guide()
    data["abbreviations"][0]["citations"][0]["source"] = "nope"
    assert _refused(tmp_path, data, "abbr-1", "nope")
    data = _guide()
    data["abbreviations"][0]["citations"][0]["locator"] = ""
    assert _refused(tmp_path, data, "abbr-1", "locator")


def test_two_rules_with_one_id_are_refused(tmp_path):
    data = _guide()
    data["pitfalls"][0]["id"] = "abbr-1"
    assert _refused(tmp_path, data, "abbr-1")


def test_a_rule_resting_only_on_an_unread_source_is_unverified_and_a_shipped_guide_does_not_send_it(tmp_path):
    data = _guide()
    data["abbreviations"].append({"id": "abbr-2", "text": "Unread.", "steps": ["read"],
                                  "citations": [{"kind": "literature", "source": "s2", "locator": "p. 3"}]})
    data["status"] = "shipped"
    g = guides.load(_dump(tmp_path, data))
    assert [r["id"] for r in guides.unverified_rules(g)] == ["abbr-2"]
    assert [r["id"] for r in guides.rules_sent(g)] == ["abbr-1", "pit-1"]
    data["status"] = "reviewed"
    assert "abbr-2" in [r["id"] for r in guides.rules_sent(guides.load(_dump(tmp_path, data)))]


def test_the_content_hash_changes_with_any_edit():
    a, b = _guide(), copy.deepcopy(_guide())
    assert guides.content_hash(a) == guides.content_hash(b)
    b["abbreviations"][0]["text"] += " "
    assert guides.content_hash(a) != guides.content_hash(b)


def test_a_file_not_named_for_its_id_and_version_is_refused(tmp_path):
    path = _dump(tmp_path, _guide())
    moved = path.rename(tmp_path / "other.yaml")
    with pytest.raises(guides.GuideError, match="file name"):
        guides.load(moved)
