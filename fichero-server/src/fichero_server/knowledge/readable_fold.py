"""Folding the claims of an entry that state one fact into the first (#9155): a relation and its inverse."""
from __future__ import annotations

from fichero_server.knowledge._common import CANONICAL_VERBS
from fichero_server.knowledge.paragraph import _claim_object, _claim_subject, _claim_verb, _normalize
from fichero_server.models.knowledge import KnowledgeClaim


_INVERSE_RELATIONS = {"child_of": "parent_of", "parent_of": "child_of", "sibling_of": "sibling_of",
                      "married_to": "married_to", "descendant_of": "ancestor_of", "ancestor_of": "descendant_of"}


def _fact_key(claim: KnowledgeClaim) -> tuple[str, str, str, str | None]:
    """The fact a claim states: who, which relation (the canonical verb), what, in which language."""
    verb = _normalize(_claim_verb(claim) or "")
    subject = claim.subject_entity_id or _normalize(_claim_subject(claim) or "")
    return (subject, CANONICAL_VERBS.get(verb, verb.replace(" ", "_")), _normalize(_claim_object(claim) or ""), claim.source_languages[0] if claim.source_languages else None)


def merge_same_fact(claims: list[KnowledgeClaim], entity_id: str) -> tuple[list[KnowledgeClaim], dict[str, list[str]]]:
    """A relation and its inverse stated from the other side (`child_of` / `parent_of`, same dates) are one fact: the later folds into the first claim that says it, which the page entity speaks for when it
    can. (A repeat of one fact is already one unit, `_units`.) Returns the kept claims in their order and, per kept claim, the ids folded into it (never dropped:
    the sentence cites them)."""
    from fichero_server.knowledge.readable import _is_solo_claim  # readable imports this module
    kept: dict[tuple, KnowledgeClaim] = {}
    folded: dict[str, list[str]] = {}
    for claim in claims:
        _subject, verb, obj, language = _fact_key(claim)
        if not obj or _is_solo_claim(claim):
            kept[("solo", claim.id, "", None)] = claim
            continue
        inverse = _INVERSE_RELATIONS.get(verb)
        hit = None
        if inverse:  # the other side names the same two parties the other way round
            who, whom = _normalize(_claim_subject(claim) or ""), _normalize(_claim_object(claim) or "")
            hit = next((k for k, c in kept.items() if k[0] != "solo" and k[1] == inverse and k[3] == language
                        and _normalize(_claim_subject(c) or "") == whom and _normalize(_claim_object(c) or "") == who
                        and (c.time_start, c.time_end) == (claim.time_start, claim.time_end)), None)
        if hit is None:
            kept[(claim.id, verb, obj, language)] = claim
            continue
        first = kept[hit]
        if claim.subject_entity_id == entity_id and first.subject_entity_id != entity_id:
            kept[hit] = claim  # the page speaks for itself: its own side stays
            folded[claim.id] = [first.id, *folded.pop(first.id, [])]
        else:
            folded.setdefault(first.id, []).append(claim.id)
    return list(kept.values()), folded
