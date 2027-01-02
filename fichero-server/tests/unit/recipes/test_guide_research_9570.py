"""Research a Guide (#9570): `guides.research.*`. A stub model and a stub fetch stand in for the cloud and the web."""

from __future__ import annotations

import pytest

from fichero_server.recipes import guide_research as gr
from fichero_server.recipes import guides

TEXT = "The scribe writes a tilde over the letter to mark a dropped nasal, as in the notarial hands of the period."


class StubModel:
    name = "stub-frontier"
    price_usd = 0.40

    def __init__(self, rules=None, sources=None):
        self.calls = []
        self._rules = rules if rules is not None else []
        self._sources = sources if sources is not None else [
            {"id": "s1", "reference": "A Handbook, 1999", "identifier": "isbn:9780000000002"},
            {"id": "s2", "reference": "A Lost Paper, 2025", "identifier": "https://example.org/lost"},
        ]

    def find_sources(self, request):
        self.calls.append("find")
        return {"queries": ["notarial abbreviations"], "sources": self._sources, "not_found": ["numerals"], "cost_usd": 0.1}

    def draft(self, request, texts, sections):
        self.calls.append(("draft", sections))
        return {"rules": self._rules, "cost_usd": 0.2}


def fetch(identifier):
    if identifier.startswith("isbn:"):
        return gr.Fetched(resolves=True, text=TEXT)
    return gr.Fetched(resolves=False)


def _rule(**over):
    r = {"section": "abbreviations", "id": "a1", "text": "A tilde marks a dropped nasal.", "steps": ["read"],
         "source": "s1", "locator": "p. 12", "passage": "a tilde over the letter to mark a dropped nasal"}
    return {**r, **over}


def _request(kind="reading", **over):
    return gr.Request(guide_id="es-notarial", title="Spanish notarial", kind=kind, languoids=["stan1288"], years=[1500, 1700], **over)


def _run(model, request=None, cloud=True, cap=5.0):
    request = request or _request()
    return gr.run(request, model, fetch, shown=gr.quote(request, model, cap_usd=cap), cloud_allowed=cloud)


def test_research_draft_has_a_source_on_every_rule():
    model = StubModel(rules=[
        _rule(),
        _rule(id="unsourced", source=None, locator=None, passage=None),
        _rule(id="false-quote", passage="the scribe always writes in red ink"),
        _rule(id="from-lost", source="s2", locator="p. 3", passage="anything at all"),
    ])
    guide = _run(model)
    assert guide["status"] == "researched" and guide["made"] == "researched"
    by_id = {r["id"]: r for r in guides.rules(guide)}
    assert set(by_id) == {"a1", "false-quote", "from-lost"}
    assert guide["research"]["refused"] == [{"id": "unsourced", "reason": "no source, locator and passage: a rule is not written from memory"}]
    unverified = {r["id"] for r in guides.unverified_rules(guide)}
    assert unverified == {"false-quote", "from-lost"}
    assert by_id["a1"]["citations"][0]["passage_found"] is True
    assert "passage" not in by_id["from-lost"]["citations"][0]
    assert {s["id"]: s["read"] for s in guide["sources"]} == {"s1": "pages", "s2": "not-read"}
    assert guide["research"]["not_found"] == ["numerals"] and guide["research"]["queries"] == ["notarial abbreviations"]
    assert guide["research"]["model"] == "stub-frontier" and guide["research"]["cost_usd"] == pytest.approx(0.3)
    assert guide["research"]["sources_read"][1] == {"id": "s2", "identifier": "https://example.org/lost", "resolved": False, "read": "not-read"}


def test_research_shows_its_cost_first():
    model = StubModel(rules=[_rule()])
    request = _request()
    shown = gr.quote(request, model, cap_usd=5.0)
    assert (shown.estimate_usd, shown.cap_usd, shown.model) == (0.40, 5.0, "stub-frontier")
    assert model.calls == []  # the quote sent nothing
    with pytest.raises(gr.ResearchError, match="over the cap"):
        gr.run(request, model, fetch, shown=gr.quote(request, model, cap_usd=0.10), cloud_allowed=True)
    with pytest.raises(gr.ResearchError, match="cloud"):
        gr.run(request, model, fetch, shown=shown, cloud_allowed=False)
    assert model.calls == []  # both refusals came before any call
    assert gr.run(request, model, fetch, shown=shown, cloud_allowed=True)["research"]["estimate_usd"] == 0.40


def test_research_with_no_sources_writes_no_rules():
    guide = _run(StubModel(rules=[_rule()], sources=[]), gr.Request(guide_id="x-1", title="X", kind="reading", scripts=["Qaaa"]))
    assert guides.rules(guide) == [] and guide["sources"] == [] and guide["status"] == "researched"


