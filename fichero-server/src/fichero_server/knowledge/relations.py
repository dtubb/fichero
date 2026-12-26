"""The closed relation vocabulary of a statement (`kg.statement.relation-and-object-are-not-span-fragments`, #8579).

A statement's relation is a short label from this list, kept next to the page's own words (`predicate_verb`); the
object is a noun phrase that does not repeat the relation. The list is data: the controlled verbs of
`knowledge/_common.py` plus the relations an account book or a deed needs. A relation a page needs and the list
lacks is added here, never invented by a model at write time.
"""

from __future__ import annotations

from fichero_server.knowledge._common import CANONICAL_VERBS, canonical_verb
from fichero_server.knowledge.svo_quality import _GROUNDING_STOPWORDS, MAX_VERB_WORDS, fold

#: Relations beyond the controlled verbs: the account-book and deed vocabulary.
EXTRA_RELATIONS = (
    "paid", "delivered", "owed", "gave", "lent", "borrowed", "charged", "sent", "bequeathed", "ordered",
    "authorized", "declared", "promised", "named", "attended", "lived_in", "worked_for", "accompanied",
    "died", "hosted",
)


#: Surface forms of the account-book and deed verbs (Spanish, Latin, Italian) and the relation each reads as.
RELATION_FORMS = {
    "firmó": "signed", "firmaron": "signed", "subscripsi": "signed", "firmò": "signed",
    "pagó": "paid", "pagaron": "paid", "solvit": "paid", "pagò": "paid",
    "entregó": "delivered", "entregaron": "delivered", "tradidit": "delivered", "consegnò": "delivered",
    "recibió": "received", "recibieron": "received", "accepit": "received", "ricevette": "received",
    "otorgó": "granted", "otorgaron": "granted", "concessit": "granted", "concesse": "granted",
    "vendió": "sold", "vendieron": "sold", "vendidit": "sold", "vendette": "sold",
    "compró": "bought", "compraron": "bought", "emit": "bought", "comprò": "bought",
    "murió": "died", "murieron": "died", "obiit": "died", "morì": "died",
    "debe": "owed", "debía": "owed", "debet": "owed", "deve": "owed",
}


def relation_vocabulary() -> tuple[str, ...]:
    """Every relation a statement may carry, sorted."""
    return tuple(sorted(set(CANONICAL_VERBS.values()) | set(EXTRA_RELATIONS)))


def relation_of(verb: str | None, relation: str | None = None) -> str | None:
    """The vocabulary relation of a statement: the label the model chose when it is in the list, else the
    controlled verb the page's verb maps to, else None (the statement has no relation)."""
    chosen = (relation or "").strip().lower()
    return chosen if chosen in relation_vocabulary() else canonical_verb(verb) or RELATION_FORMS.get((verb or "").strip().lower())


def relation_rejection(verb: str | None, obj: str | None) -> str | None:
    """Why a verb and object are a copied span rather than a relation and its object, else None."""
    words = (verb or "").split()
    if len(words) > MAX_VERB_WORDS:
        return f"verb is {len(words)} words — a span, not a relation (cap {MAX_VERB_WORDS})"
    if words and fold(words[-1]) in _GROUNDING_STOPWORDS:
        return f"verb {verb!r} ends in a function word — a cut span, not a relation"
    content = {t for t in fold(verb or "").split() if len(t) > 2 and t not in _GROUNDING_STOPWORDS}
    if content & set(fold(obj or "").split()):
        return f"object {obj!r} repeats the verb {verb!r} — the relation is not part of the object"
    return None
