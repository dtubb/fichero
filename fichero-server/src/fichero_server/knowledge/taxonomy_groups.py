"""Grouping and training rows over the taxonomy: what a parent category holds, and each decided membership as a label."""

from collections.abc import Iterable

from fichero_server.models.entity_taxonomy import members_of
from fichero_server.models.knowledge import ClassificationValue, KnowledgeEntity


def group_line(entities: Iterable[KnowledgeEntity], db, parent_key: str) -> str:
    """"3 Chasubles, 4 Albs - Liturgical vestments": the accepted members beneath each child of `parent_key`."""
    entities = list(entities)
    cats = {v.key: v for v in db.query(ClassificationValue)}
    kids = sorted((v for v in cats.values() if v.parent_key == parent_key), key=lambda v: v.key)
    parts = []
    for kid in kids:
        n = len(members_of(entities, db, kid.key))
        if n:
            parts.append(f"{n} {kid.label}")
    return f"{', '.join(parts)} - {cats[parent_key].label}" if parts else cats[parent_key].label


def membership_rows(entities: Iterable[KnowledgeEntity]) -> list[dict]:
    """Each decided membership as a labelled row (the sources' word, the category, the decision, who decided and who
    proposed), read from the memberships themselves: no table of its own."""
    return [
        {"entity_id": e.id, "category_key": m.category_key, "source_word": m.source_word,
         "label": "positive" if m.state == "accepted" else "negative", "maker": m.maker, "method": m.method,
         "decided_by": m.decided_by}
        for e in entities for m in e.memberships if m.state in ("accepted", "rejected")]
