"""Grouping and bulk review over the taxonomy: what a parent category holds, and proposals decided by category."""

from collections.abc import Iterable

from fichero_server.models.entity_taxonomy import decide_membership, members_of, under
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


def decide_by_category(entities: Iterable[KnowledgeEntity], db, category_key: str, *, accept: bool, by: str) -> list[str]:
    """A person's one decision over every proposal in `category_key` or beneath it; returns the entity ids decided."""
    keys = under(db, category_key)
    done: list[str] = []
    for e in entities:
        pending = [m.category_key for m in e.memberships if m.state == "proposed" and m.category_key in keys]
        for key in pending:
            decide_membership(e, key, accept=accept, by=by)
        if pending:
            done.append(e.id)
    return done


def membership_rows(entities: Iterable[KnowledgeEntity]) -> list[dict]:
    """Each decided membership as a labelled row (the sources' word, the category, the decision, who decided and who
    proposed), read from the memberships themselves: no table of its own."""
    return [
        {"entity_id": e.id, "category_key": m.category_key, "source_word": m.source_word,
         "label": "positive" if m.state == "accepted" else "negative", "maker": m.maker, "method": m.method,
         "decided_by": m.decided_by}
        for e in entities for m in e.memberships if m.state in ("accepted", "rejected")]
