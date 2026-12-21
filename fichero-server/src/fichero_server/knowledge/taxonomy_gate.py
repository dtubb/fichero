"""What a model may say about kinds and categories: a kind from the closed list, a category that already exists.
A phrase that matches no category is refused and the sources' word stays as it is; nothing is invented."""

from dataclasses import dataclass

from fichero_server.models.entity_taxonomy import KINDS, TREES, ancestry
from fichero_server.models.knowledge import ClassificationValue


@dataclass(frozen=True)
class Resolved:
    category_key: str | None
    kind: str | None
    source_word: str | None  # kept when no category fits


def _live(db) -> list[ClassificationValue]:
    return [v for v in db.query(ClassificationValue) if v.dimension in TREES and not v.attributes.get("retired")]


def _norm(s: str) -> str:
    return " ".join(s.casefold().split())


def label_path(db, key: str, cats: list[ClassificationValue] | None = None) -> str:
    """`Objects > Liturgical vestments > Albs`: the labels from the root to `key`."""
    labels = {v.key: v.label for v in (cats if cats is not None else _live(db))}
    return " > ".join(labels.get(k, k) for k in ancestry(db, key))


def resolve_category(db, phrase: str) -> str | None:
    """The key of the one existing category a phrase names by key, label (any language) or `a > b` path; else None."""
    want = _norm(phrase)
    cats = _live(db)
    hits: list[str] = []
    for v in cats:
        names = {_norm(v.key), _norm(v.label), *(_norm(x) for x in v.attributes.get("labels", {}).values())}
        if want in names:
            hits.append(v.key)
    if not hits and ">" in phrase:
        want = " > ".join(_norm(p) for p in phrase.split(">"))
        hits = [v.key for v in cats if _norm(label_path(db, v.key, cats)) == want]
    return hits[0] if len(hits) == 1 else None


def gate(db, *, kind: str | None, category: str | None, source_word: str | None) -> Resolved:
    """A model's answer through the gate: an unknown kind and an unknown category both come back as None."""
    return Resolved(
        category_key=resolve_category(db, category) if category else None,
        kind=kind if kind in KINDS else None,
        source_word=source_word)


def prompt_fragment(db) -> str:
    """The lines a prompt carries: the kinds, and the category paths that exist (the only ones that may be named)."""
    lines = [f"Kinds (choose one, or none): {', '.join(KINDS)}.", "Categories that exist (choose one by path, or none):"]
    for v in sorted(_live(db), key=lambda v: v.key):
        lines.append("- " + label_path(db, v.key))
    return "\n".join(lines)
