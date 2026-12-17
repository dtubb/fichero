"""The paragraph attributes what sources state, and shows sources that disagree (#7822, points 1, 2, 6, 10).

spec: kg-paragraph-realisation (`kg.para.attributed-to-its-source`, `kg.para.dispute-names-its-sources`);
the umbrella's `etp.para.attributed-by-default-and-on-confirmation`;
`ontology.agency.recorded-as-stated-never-asserted`.
"""
from __future__ import annotations

from fichero_server.knowledge.readable import render_entry_with_mentions
from fichero_server.models.knowledge import (
    AttributionRole,
    AttributionStep,
    ClaimCurationState,
    ClaimRelationType,
    EntityType,
    KnowledgeClaim,
    KnowledgeClaimLink,
    KnowledgeEntity,
)

PAGE = "ent-page"


class _Db:
    def __init__(self, entity, claims, links=(), others=()):
        self.entities = {e.id: e for e in (entity, *others)}
        self.page = entity
        self.claims = claims
        self.links = list(links)

    def get(self, model, key):
        return self.entities.get(key)

    def query_json_list_intersects(self, model, field, values):
        return list(self.claims)

    def query(self, model, **kw):
        return []

    def query_in(self, model, column, values):
        return [x for x in self.links if getattr(x, column) in set(values)]

    def entity_ids_by_canonical_name(self, names):
        return {}


def _claim(cid, subject, verb, obj, lang="es", year=None, **kw) -> KnowledgeClaim:
    when = {"time_start": f"{year}-01-01", "time_end": f"{year}-12-31", "time_precision": "year"} if year else {}
    return KnowledgeClaim(
        id=cid, text=f"{subject} {verb} {obj}", svo_subject=subject, svo_verb=verb, svo_object=obj,
        subject_entity_id=PAGE, entity_ids=[PAGE], source_languages=[lang], source_document_id=f"doc-{cid}",
        **when, **kw)


def _read(name, kind, claims, links=()):
    return render_entry_with_mentions(_Db(KnowledgeEntity(id=PAGE, canonical_name=name, entity_type=kind), claims, links), PAGE)[0]


def _chain(role, label):
    return [AttributionStep(role=role, label=label)]


def test_what_an_image_is_said_to_do_is_attributed_to_its_source_never_asserted():
    image = _read("la Virgen del Milagro", EntityType.concept,
                  [_claim("c1", "la Virgen del Milagro", "sanó a", "un niño enfermo", year=1736)])
    assert [s["text"] for s in image] == ["Según una fuente, en 1736, la Virgen del Milagro sanó a un niño enfermo."]
    assert "table:es:according" in {g["origin"] for g in image[0]["segments"]}
    english = _read("the Blessed Image", EntityType.concept,
                    [_claim("c1", "the Blessed Image", "healed", "a sick child", "en", year=1736)])
    assert [s["text"] for s in english] == ["According to a source, in 1736, the Blessed Image healed a sick child."]
    # a river, a place of any kind that is not a person
    river = _read("the Cauca", EntityType.location, [_claim("c1", "the Cauca", "drowned", "a boatman", "en", year=1801)])
    assert river[0]["text"].startswith("According to a source, ")


def test_the_same_statement_of_a_person_is_said_plainly_and_a_confirmation_never_removes_the_attribution():
    person = _read("Ana", EntityType.person, [_claim("c1", "Ana", "sanó a", "un niño", year=1736)])
    assert [s["text"] for s in person] == ["En 1736, Ana sanó a un niño."]
    named = _chain(AttributionRole.asserter, "el libro de milagros")
    kept = _read("la Virgen", EntityType.concept, [_claim(
        "c1", "la Virgen", "sanó a", "un niño", year=1736, attribution_chain=named,
        curation_state=ClaimCurationState.curated)])
    assert kept[0]["text"] == "Según el libro de milagros, en 1736, la Virgen sanó a un niño."
    assert kept[0]["clauses"][0]["state"] == "reviewed" and kept[0]["clauses"][0]["doubt"] == "none"


