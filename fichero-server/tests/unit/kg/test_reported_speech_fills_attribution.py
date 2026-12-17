"""A statement a voice inside the document makes carries that voice in the named fields (#7937)."""

from __future__ import annotations

from fichero_server.models.knowledge import AttributionRole, AttributionStep, KnowledgeClaim

from ._shape_helpers import PAGES, claim, graph_of, span


def test_a_witness_is_the_speaker_with_a_reporter_step_and_its_offsets():
    page = "El testigo Pedro dijo que la cofradia tenia la mina."
    phrase = "El testigo Pedro"
    start = page.index(phrase)
    step = AttributionStep(role=AttributionRole.reporter, name="Pedro", source_excerpt=phrase,
                           source_char_start=start, source_char_end=start + len(phrase))
    c = claim(speaker_name="Pedro", attribution_chain=[step], modality="reported",
              evidence_spans=[span(page, phrase, "speaker")])
    assert c.attribution_chain[0].role == AttributionRole.reporter
    assert page[c.attribution_chain[0].source_char_start:c.attribution_chain[0].source_char_end] == phrase
    assert "speaker_name" in KnowledgeClaim.model_fields  # the field that exists; none was added for it


def test_hearsay_adds_a_step_per_voice_in_order():
    steps = [AttributionStep(role=AttributionRole.reporter, name=n, order=i) for i, n in enumerate(["Ana", "Luis"])]
    c = claim(speaker_name="Ana", attribution_chain=steps, modality="hearsay",
              evidence_spans=[span(PAGES[1][1], "John", "speaker")])
    assert [s.name for s in c.attribution_chain] == ["Ana", "Luis"]


def test_the_voice_is_found_in_sparql_as_said_by_in_any_script():
    page = PAGES[2][1]
    g = graph_of(claim(id="c1", speaker_name="يوحنا", modality="reported",
                       evidence_spans=[span(page, "يوحنا", "speaker")]))
    assert g.query('PREFIX fichero: <https://fichero.app/ns#> ASK { ?c fichero:saidBy "يوحنا" ; fichero:modality "reported" }').askAnswer


def test_a_reported_statement_is_not_marked_with_an_epistemic_status():
    assert claim(modality="reported").epistemic_status is None
