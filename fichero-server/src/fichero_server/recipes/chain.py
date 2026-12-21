"""A hop of a recipe's chain reads the hop before it, corrected, and goes out of date when that changes
(`processing.chain.a-hop-reads-the-hop-before`, owner rulings of 2026-12-19).

A hop's output is an artifact typed by its reading (the level it writes, or `translation`). It records what it was
made from in `data["derived_from"]` = `{artifact_id, revision}`. An artifact's `revision` is how many times a person has
corrected its text (`data["revision"]`, 0 when never). A correction marks every output made from it, and every output made
from those, `data["stale"]`; a stale output stays for inspection and does not count as done.
"""
from __future__ import annotations

from typing import Any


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


def corrected(db: Any, artifact: Any, new_content: str) -> list[str]:
    """A person corrected `artifact`'s text: its revision goes up and everything made from it, transitively, is marked
    out of date. Returns the ids marked."""
    from fichero_server.models import Artifact

    if new_content == artifact.content:
        return []
    artifact.content = new_content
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


#: The jobs whose input is one particular predecessor's output: the page waits for that step alone
#: (`processing.chain.a-hop-reads-the-hop-before`).
CHAIN_HOPS = frozenset({"translate-transliterate-normalise"})


def held_by_the_step_before(card: dict, takes: list[list]) -> list[list]:
    """The givers a card's page is held for: a chain hop is held by the step right before it that gives its input, never
    met by an earlier one; any other card by every giver."""
    return [givers[-1:] for givers in takes] if card.get("job") in CHAIN_HOPS else takes