def test_a_statement_the_source_reports_is_attributed_whoever_the_agent_is():
    reported = _chain(AttributionRole.reporter, "la crónica de la villa")
    sentences = _read("Ana", EntityType.person, [
        _claim("c1", "Ana", "obró", "un milagro", year=1740, attribution_chain=reported),
        _claim("c2", "Ana", "vendió", "una casa", year=1741)])
    assert [s["text"] for s in sentences] == [
        "Según la crónica de la villa, en 1740, Ana obró un milagro.",
        "En 1741, vendió una casa.",
    ]


def test_a_sentence_can_name_its_source_and_its_speaker():
    sentences = _read("Ana", EntityType.person, [
        _claim("c1", "Ana", "vendió", "una casa", year=1741, claim_speaker="el testigo Pedro"),
        _claim("c2", "Ana", "compró", "dos mulas", year=1742, attribution_chain=_chain(AttributionRole.source_document, "el protocolo de 1742"))])
    assert [s["text"] for s in sentences] == [
        "Según el testigo Pedro, en 1741, Ana vendió una casa.",
        "Según el protocolo de 1742, en 1742, compró dos mulas.",
    ]


def test_an_undated_attributed_sentence_keeps_its_attribution_after_the_undated_words():
    sentences = _read("la Virgen", EntityType.concept, [
        _claim("c1", "la Virgen", "llegó a", "la villa", year=1700),
        _claim("c2", "la Virgen", "sanó a", "un niño")])
    assert sentences[1]["text"] == "Sin fecha conocida: según una fuente, sanó a un niño."


def test_two_birthplaces_that_disagree_each_name_their_source():
    a = _claim("c1", "Ana", "nació en", "Quibdó", attribution_chain=_chain(AttributionRole.source_document, "el libro de bautismos"))
    b = _claim("c2", "Ana", "nació en", "Nóvita", attribution_chain=_chain(AttributionRole.source_document, "el censo de 1778"))
    link = KnowledgeClaimLink(claim_id="c1", related_claim_id="c2", relation_type=ClaimRelationType.contradicts)
    sentences = _read("Ana", EntityType.person, [a, b], [link])
    assert [s["text"] for s in sentences] == ["Ana nació en Quibdó según el libro de bautismos y Nóvita según el censo de 1778."]
    # one source unnamed: the table's own words stand for it
    c = _claim("c3", "Ana", "nació en", "Nóvita")
    link = KnowledgeClaimLink(claim_id="c1", related_claim_id="c3", relation_type=ClaimRelationType.contradicts)
    assert _read("Ana", EntityType.person, [a, c], [link])[0]["text"] == \
        "Ana nació en Quibdó según el libro de bautismos y Nóvita según otra."


def test_two_birth_years_that_disagree_say_so_in_english():
    a = _claim("c1", "Ana", "was born in", "Quibdó", "en", year=1702, attribution_chain=_chain(AttributionRole.source_document, "the baptism book"))
    b = _claim("c2", "Ana", "was born in", "Quibdó", "en", year=1704, attribution_chain=_chain(AttributionRole.source_document, "the census"))
    link = KnowledgeClaimLink(claim_id="c1", related_claim_id="c2", relation_type=ClaimRelationType.contradicts)
    text = _read("Ana", EntityType.person, [a, b], [link])[0]["text"]
    assert text == "Ana was born in Quibdó in 1702 according to the baptism book and in 1704 according to the census."


def test_a_disputed_statement_of_a_non_person_agent_is_not_attributed_twice():
    a = _claim("c1", "la Virgen", "sanó a", "un niño", year=1736)
    b = _claim("c2", "la Virgen", "sanó a", "una niña", year=1736)
    link = KnowledgeClaimLink(claim_id="c1", related_claim_id="c2", relation_type=ClaimRelationType.contradicts)
    text = _read("la Virgen", EntityType.concept, [a, b], [link])[0]["text"]
    assert text.count("Según") == 0 and text.count("según") == 2
