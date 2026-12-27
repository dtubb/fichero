"""Several recipes in one project, each for the pages its scope rule names (`recipes-run.scoped.*`, #8323).

A project that mixes languages and scripts (Spanish and Latin documents in one archive; a Chinese folder beside a Latin one)
holds a recipe per scope beside its default recipe. Each page gets the recipe whose rule matches the page's resolved language,
script, hand and folder, the most specific rule first; a page a person set to a recipe keeps it; a page no rule matches uses the
project's default recipe and is listed as "no recipe for this language". Pure functions over page facts, so the matching is
tested without a library; `page_facts` reads the facts of a real project (the language and script the cascade resolved, #8276).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

FILE = "scoped-recipes.yaml"
#: The scope keys a rule may name. A rule names at least one; a folder is the narrowest, then a hand, then a script.
SCOPE_KEYS = ("language", "script", "hand", "folder_id")
_WEIGHT = {"language": 4, "script": 2, "hand": 3, "folder_id": 5}
NO_RECIPE = "no recipe for this language"


@dataclass(frozen=True)
class PageFacts:
    """What a page says about itself: its resolved language (a name) and script (ISO 15924), its hand, and the folders above it."""
    doc_id: str
    language: str | None = None
    script: str | None = None
    hand: str | None = None
    folders: tuple[str, ...] = ()


@dataclass
class Assignment:
    by_recipe: dict[str, list[str]] = field(default_factory=dict)  # recipe id -> page ids
    unmatched: list[str] = field(default_factory=list)  # pages that use the default recipe
    why: dict[str, str] = field(default_factory=dict)  # page id -> the sentence that says which recipe applies and why


def _norm(value: str | None) -> str:
    return (value or "").strip().casefold()


def check_entries(entries: Any) -> list[dict[str, Any]]:
    """The recipes as a list of `{id, name, scope, recipe}`, or ValueError naming the first thing wrong. Never repairs."""
    if not isinstance(entries, list):
        raise ValueError("the project's scoped recipes are a list")
    seen: set[str] = set()
    for e in entries:
        if not isinstance(e, dict) or not e.get("id") or not isinstance(e.get("recipe"), dict):
            raise ValueError("a scoped recipe has an id and a recipe")
        if e["id"] in seen:
            raise ValueError(f"two scoped recipes are called {e['id']!r}")
        seen.add(e["id"])
        scope = e.get("scope")
        if not isinstance(scope, dict) or not {k for k, v in scope.items() if v}:
            raise ValueError(f"{e['id']}: a scope names a language, a script, a hand or a folder")
        if unknown := sorted(set(scope) - set(SCOPE_KEYS)):
            raise ValueError(f"{e['id']}: a scope cannot name {', '.join(unknown)}")
    return entries


def read(library: Path) -> dict[str, Any]:
    """`{recipes: [...], pins: {page id: recipe id}}`; empty for a project with none. A file that cannot be read is an error."""
    import yaml

    path = Path(library) / "recipe" / FILE
    if not path.is_file():
        return {"recipes": [], "pins": {}}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out = {"recipes": check_entries(raw.get("recipes") or []), "pins": dict(raw.get("pins") or {})}
    _check_pins(out)
    return out


def write(library: Path, recipes: list[dict[str, Any]], pins: dict[str, str] | None = None) -> None:
    from fichero_server.recipes.project import _write_yaml
    from fichero_server.recipes.recipe import _walk_forbidden

    value = {"recipes": check_entries(recipes), "pins": dict(pins or {})}
    _check_pins(value)
    problems: list[str] = []
    for e in value["recipes"]:  # the recipes are data; a scope names only the four keys `check_entries` allows
        _walk_forbidden(e["recipe"], f"scoped.{e['id']}.", "", problems)
    if problems:
        raise ValueError("; ".join(problems))
    _write_yaml(Path(library) / "recipe" / FILE, value)


def _check_pins(value: dict[str, Any]) -> None:
    ids = {e["id"] for e in value["recipes"]}
    for page, recipe_id in value["pins"].items():
        if recipe_id not in ids:
            raise ValueError(f"page {page} is set to the recipe {recipe_id!r}, which this project does not have")


def _matches(scope: dict[str, Any], page: PageFacts) -> bool:
    for key, want in scope.items():
        if not want:
            continue
        if key == "folder_id":
            if want not in page.folders:
                return False
        elif _norm(getattr(page, key)) != _norm(want):
            return False
    return True


def specificity(scope: dict[str, Any]) -> int:
    return sum(_WEIGHT[k] for k, v in scope.items() if v)


def assign(pages: list[PageFacts], entries: list[dict[str, Any]], pins: dict[str, str] | None = None) -> Assignment:
    """Each page's recipe: its hand-set one, else the matching rule with the most specific scope (the earlier one when two are
    as specific), else none (the default recipe, listed apart)."""
    pins = pins or {}
    ranked = sorted(entries, key=lambda e: -specificity(e["scope"]))  # sorted is stable: the earlier of two equals stays first
    names = {e["id"]: e.get("name") or e["id"] for e in entries}
    out = Assignment()
    for page in pages:
        if (pinned := pins.get(page.doc_id)) is not None:
            if pinned not in names:
                raise ValueError(f"page {page.doc_id} is set to the recipe {pinned!r}, which this project does not have")
            out.by_recipe.setdefault(pinned, []).append(page.doc_id)
            out.why[page.doc_id] = f"{names[pinned]}: set by hand"
            continue
        hit = next((e for e in ranked if _matches(e["scope"], page)), None)
        if hit is None:
            out.unmatched.append(page.doc_id)
            out.why[page.doc_id] = f"{NO_RECIPE}" + (f" ({page.language})" if page.language else " (language not determined)")
            continue
        out.by_recipe.setdefault(hit["id"], []).append(page.doc_id)
        out.why[page.doc_id] = f"{names[hit['id']]}: the page is " + ", ".join(
            f"{k.replace('_id', '')} {hit['scope'][k]}" for k in SCOPE_KEYS if hit["scope"].get(k))
    return out


def plan_split(pages: list[PageFacts], entries: list[dict[str, Any]], pins: dict[str, str] | None = None, *,
               cost_of: Any = None) -> dict[str, Any]:
    """What a Start on a mixed set shows before it starts: how many pages go to each recipe, the cost where `cost_of(entry,
    page_ids)` says it (US$, or None), and the pages no recipe covers, which use the default one."""
    got = assign(pages, entries, pins)
    rows = [{"recipe_id": e["id"], "name": e.get("name") or e["id"], "scope": {k: v for k, v in e["scope"].items() if v},
             "pages": len(got.by_recipe.get(e["id"], [])), "page_ids": got.by_recipe.get(e["id"], []),
             "cost_usd": cost_of(e, got.by_recipe.get(e["id"], [])) if cost_of and got.by_recipe.get(e["id"]) else None}
            for e in entries]
    words = f"{len(pages)} pages: " + ", ".join(f"{r['pages']} to {r['name']}" for r in rows if r["pages"])
    if got.unmatched:
        words += (", " if rows and any(r["pages"] for r in rows) else "") + f"{len(got.unmatched)} to the project's own recipe ({NO_RECIPE})"
    return {"recipes": rows, "no_recipe": {"pages": len(got.unmatched), "page_ids": got.unmatched, "words": NO_RECIPE},
            "why": got.why, "words": words}


def origin(entry: dict[str, Any] | None, reader: str | None) -> dict[str, str | None]:
    """What a line records about where it came from: the recipe (None for the project's own) and the reader that made it."""
    return {"recipe_id": entry["id"] if entry else None, "recipe": (entry.get("name") or entry["id"]) if entry else None,
            "reader": reader}


def stamp_runs(runs: list[dict[str, Any]], entry: dict[str, Any] | None, page_ids: list[str]) -> list[dict[str, Any]]:
    """The runs of one recipe's plan, limited to its pages and tagged with their origin; each names the reader it carries."""
    return [{**r, "page_ids": list(page_ids), "origin": origin(entry, (r.get("config") or {}).get("model") or r.get("model"))}
            for r in runs]


def from_winner(base: dict[str, Any], table: dict[str, Any], card: Any, *, entry_id: str, scope: dict[str, str],
                name: str | None = None, now: str, granularity: str | None = None) -> dict[str, Any]:
    """A scoped recipe made from a comparison's winner: the project's recipe with the card's reader as the compared step's
    reader (`bakeoff.use_this`, which refuses a candidate not measured), kept for the pages `scope` names. Not saved."""
    from fichero_server.recipes.bakeoff import use_this

    entry = {"id": entry_id, "scope": {k: v for k, v in scope.items() if v},
             "recipe": use_this(base, table, card, scope="project", folder_id=None, now=now, granularity=granularity)}
    if name:
        entry["name"] = name
    check_entries([entry])
    return entry


def split_runs(own_runs: list[dict[str, Any]], pages: list[PageFacts], entries: list[dict[str, Any]],
               pins: dict[str, str] | None, plan_of: Any) -> list[dict[str, Any]]:
    """The runs of a Start over a mixed set: each scoped recipe's own plan (`plan_of(recipe)` -> runs) limited to its pages,
    and the project's own runs limited to the pages no recipe covers. With no scoped recipe the own runs are returned as they are."""
    if not entries:
        return own_runs
    got = assign(pages, entries, pins)
    out = stamp_runs(own_runs, None, got.unmatched) if got.unmatched else []
    for entry in entries:
        if ids := got.by_recipe.get(entry["id"]):
            out += stamp_runs(plan_of(entry["recipe"]), entry, ids)
    return out


def page_facts(db: Any, library: Path) -> list[PageFacts]:
    """The facts of every live page of the project, as the language and script cascades resolve them (#8276)."""
    from fichero_server.db.document_tree import live_tree
    from fichero_server.llm.language_policy import read_document_language, resolve_script
    from fichero_server.models import Document
    from fichero_server.models.source_declarations import canonical_language

    tree = live_tree(db)
    out = []
    for doc_id, node in tree.items():
        if node[1] not in ("file", "page"):
            continue
        doc = db.get(Document, doc_id)
        if doc is None:
            continue
        folders, parent = [], node[0]
        while parent is not None and parent not in folders:
            folders.append(parent)
            parent = tree[parent][0] if parent in tree else None
        meta = getattr(doc, "metadata", None) or {}
        out.append(PageFacts(doc_id, canonical_language(read_document_language(doc).language),
                             resolve_script(document=doc).language,
                             meta.get("hand") if isinstance(meta, dict) else None, tuple(folders)))
    return out


def own_pages(card: dict[str, Any], documents: list[str]) -> list[str]:
    """A scoped recipe's run covers its own pages alone (`card["page_ids"]`); any other run keeps the pages it has."""
    pages = card.get("page_ids")
    return documents if pages is None else [d for d in documents if d in set(pages)]
