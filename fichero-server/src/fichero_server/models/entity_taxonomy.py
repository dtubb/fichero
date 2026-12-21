"""The entity taxonomy: a closed list of kinds, and the project's own trees of categories.

`kg/ontological-layer.md` ("The entity taxonomy, in one place") and `source/structured-data.md` Step 2.2.

* A **kind** says what sort of thing an entity is. The list is closed (a spec change alone adds to it) and an entity
  carries a set of kinds, or none (it is then known by the sources' word).
* A **category** is the project's own, in a tree (`ClassificationValue`, dimension `thing_category` or
  `person_category`). A category under a kind of thing never holds a person, and a person's tree never holds a thing.
* A **membership** puts one entity in one category. A model or a rule may only *propose* one, into a category that
  exists; it is in no count until a person accepts it.
"""

from __future__ import annotations

from typing import Any, Iterable

from fichero_server.core.timeutil import utc_now
from .category_membership import CategoryMembership
from .knowledge import ClassificationDimension, ClassificationValue, KnowledgeEntity

#: The closed list of kinds. `person` is the only kind a person-tree may hold.
KINDS: tuple[str, ...] = (
    "person", "place", "organisation", "event", "document", "object",
    "building", "land", "image", "nature", "spiritual being",
)

#: What each kind is stored as in `EntityType` today (`None`: not stored as a type).
KIND_STORED_AS: dict[str, str | None] = {
    "person": "person", "place": "location", "organisation": "organization", "event": "event",
    "document": None, "object": None, "building": None, "land": None, "image": None, "nature": None,
    "spiritual being": None,
}

THING_TREE = ClassificationDimension.thing_category
PERSON_TREE = ClassificationDimension.person_category
TREES = (THING_TREE, PERSON_TREE)

STATES = ("proposed", "accepted", "rejected")
MAKERS = ("person", "model", "rule")
BASES = ("source", "researcher")


class TaxonomyError(ValueError):
    """A category, kind or membership the taxonomy refuses."""


def check_kinds(kinds: Iterable[str]) -> list[str]:
    """The kinds as a de-duplicated list, or `TaxonomyError` naming the first one outside the closed list."""
    out: list[str] = []
    for kind in kinds:
        if kind not in KINDS:
            raise TaxonomyError(f"{kind!r} is not a kind; the kinds are {', '.join(KINDS)}")
        if kind not in out:
            out.append(kind)
    return out


def set_kinds(entity: KnowledgeEntity, kinds: Iterable[str]) -> None:
    entity.kinds = check_kinds(kinds)


def tree_of(entity: KnowledgeEntity) -> ClassificationDimension:
    """The tree an entity's categories live in: people's for a person, things' for everything else."""
    return PERSON_TREE if "person" in entity.kinds else THING_TREE


def _category(db, key: str) -> ClassificationValue | None:
    found = [v for v in db.query(ClassificationValue) if v.dimension in TREES and v.key == key]
    return found[0] if found else None


def category_or_refuse(db, key: str) -> ClassificationValue:
    """The category a person made under `key`; a key nobody made is refused, because no method invents one."""
    found = _category(db, key)
    if found is None:
        raise TaxonomyError(f"{key!r} is not a category of this project; a model proposes no category")
    return found


def check_parent(db, dimension: ClassificationDimension, parent_key: str | None) -> None:
    """A category's parent is in the same tree: a person is never under a thing, nor a thing under a person."""
    if parent_key is None:
        return
    parent = _category(db, parent_key)
    if parent is None:
        raise TaxonomyError(f"parent {parent_key!r} is not a category of this project")
    if parent.dimension != dimension:
        raise TaxonomyError(
            f"{parent_key!r} is in the {parent.dimension.value} tree; a category cannot join a tree of the other kind")
    if parent.attributes.get("retired"):
        raise TaxonomyError(f"{parent_key!r} is retired")


def under(db, key: str) -> set[str]:
    """`key` and every category beneath it, at any depth."""
    children: dict[str | None, list[str]] = {}
    for v in db.query(ClassificationValue):
        if v.dimension in TREES:
            children.setdefault(v.parent_key, []).append(v.key)
    out, todo = set(), [key]
    while todo:
        k = todo.pop()
        if k not in out:
            out.add(k)
            todo.extend(children.get(k, []))
    return out


def ancestry(db, key: str) -> list[str]:
    """The path from the root to `key`, a cycle refused."""
    path: list[str] = []
    cursor: str | None = key
    while cursor is not None:
        if cursor in path:
            raise TaxonomyError(f"category {cursor!r} is its own ancestor")
        path.insert(0, cursor)
        parent = _category(db, cursor)
        cursor = parent.parent_key if parent else None
    return path


def propose_membership(
    db, entity: KnowledgeEntity, category_key: str, *, maker: str, method: str | None = None,
    basis: str | None = None, source_word: str | None = None,
) -> CategoryMembership:
    """Propose `entity` into a category that exists. A person is refused a category of things, and a thing one of
    people; a proposal changes no count until `decide_membership` accepts it. A person's membership names its basis."""
    if maker not in MAKERS:
        raise TaxonomyError(f"unknown maker {maker!r}")
    category = category_or_refuse(db, category_key)
    if category.attributes.get("retired"):
        raise TaxonomyError(f"{category_key!r} is retired")
    if category.dimension != tree_of(entity):
        raise TaxonomyError(
            f"{entity.canonical_name!r} is {'a person' if 'person' in entity.kinds else 'not a person'}; "
            f"{category_key!r} is in the {category.dimension.value} tree")
    if category.dimension == PERSON_TREE:
        if basis not in BASES:
            raise TaxonomyError("a person's category says whose it is: basis 'source' or 'researcher'")
    elif basis is not None:
        raise TaxonomyError("only a category of people carries a basis")
    for m in entity.memberships:
        if m.category_key == category_key and m.state != "rejected":
            return m
    member = CategoryMembership(category_key=category_key, maker=maker, method=method, basis=basis,
                                source_word=source_word or entity.source_word)
    entity.memberships = [*entity.memberships, member]
    return member


