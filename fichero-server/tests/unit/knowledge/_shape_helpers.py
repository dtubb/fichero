"""Invented pages and a way to make a statement with spans, for the statement-shape tests (#7937)."""

from __future__ import annotations

from fichero_server.knowledge import triples
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.models.statement_shape import EvidenceSpan

#: (language, page, a phrase on it): Spanish, English, Arabic (right to left), Greek (neither Latin nor Arabic)
PAGES = [
    ("es", "Juan vendio la mina a Pedro ante el notario. No pudo firmar.", "No pudo firmar"),
    ("en", "John sold the mine to Peter before the notary. He could not sign.", "could not sign"),
    ("ar", "باع يوحنا المنجم لبطرس أمام الكاتب. لم يستطع التوقيع.", "لم يستطع"),
    ("el", "Ο Ιωάννης πούλησε το ορυχείο στον Πέτρο. Δεν μπορούσε να υπογράψει.", "Δεν μπορούσε"),
]


def span(page: str, phrase: str, part: str, *, matched_by: str = "exact") -> EvidenceSpan:
    start = page.index(phrase)
    return EvidenceSpan(part=part, reading_id="page-1", reading_level="page", char_start=start,
                        char_end=start + len(phrase), text=phrase, matched_by=matched_by)


def claim(**kw) -> KnowledgeClaim:
    return KnowledgeClaim(**{"text": "x", "source_document_id": "doc-1", "entity_ids": ["e-1"], **kw})


def graph_of(*claims: KnowledgeClaim):
    g = triples.make_graph()
    for c in claims:
        triples.claim_to_triples(g, c)
    return g
