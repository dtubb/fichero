"""The Reader page swaps its entities and claims in place when the app says a curation change landed (#1857).

WHY: a merge, split, edit or delete of an entity or a claim made anywhere left the Reader's digest, graph,
timeline and map showing the old rows until the page was reloaded by hand. `window.fichero.refreshKnowledge`
reads the view again and redraws the panels; the page is not reloaded, so the scroll, the caret and the tab
stay. The page's own functions are cut from the SERVED HTML and run in node.
"""

from __future__ import annotations

import json

from tests.unit.api.test_reader_directions import ARABIC, _import, needs_node
from tests.unit.api.test_reader_line_map import _node, _view


def _knowledge_functions(html: str) -> str:
    start = html.index("function arrayFromView(html, name)")
    end = html.index("\n}\n", html.index("async function refreshKnowledge()")) + 3
    return html[start:end]


def _served(entities: list, claims: list) -> str:
    return f"const entities = {json.dumps(entities)};\nconst claims = {json.dumps(claims)};\n"


_FAKE_PAGE = """
globalThis.window = {};
globalThis.location = { pathname: "/view/document/doc-1", search: "?pages=p1" };
const entities = [{ id: "e1" }, { id: "e2" }];
const claims = [{ id: "c1" }, { id: "c2" }];
const state = { activeClaimId: "c2", activeEntityId: "e2" };
const calls = [];
for (const name of ["renderDigest", "renderGraph", "renderTimeline", "renderMap", "updateTranscriptHighlight"]) {
    globalThis[name] = () => calls.push(name);
}
function sourceHeaders() { return {}; }
const fetched = [];
let reply = { ok: true, text: async () => "" };
globalThis.fetch = async (url) => { fetched.push(url); return reply; };
"""


@needs_node
def test_the_page_swaps_entities_and_claims_in_place_and_redraws_without_a_reload(db, client):
    doc_id = _import(db, ARABIC)
    _, html = _view(client, doc_id)
    got = _node(_FAKE_PAGE + _knowledge_functions(html) + f"""
reply = {{ ok: true, text: async () => {json.dumps(_served([{"id": "e1"}], [{"id": "c1"}, {"id": "c3"}]))} }};
(async () => {{
    const ok = await refreshKnowledge();
    console.log(JSON.stringify({{ ok, fetched, entities, claims, state, calls }}));
}})();
""")
    assert got["ok"] is True
    assert got["fetched"] == ["/view/document/doc-1?pages=p1"]
    assert got["entities"] == [{"id": "e1"}]
    assert [c["id"] for c in got["claims"]] == ["c1", "c3"]
    # The merged-away entity and the deleted claim are no longer the active ones.
    assert got["state"] == {"activeClaimId": None, "activeEntityId": None}
    assert got["calls"] == ["renderDigest", "renderGraph", "renderTimeline", "renderMap", "updateTranscriptHighlight"]


@needs_node
def test_a_view_that_cannot_be_read_leaves_the_page_as_it_is(db, client):
    doc_id = _import(db, ARABIC)
    _, html = _view(client, doc_id)
    got = _node(_FAKE_PAGE + _knowledge_functions(html) + """
(async () => {
    reply = { ok: false, text: async () => "" };
    const failed = await refreshKnowledge();
    reply = { ok: true, text: async () => "no arrays here" };
    const unreadable = await refreshKnowledge();
    console.log(JSON.stringify({ failed, unreadable, entities, claims, calls }));
})();
""")
    assert got["failed"] is False and got["unreadable"] is False
    assert [e["id"] for e in got["entities"]] == ["e1", "e2"]
    assert [c["id"] for c in got["claims"]] == ["c1", "c2"]
    assert got["calls"] == []


@needs_node
def test_the_page_reads_the_arrays_the_served_view_embeds(db, client):
    doc_id = _import(db, ARABIC)
    _, html = _view(client, doc_id)
    got = _node("globalThis.window = {};\n" + _knowledge_functions(html) + f"""
console.log(JSON.stringify({{ entities: arrayFromView({json.dumps(html)}, "entities"),
    claims: arrayFromView({json.dumps(html)}, "claims") }}));
""")
    assert got == {"entities": [], "claims": []}


def test_the_page_exposes_it_to_the_app(db, client):
    doc_id = _import(db, ARABIC)
    _, html = _view(client, doc_id)
    assert "refreshKnowledge() {\n        return refreshKnowledge();" in html