def decide_membership(entity: KnowledgeEntity, category_key: str, *, accept: bool, by: str) -> CategoryMembership:
    """A person accepts or rejects a proposal. A model never decides."""
    if by in ("model", "rule"):
        raise TaxonomyError("a person decides a membership; a model or a rule only proposes")
    for m in entity.memberships:
        if m.category_key == category_key and m.state == "proposed":
            m.state = "accepted" if accept else "rejected"
            m.decided_by = by
            return m
    raise TaxonomyError(f"{category_key!r} has no proposal on {entity.canonical_name!r}")


def accepted_keys(entity: KnowledgeEntity) -> list[str]:
    return [m.category_key for m in entity.memberships if m.state == "accepted"]


def members_of(entities: Iterable[KnowledgeEntity], db, key: str, *, include_proposed: bool = False) -> list[KnowledgeEntity]:
    """Entities in `key` or beneath it. Proposed memberships count only when asked for."""
    keys = under(db, key)
    states = ("accepted", "proposed") if include_proposed else ("accepted",)
    return [e for e in entities if any(m.category_key in keys and m.state in states for m in e.memberships)]


def counts(entities: Iterable[KnowledgeEntity], db, dimension: ClassificationDimension) -> dict[str, dict[str, int]]:
    """Per category of a tree: `own` (accepted here), `beneath` (here and below), and `proposed` (not in the others)."""
    entities = list(entities)
    cats = [v for v in db.query(ClassificationValue) if v.dimension == dimension]
    out: dict[str, dict[str, int]] = {}
    for c in cats:
        keys = under(db, c.key)
        own = {e.id for e in entities if any(m.category_key == c.key and m.state == "accepted" for m in e.memberships)}
        beneath = {e.id for e in entities if any(m.category_key in keys and m.state == "accepted" for m in e.memberships)}
        proposed = {e.id for e in entities if any(m.category_key in keys and m.state == "proposed" for m in e.memberships)}
        out[c.key] = {"own": len(own), "beneath": len(beneath), "proposed": len(proposed)}
    return out


# ---- edits that keep what rests on them -----------------------------------------------------------------------

def rename(db, key: str, label: str) -> ClassificationValue:
    """A new label; the key, and so every membership and child, stays."""
    cat = category_or_refuse(db, key)
    cat.label = label
    cat.updated_at = utc_now()
    db.save(cat)
    return cat


def move(db, key: str, parent_key: str | None) -> ClassificationValue:
    """Under another parent in the same tree, a cycle refused; members and values are untouched."""
    cat = category_or_refuse(db, key)
    check_parent(db, cat.dimension, parent_key)
    if parent_key is not None and key in ancestry(db, parent_key):
        raise TaxonomyError(f"{key!r} cannot go under {parent_key!r}, which is beneath it")
    cat.parent_key = parent_key
    cat.updated_at = utc_now()
    db.save(cat)
    return cat


def retire(db, key: str) -> ClassificationValue:
    """Hide a category from pickers. No entity changes."""
    cat = category_or_refuse(db, key)
    cat.attributes = {**cat.attributes, "retired": True}
    db.save(cat)
    return cat


def merge(db, entities: Iterable[KnowledgeEntity], from_key: str, into_key: str) -> dict[str, Any]:
    """Repoint `from_key`'s members and children to `into_key`, remember the old key as `merged_into`, in one step.
    The old key answers as the new one (`resolve_key`)."""
    src, dst = category_or_refuse(db, from_key), category_or_refuse(db, into_key)
    if src.dimension != dst.dimension:
        raise TaxonomyError("two trees cannot be merged")
    if from_key == into_key or from_key in ancestry(db, into_key):
        raise TaxonomyError(f"{from_key!r} cannot be merged into itself or a category beneath it")
    changed = []
    for e in entities:
        touched = False
        for m in e.memberships:
            if m.category_key == from_key:
                m.category_key = into_key
                touched = True
        seen: set[str] = set()
        kept = []
        for m in e.memberships:  # one membership per category: keep the accepted one over a proposal
            if m.category_key in seen:
                continue
            seen.add(m.category_key)
            kept.append(m)
        e.memberships = kept
        if touched:
            changed.append(e)
    for child in [v for v in db.query(ClassificationValue) if v.dimension in TREES and v.parent_key == from_key]:
        child.parent_key = into_key
        db.save(child)
    src.attributes = {**src.attributes, "retired": True, "merged_into": into_key}
    db.save(src)
    return {"entities": changed, "from": from_key, "into": into_key}


def resolve_key(db, key: str) -> str:
    """The key a category answers as, following a merge (the old key stays valid)."""
    seen: set[str] = set()
    while key not in seen:
        seen.add(key)
        cat = _category(db, key)
        nxt = cat.attributes.get("merged_into") if cat else None
        if not nxt:
            break
        key = nxt
    return key