@pytest.mark.parametrize("kind,section,steps", [("extraction", "never_inferred", ["extract-statements"]), ("review", "may_not_change", ["review"])])
def test_research_makes_extraction_and_review_guides(kind, section, steps):
    model = StubModel(rules=[_rule(section=section, steps=steps), _rule(id="wrong-kind", section="abbreviations")])
    guide = _run(model, _request(kind))
    assert guide["kind"] == kind
    assert [r["id"] for r in guides.rules(guide)] == ["a1"]
    assert guide["research"]["refused"][0]["id"] == "wrong-kind"
    assert ("draft", guides.KIND_SECTIONS[kind]) in model.calls


def test_a_guide_keeps_to_the_sections_of_its_kind(tmp_path):
    data = _run(StubModel(rules=[_rule()]))
    data.update(kind="extraction")
    with pytest.raises(guides.GuideError, match="abbreviations: a extraction guide has no such section"):
        guides.parse(data)


def test_an_agent_cannot_mark_a_guide_reviewed():
    guide = _run(StubModel(rules=[_rule()]))
    agent = {"id": "c1", "name": "worker:x", "kind": "cli", "agent": "worker:x"}
    with pytest.raises(gr.ResearchError, match="an agent proposes; a person confirms"):
        gr.review(guide, {"a1": "accepted"}, device=agent, date="2027-01-02")
    assert guide["status"] == "researched"
    done = gr.review(guide, {"a1": "accepted"}, device={"kind": "app"}, date="2027-01-02")
    assert done["status"] == "reviewed" and done["review"] == {"reviewer": "person", "date": "2027-01-02", "decisions": {"a1": "accepted"}}


def test_a_review_decides_every_rule_and_drops_rejected_ones():
    guide = _run(StubModel(rules=[_rule(), _rule(id="a2", text="Second.")]))
    with pytest.raises(gr.ResearchError, match="decide every rule"):
        gr.review(guide, {"a1": "accepted"}, device=None, date="2027-01-02")
    done = gr.review(guide, {"a1": {"text": "Edited."}, "a2": "rejected"}, device=None, date="2027-01-02")
    assert [(r["id"], r["text"]) for r in guides.rules(done)] == [("a1", "Edited.")]
    assert done["review"]["decisions"] == {"a1": "edited", "a2": "rejected"}


def test_the_chooser_takes_a_reviewed_guide_of_the_kind_and_never_a_draft():
    base = {"layer": "tradition", "sources": [], "suits": {"languoids": ["stan1288"], "years": [1500, 1700]}}
    a = guides.parse({**base, "id": "acc", "version": 1, "title": "Accounts", "kind": "extraction", "status": "reviewed"})
    b = guides.parse({**base, "id": "acc-draft", "version": 1, "title": "D", "kind": "extraction", "status": "researched"})
    c = guides.parse({**base, "id": "read", "version": 1, "title": "R", "status": "shipped"})
    assert guides.choose([a, b, c], "extraction", languoids=("stan1288",), year=1600)["id"] == "acc"
    assert guides.choose([a, b, c], "extraction", languoids=("stan1288",), year=1800) is None
    assert guides.choose([a, b, c], "review", languoids=("stan1288",), year=1600) is None


def test_the_entity_extraction_step_loads_the_extraction_guide(tmp_path, monkeypatch):
    import yaml

    from fichero_server.workflows.tools.entities import _build_extraction_prompt, build_entities_prompt

    guide = _run(StubModel(rules=[_rule(section="names_and_titles", steps=["extract-entities"], text="A title before a name is not part of it.")]),
                 _request("extraction"))
    plain = _build_extraction_prompt(["people"], False)
    assert "Rules of the guide" not in plain
    monkeypatch.setattr(guides, "GUIDES_DIR", tmp_path)

    def shelve(g):
        (tmp_path / f"{g['id']}.v{g['version']}.yaml").write_text(yaml.safe_dump(g), encoding="utf-8")

    shelve(guide)  # researched: a person has not reviewed it
    with pytest.raises(guides.GuideError, match="a person must review it"):
        build_entities_prompt({"entity_types": ["people"], "guide": "es-notarial"})
    shelve(gr.review(guide, {"a1": "accepted"}, device=None, date="2027-01-02") | {"version": 2})
    prompt = build_entities_prompt({"entity_types": ["people"], "guide": "es-notarial"})
    assert "- A title before a name is not part of it." in prompt
    with pytest.raises(guides.GuideError, match="there is no such guide"):
        build_entities_prompt({"guide": "nope"})
