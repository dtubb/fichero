"""Starter trees shipped as JSON: offered to a project, copied into its own tree only when a person asks."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fichero_server.models.entity_taxonomy import TREES, TaxonomyError
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue

_DIR = Path(__file__).resolve().parent.parent / "resources" / "starter_trees"


def available() -> list[dict[str, Any]]:
    """Every shipped starter tree."""
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(_DIR.glob("*.json"))]


def _get(tree_id: str) -> dict[str, Any]:
    for t in available():
        if t["id"] == tree_id:
            return t
    raise TaxonomyError(f"no starter tree {tree_id!r}")


def import_tree(db, tree_id: str, lang: str = "en", create: Callable[[dict], Any] | None = None) -> list[str]:
    """Copy a starter tree into the project's own tree, parents first. A second import adds nothing; a category a
    person already has under the same key is left as it is. `create` takes one `classification.create` request (the
    route passes the audited action); by default the value is saved directly. Returns the keys this call created."""
    spec = _get(tree_id)
    dimension = ClassificationDimension(spec["tree"])
    if dimension not in TREES:
        raise TaxonomyError(f"{spec['tree']!r} is not a taxonomy tree")
    have = {v.key for v in db.query(ClassificationValue) if v.dimension in TREES}
    made: list[str] = []
    for c in spec["categories"]:
        key = f"{tree_id}.{c['key']}"
        if key in have:
            continue
        attrs: dict[str, Any] = {"starter": tree_id, "labels": c["label"]}
        if c["aat"]:
            attrs["la:equivalent"] = f"http://vocab.getty.edu/aat/{c['aat']}"
        request = {"dimension": dimension.value, "key": key, "label": c["label"].get(lang, c["label"]["en"]),
                   "parent_key": f"{tree_id}.{c['parent']}" if c["parent"] else None, "attributes": attrs}
        if create:
            create(request)
        else:
            db.save(ClassificationValue(**{**request, "dimension": dimension}))
        made.append(key)
    return made
