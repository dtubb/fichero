"""A hop of a recipe's chain reads the hop before it, corrected, and goes out of date when that changes
(`processing.chain.a-hop-reads-the-hop-before`, owner rulings of 2026-12-19).

A hop's output is an artifact typed by its reading (the level it writes, or `translation`). It records what it was
made from in `data["derived_from"]` = `{artifact_id, revision}`. An artifact's `revision` is how many times a person has
corrected its text (`data["revision"]`, 0 when never). A correction marks every output made from it, and every output made
from those, `data["stale"]`; a stale output stays for inspection and does not count as done.
"""
from __future__ import annotations

from typing import Any

from fichero_server.recipes.answers import TRANSLATION_PREFIX


def independent_levels(asked: list[str]) -> list[str]:
    """The levels asked that read the page's own text (a translation does not: it reads the level before it)."""
    return [t for t in asked if not t.startswith(TRANSLATION_PREFIX)]


def predecessor_level(asked: list[str], target: str) -> str | None:
    """The level whose current reading a run reads before its call: a translation follows the last level asked (None when
    none was asked); a level reads the page's own text."""
    levels = independent_levels(asked)
    return levels[-1] if target.startswith(TRANSLATION_PREFIX) and levels else None


#: The jobs whose input is one particular predecessor's output: the page waits for that step alone.
CHAIN_HOPS = frozenset({"translate-transliterate-normalise"})


def hop_givers(card: dict, takes: list[list]) -> list[list]:
    """The steps a card is held for, per take: a chain hop is held by the step right before it that gives its input, never
    met by an earlier one (`processing.chain.a-hop-reads-the-hop-before`); any other card by every giver."""
    return [givers[-1:] for givers in takes] if card.get("job") in CHAIN_HOPS else takes


def revision_of(artifact: Any) -> int:
    return int((artifact.data or {}).get("revision") or 0)


def is_stale(artifact: Any) -> bool:
    return bool((artifact.data or {}).get("stale"))


def predecessor(db: Any, document_id: str, kind: str) -> Any | None:
    """The page's current reading of `kind` (its newest artifact of that type that is not out of date), as the person left it."""
    from fichero_server.models import Artifact

    rows = [a for a in db.query(Artifact, document_id=document_id, artifact_type=kind)
            if (a.content or "").strip() and not is_stale(a)]
    return max(rows, key=lambda a: a.created_at, default=None)


def record_source(db: Any, artifact_id: str, source: Any) -> None:
    """Note on a new output which reading, at which revision, it was made from."""
    from fichero_server.models import Artifact

    artifact = db.get(Artifact, artifact_id)
    if artifact is None:
        raise ValueError(f"the output {artifact_id} was not saved, so it cannot say what it was made from")
    artifact.data = {**(artifact.data or {}), "derived_from": {"artifact_id": source.id, "revision": revision_of(source)}}
    db.save(artifact)


def record_language(db: Any, artifact_id: str, language: str) -> None:
    """Note on a translation which language it is into: a reading into one language is not done for another."""
    from fichero_server.models import Artifact

    artifact = db.get(Artifact, artifact_id)
    artifact.data = {**(artifact.data or {}), "target_language": language}
    db.save(artifact)


def into_language(artifact: Any, language: str | None) -> bool:
    """The artifact answers a step into `language` (any, when the step names none)."""
    return language is None or (artifact.data or {}).get("target_language") == language


def edited(db: Any, artifact: Any, new_content: str) -> str:
    """The text to save: a changed text is a correction (`corrected`); an unchanged one is not."""
    if new_content != artifact.content:
        corrected(db, artifact, new_content)
    return new_content


def corrected(db: Any, artifact: Any, new_content: str) -> list[str]:
    """A person corrected `artifact`'s text: its revision goes up and everything made from it, transitively, is marked
    out of date. Returns the ids marked."""
    from fichero_server.models import Artifact

    artifact.data = {**(artifact.data or {}), "revision": revision_of(artifact) + 1}
    marked: list[str] = []
    frontier = [artifact]
    while frontier:
        source = frontier.pop()
        for child in db.query(Artifact, document_id=source.document_id):
            link = (child.data or {}).get("derived_from") or {}
            if link.get("artifact_id") != source.id or is_stale(child):
                continue
            child.data = {**(child.data or {}), "stale": {"because": source.id, "revision": revision_of(source)}}
            db.save(child)
            marked.append(child.id)
            frontier.append(child)
    return marked
