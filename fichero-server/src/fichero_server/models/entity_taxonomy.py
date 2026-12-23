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

from typing import Iterable, get_args

from .category_membership import Basis, CategoryMembership, Kind, Maker
from .knowledge import ClassificationDimension, ClassificationValue, KnowledgeEntity

#: The closed list of kinds (`category_membership.Kind`). `person` is the only kind a person-tree may hold.
KINDS: tuple[str, ...] = get_args(Kind)

#: What each kind is stored as in `EntityType` today (`None`: not stored as a type).
KIND_STORED_AS: dict[str, str | None] = {
    "person": "person", "place": "location", "organisation": "organization", "event": "event",
    "document": None, "object": None, "building": None, "land": None, "image": None, "nature": None,
    "spiritual being": None,
}

THING_TREE = ClassificationDimension.thing_category
PERSON_TREE = ClassificationDimension.person_category
TREES = (THING_TREE, PERSON_TREE)

MAKERS: tuple[str, ...] = get_args(Maker)
BASES: tuple[str, ...] = get_args(Basis)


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


def _tree_rows(db, dimension: ClassificationDimension | None = None) -> list[ClassificationValue]:
    """The rows of one tree, or of both, read by dimension."""
    return [v for d in ((dimension,) if dimension else TREES) for v in db.query(ClassificationValue, dimension=d)]


def _category(db, key: str) -> ClassificationValue | None:
    found = [v for v in db.query(ClassificationValue, key=key) if v.dimension in TREES]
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


def _children(rows: Iterable[ClassificationValue]) -> dict[str | None, list[str]]:
    out: dict[str | None, list[str]] = {}
    for v in rows:
        out.setdefault(v.parent_key, []).append(v.key)
    return out


def _below(children: dict[str | None, list[str]], key: str) -> set[str]:
    out, todo = set(), [key]
    while todo:
        k = todo.pop()
        if k not in out:
            out.add(k)
            todo.extend(children.get(k, []))
    return out


def under(db, key: str) -> set[str]:
    """`key` and every category beneath it, at any depth."""
    return _below(_children(_tree_rows(db)), key)


def ancestry(db, key: str) -> list[str]:
    """The path from the root to `key`, a cycle refused."""
    parents = {v.key: v.parent_key for v in _tree_rows(db)}
    path: list[str] = []
    cursor: str | None = key
    while cursor is not None:
        if cursor in path:
            raise TaxonomyError(f"category {cursor!r} is its own ancestor")
        path.insert(0, cursor)
        cursor = parents.get(cursor)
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
    """Per category of a tree: `own` (accepted here), `beneath` (here and below), and `proposed` (not in the others).
    One read of the tree and one pass over the entities: each entity adds itself to the categories above the ones it is in."""
    rows = _tree_rows(db, dimension)
    parents = {v.key: v.parent_key for v in rows}
    own: dict[str, set[str]] = {v.key: set() for v in rows}
    beneath: dict[str, set[str]] = {v.key: set() for v in rows}
    proposed: dict[str, set[str]] = {v.key: set() for v in rows}
    for e in entities:
        for m in e.memberships:
            if m.category_key not in parents or m.state == "rejected":
                continue
            if m.state == "accepted":
                own[m.category_key].add(e.id)
            seen: set[str] = set()
            cursor: str | None = m.category_key
            while cursor is not None and cursor in parents and cursor not in seen:  # a cycle ends the walk
                seen.add(cursor)
                (beneath if m.state == "accepted" else proposed)[cursor].add(e.id)
                cursor = parents[cursor]
    return {k: {"own": len(own[k]), "beneath": len(beneath[k]), "proposed": len(proposed[k])} for k in parents}
