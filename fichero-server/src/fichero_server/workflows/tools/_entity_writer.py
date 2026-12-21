"""Entity writer helpers for catalogue extractors.

Centralizes the upsert + claim save pattern so each extractor in
`extractors.py` doesn't reimplement it. Bridges structured-extraction
outputs (people, places, organizations, events, concepts) into the
existing knowledge-graph layer (`KnowledgeEntity`, `KnowledgeClaim`).

See `docs/contributor_manual/architecture/typed_entity_storage.md` §0 for the design and
`docs/superpowers/plans/2026-04-28-typed-entity-storage.md` for the
implementation plan (#728).
"""

from __future__ import annotations

import calendar
import copy
import logging
import re
import threading
import unicodedata
from contextvars import ContextVar, Token
from functools import lru_cache, wraps
from types import SimpleNamespace
from typing import Any, Optional

from fichero_server.db import Database
from fichero_server.knowledge._common import is_bare_is_a_copula
from fichero_server.knowledge.svo_quality import is_pronoun_subject
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.knowledge import (
    AttributionRole,
    AttributionStep,
    ClaimCurationState,
    ClaimSuppressionRule,
    ClaimSuppressionRuleAction,
    ClaimType,
    ClaimRelationType,
    EntityCurationState,
    EntityResolutionRule,
    EntityResolutionRuleType,
    EntityType,
    EvidenceBasis,
    EpistemicStatus,
    EvidentialDateRange,
    EvidentialPlace,
    GeoPoint,
    KnowledgeClaim,
    KnowledgeClaimLink,
    KnowledgeEntity,
    PlaceGeometryType,
    ProvenanceKind,
    QuotationKind,
    SourceSupport,
)

logger = logging.getLogger(__name__)

_ENTITY_UPSERT_LOCK = threading.RLock()


def _serialized_entity_upsert(func):
    """Run KnowledgeEntity dedup/update work through one process-local lane."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        with _ENTITY_UPSERT_LOCK:
            return func(*args, **kwargs)

    return wrapper


def _norm_rule_text(value: str | None) -> str:
    return " ".join(str(value or "").split()).strip().casefold()


def _matching_entity_resolution_rules(
    db: Database,
    canonical_name: str,
    entity_type: EntityType,
) -> list[EntityResolutionRule]:
    normalized_name = _norm_rule_text(canonical_name)
    held = _run_index()
    rules = [
        rule
        for rule in (held.resolution_rules(db) if held is not None else db.query(EntityResolutionRule))
        if _norm_rule_text(rule.match_canonical_name) == normalized_name
    ]
    matched = [
        rule
        for rule in rules
        if rule.match_entity_type is None or rule.match_entity_type == entity_type
    ]
    matched.sort(key=lambda rule: (rule.created_at, rule.id))
    return matched


def _apply_entity_resolution_rules(
    db: Database,
    canonical_name: str,
    entity_type: EntityType,
) -> tuple[str, EntityType] | None:
    current_name = canonical_name
    current_type = entity_type
    seen: set[tuple[str, str]] = set()

    for _ in range(8):
        loop_key = (_norm_rule_text(current_name), current_type.value)
        if loop_key in seen:
            logger.warning(
                "upsert_entity: not writing %r/%s after resolution-rule loop detected; suppressing due to suspected cycle/overflow",
                current_name,
                current_type.value,
            )
            return None
        seen.add(loop_key)

        rules = _matching_entity_resolution_rules(db, current_name, current_type)
        if not rules:
            return current_name, current_type

        suppress_rule = next(
            (rule for rule in rules if rule.rule_type == EntityResolutionRuleType.suppress),
            None,
        )
        if suppress_rule is not None:
            logger.info(
                "upsert_entity: suppressing %r/%s via rule %s",
                current_name,
                current_type.value,
                suppress_rule.id,
            )
            return None

        reclassify_rule = next(
            (
                rule
                for rule in rules
                if rule.rule_type == EntityResolutionRuleType.reclassify
                and rule.target_entity_type is not None
                and rule.target_entity_type != current_type
            ),
            None,
        )
        if reclassify_rule is not None:
            logger.info(
                "upsert_entity: reclassifying %r %s -> %s via rule %s",
                current_name,
                current_type.value,
                reclassify_rule.target_entity_type.value,
                reclassify_rule.id,
            )
            current_type = reclassify_rule.target_entity_type
            continue

        redirect_rule = next(
            (
                rule
                for rule in rules
                if rule.rule_type in {
                    EntityResolutionRuleType.merge_into,
                    EntityResolutionRuleType.alias,
                }
                and rule.target_canonical_name
            ),
            None,
        )
        if redirect_rule is not None:
            redirected_name = redirect_rule.target_canonical_name.strip()
            redirected_type = redirect_rule.target_entity_type or current_type
            logger.info(
                "upsert_entity: redirecting %r/%s -> %r/%s via rule %s",
                current_name,
                current_type.value,
                redirected_name,
                redirected_type.value,
                redirect_rule.id,
            )
            current_name = redirected_name
            current_type = redirected_type
            continue

        return current_name, current_type

    logger.warning(
        "upsert_entity: not writing %r/%s after resolution-rule iteration cap reached; suppressing due to suspected cycle/overflow",
        current_name,
        current_type.value,
    )
    return None

def _matching_claim_suppression_rules(
    db: Database,
    subject_canonical: str | None,
    predicate_verb: str | None,
    object_phrase: str | None,
    source_document_id: str | None = None,
) -> list[ClaimSuppressionRule]:
    subject_norm = _norm_rule_text(subject_canonical)
    predicate_norm = _norm_rule_text(predicate_verb)
    object_norm = _norm_rule_text(object_phrase)
    matches: list[ClaimSuppressionRule] = []
    held = _run_index()
    for rule in (held.claim_suppression_rules(db) if held is not None else db.all(ClaimSuppressionRule)):
        if rule.match_source_document_id and rule.match_source_document_id != source_document_id:
            continue
        if rule.match_subject_name and _norm_rule_text(rule.match_subject_name) != subject_norm:
            continue
        if rule.match_predicate_verb and _norm_rule_text(rule.match_predicate_verb) != predicate_norm:
            continue
        if rule.match_object_phrase and _norm_rule_text(rule.match_object_phrase) != object_norm:
            continue
        if rule.suppress_is_a_copulas and not is_bare_is_a_copula(predicate_verb, object_phrase):
            continue
        matches.append(rule)
    matches.sort(key=lambda rule: (rule.created_at, rule.id))
    return matches


def _effective_claim_suppression_action(
    rule: ClaimSuppressionRule,
    predicate_verb: str | None,
    object_phrase: str | None,
) -> ClaimSuppressionRuleAction:
    if rule.suppress_is_a_copulas and is_bare_is_a_copula(predicate_verb, object_phrase):
        return ClaimSuppressionRuleAction.demote
    return rule.action


def _claim_suppression_action(
    db: Database,
    subject_canonical: str | None,
    predicate_verb: str | None,
    object_phrase: str | None,
    source_document_id: str | None = None,
) -> ClaimSuppressionRuleAction | None:
    matched = _matching_claim_suppression_rules(
        db,
        subject_canonical=subject_canonical,
        predicate_verb=predicate_verb,
        object_phrase=object_phrase,
        source_document_id=source_document_id,
    )
    if not matched:
        return None

    actions = [
        _effective_claim_suppression_action(rule, predicate_verb, object_phrase)
        for rule in matched
    ]
    if ClaimSuppressionRuleAction.prune in actions:
        return ClaimSuppressionRuleAction.prune
    if ClaimSuppressionRuleAction.disable in actions:
        return ClaimSuppressionRuleAction.disable
    return ClaimSuppressionRuleAction.demote


# Admin-subdivision qualifier vocabulary (#1114 issue 2)
# ------------------------------------------------------
# Words that act as "type qualifiers" on a place name — adding or
# stripping them doesn't change which entity is referred to. "Chocó"
# vs "Chocó department" is the same entity; "Chocó" vs "Chocó River"
# is NOT (the river and the department are different things).
#
# Limited deliberately to political / administrative subdivisions so
# we don't accidentally collapse genuinely-distinct entities. Adding
# "river" / "mountain" / "sea" here would break that contract.
#
# Spanish equivalents because the corpus is heavily Hispano-American.
# Add other languages as the corpus extends.
_ADMIN_SUFFIXES = frozenset({
    # English
    "department", "province", "state", "region", "county", "district",
    "territory", "republic",
    # Spanish
    "departamento", "provincia", "región", "regional", "condado",
    "distrito", "territorio", "república",
})

_ADMIN_PREFIXES = frozenset({
    "the", "el", "la", "los", "las", "le", "les",
})


@lru_cache(maxsize=65536)  # #6236: called per stored entity per upsert
def _fold_accents(s: str) -> str:
    """Strip diacritics so "Peña" folds onto "Pena" (#1811).

    NFKD-decompose then drop the combining marks. Case is left to the
    caller (token helpers lowercase separately). Folding is deliberately
    accent-only — it does NOT transliterate (ñ→n is a side effect of
    decomposition, but ß/ø/đ that have no canonical decomposition are
    left intact rather than guessed at), keeping the transform lossless
    enough that distinct names ("Müller" vs "Mahler") don't collide.
    """
    decomposed = unicodedata.normalize("NFKD", s)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _tokenise_lower(s: str) -> list[str]:
    """Split a name into lowercase alphanumeric tokens."""
    cleaned = "".join(c if c.isalnum() or c.isspace() else " " for c in s.lower())
    return [tok for tok in cleaned.split() if tok]


@lru_cache(maxsize=65536)  # #6236: a tuple, so no caller can change the cached tokens
def _folded_tokens(s: str) -> tuple[str, ...]:
    return tuple(_tokenise_lower(_fold_accents(s)))


@lru_cache(maxsize=65536)  # #6236
def _match_tokens(s: str) -> frozenset[str]:
    """The fuzzy matcher's tokens: accent-folded, lowercased, punctuation as a space, three letters or more."""
    folded = _fold_accents(s.lower())
    cleaned = "".join(c if c.isalnum() or c.isspace() else " " for c in folded)
    return frozenset(tok for tok in cleaned.split() if len(tok) > 2)


def _core_name_tokens(name: str) -> set[str]:
    """Name tokens with leading/trailing DESCRIPTOR words removed.

    Survivor-rank promotes the token-superset name to canonical. Without this,
    a descriptor-polluted longer form ("indio Pablo García", 3 tokens) would
    out-rank the clean "Pablo García" (2 tokens) and become canonical. Stripping
    descriptors from BOTH sides first makes the two compare equal, so the clean
    form keeps the crown. Reuses spaCy's descriptor list so there is one source
    of truth (lazy import: avoids a knowledge<->workflows import cycle at load).
    """
    from fichero_server.knowledge.spacy_ner import _PERSON_DESCRIPTOR_STOPWORDS

    toks = _tokenise_lower(_fold_accents(name))
    lo, hi = 0, len(toks)
    while lo < hi and toks[lo] in _PERSON_DESCRIPTOR_STOPWORDS:
        lo += 1
    while hi > lo and toks[hi - 1] in _PERSON_DESCRIPTOR_STOPWORDS:
        hi -= 1
    core = toks[lo:hi]
    # All-descriptor (no real name token) — fall back to the raw tokens so an
    # accidental empty core can't make unrelated names compare "equal".
    return set(core or toks)


@lru_cache(maxsize=65536)  # #6236
def _normalized_match_key(name: str) -> str:
    """Conservative high-precision identity key for a name (#1811).

    Accent-fold, lowercase, strip punctuation/whitespace, drop leading
    articles and trailing admin-subdivision qualifiers, then re-join.
    Two names with the same key are the *same* entity for matching
    purposes — this captures accent variants ("Peña"/"Pena"), trailing
    punctuation ("San Pablo."), case, and article/qualifier noise
    ("the X"/"X department") without any fuzzy tolerance, so it never
    collapses genuinely distinct names ("San Pablo" vs "San Juan").
    """
    return " ".join(_strip_admin_qualifiers(_tokenise_lower(_fold_accents(name))))


def _normalized_claim_svo_key(
    subject: str | None,
    predicate: str | None,
    object_phrase: str | None,
) -> tuple[str, str, str] | None:
    """High-precision identity key for structured SVO claims (#1805).

    Mirrors the entity normalized key for each SVO component: accent-fold,
    case-fold, punctuation/whitespace folding, and article/admin-qualifier
    stripping. It deliberately does not translate or synonym-match; two
    claims collapse only when all three normalized components are identical.
    """
    parts = (
        _normalized_match_key(subject or ""),
        _normalized_match_key(predicate or ""),
        _normalized_match_key(object_phrase or ""),
    )
    return parts if all(parts) else None


def _strip_admin_qualifiers(tokens: list[str]) -> list[str]:
    """Drop leading articles ('the', 'el', 'la') and trailing
    administrative-subdivision words ('department', 'province').
    Returns the core entity tokens.
    """
    while tokens and tokens[0] in _ADMIN_PREFIXES:
        tokens = tokens[1:]
    while tokens and tokens[-1] in _ADMIN_SUFFIXES:
        tokens = tokens[:-1]
    return tokens


# Role / title / honorific / article words that, ALONE, name an office rather
# than a person. Superset of the speaker-title alternation in
# ``_SPEAKER_BEFORE_RE`` (~"alcalde|cabildo|notary|don|doña|señor|…"), extended
# with the Spanish-colonial roles the corpus is full of. Stored accent-folded
# and lowercased so they match ``_tokenise_lower(_fold_accents(name))``.
# svo-quality proved upsert_entity was creating "ALCALDE" and "EL SEÑOR JUEZ 20"
# as PERSON rows — a role with no human. The reject below fires only when EVERY
# token is one of these (or a bare number), so "el alcalde Pedro Nieto" keeps
# its real name and survives.
_PERSON_NONNAME_TOKENS = frozenset({
    # articles / connectors / anaphora ("el dicho X" = the aforesaid X)
    "the", "el", "la", "los", "las", "le", "les", "de", "del", "al", "y",
    "dicho", "dicha", "dichos", "dichas",
    # honorifics
    "don", "dona", "fray", "sor", "san", "santo", "santa",
    "senor", "senora", "senorita", "licenciado", "lic",
    "doctor", "dr", "bachiller", "maestre", "maestro",
    # roles / titles (speaker regex + corpus)
    "witness", "petitioner", "deponent", "scribe", "alcalde", "cabildo",
    "notary", "king", "queen", "viceroy", "judge", "priest", "presbyter",
    "juez", "gobernador", "governador", "escribano", "escrivano",
    "regidor", "corregidor", "alguacil", "capitan", "alferez", "sargento",
    "general", "teniente", "cacique", "principal", "indio", "india",
    "indios", "indias", "cura", "obispo", "encomendero", "senores",
})


def _is_role_only_person_name(name: str) -> bool:
    """True when a name is ONLY role/title/article/number tokens — no person.

    "ALCALDE", "EL SEÑOR JUEZ 20", "los señores" → True (office, not a human).
    "el alcalde Pedro Nieto", "Juan de Guzmán" → False (a real name token
    survives). Empty/unparseable names are NOT our reject (return False) — other
    guards own that.
    """
    tokens = _tokenise_lower(_fold_accents(name))
    if not tokens:
        return False
    return all(tok.isdigit() or tok in _PERSON_NONNAME_TOKENS for tok in tokens)


# Embedding auto-merge precision gate (#1907)
# -------------------------------------------
# A high e5-large cosine alone over-merges surface-distinct but
# semantically-similar names ("San Pablo" vs "San Juan" — both
# saint-name places land at ~0.93 cosine). Before honouring an
# embedding auto-merge we ALSO require a lexical agreement signal so
# the two surface forms actually look like the same name.
_AUTO_MERGE_LEXICAL_SEQ_FLOOR = 0.80
_AUTO_MERGE_MIN_SHARED_TOKENS = 2


def _significant_tokens(s: str) -> set[str]:
    """Accent-folded, lowercased tokens of length > 2 (drops generic
    short connectors like 'of'/'on'/'la' and single letters).
    """
    return {tok for tok in _tokenise_lower(_fold_accents(s)) if len(tok) > 2}


def _terminal_surname_diverges(a: str, b: str) -> bool:
    """Two multi-token names that share a leading run but END in a DIFFERENT
    surname are DIFFERENT people — the Spanish two-surname over-merge.

    "María García López" vs "María García Pérez" share a long prefix, which
    drives SequenceMatcher.ratio ~0.83 (over the fuzzy floor) AND embedding
    cosine high, so BOTH the auto-merge and the SequenceMatcher fallback would
    collapse two distinct people. This is the block, applied to both paths.

    Guarded against over-correction:
    * a whole-token SUBSET ("Juan" ⊆ "Juan de la Cruz", "Daniel Mosquera" ⊆
      "Daniel Mosquera Lozano") is the SAME person at different completeness —
      never divergent;
    * a spelling VARIANT of the terminal surname ("Pérez"/"Peres", char
      similarity >= 0.7) is the same surname — never divergent.

    Only a genuinely DIFFERENT final surname (low similarity) after a shared
    given name diverges.
    """
    from difflib import SequenceMatcher

    ta = _folded_tokens(a)
    tb = _folded_tokens(b)
    # Person-name-SHAPED only: 2-4 tokens (given + up to two surnames, maybe a
    # particle). Longer strings are verbose event/concept paraphrases whose
    # terminal words legitimately differ while naming the same thing ("…Racial
    # Economic Exclusion" / "…Economic Marginalization"), so this guard must not
    # touch them — they are handled by the shared-content-token signal.
    if not (2 <= len(ta) <= 4 and 2 <= len(tb) <= 4):
        return False
    sa, sb = set(ta), set(tb)
    if sa <= sb or sb <= sa:
        return False  # subset — same person, more/less complete
    if ta[0] != tb[0]:
        return False  # they do not even share the given name
    if ta[-1] == tb[-1]:
        return False  # same terminal surname
    if SequenceMatcher(None, ta[-1], tb[-1]).ratio() >= 0.7:
        return False  # a spelling variant of the same surname, not a new one
    return True


def _lexical_agreement(name_a: str, name_b: str) -> bool:
    """Precision gate for embedding auto-merge (#1907).

    Returns True only when the two surface forms agree lexically — via
    EITHER signal:

    - **High SequenceMatcher ratio** on accent-folded forms — catches
      accent / spacing variants of the *same* name ("Bogotá"/"Bogota"
      → 1.0, "San Pablo"/"San Pabloo" → ~0.94).
    - **>= 2 shared significant tokens** — catches verbose paraphrases
      that share content words ("Narrator's Account of Racial Economic
      Exclusion" / "Narrator's Monologue on Race and Economic
      Marginalization" share {narrator, economic}).

    Surface-distinct names that merely share a single generic token
    ("San Pablo" vs "San Juan" — only "san" in common, seq ratio
    ~0.59) fail BOTH signals and are therefore NOT auto-merged on
    embedding cosine alone; they route to the human review queue.
    """
    from difflib import SequenceMatcher

    # A divergent terminal surname is a different person — never let embedding
    # cosine auto-merge them, even though the shared prefix agrees lexically.
    if _terminal_surname_diverges(name_a, name_b):
        return False

    folded_a = _fold_accents(name_a.lower())
    folded_b = _fold_accents(name_b.lower())
    if SequenceMatcher(None, folded_a, folded_b).ratio() >= _AUTO_MERGE_LEXICAL_SEQ_FLOOR:
        return True
    shared = _significant_tokens(name_a) & _significant_tokens(name_b)
    return len(shared) >= _AUTO_MERGE_MIN_SHARED_TOKENS


def _admin_qualifier_match(a: str, b: str) -> bool:
    """Return True when ``a`` and ``b`` reduce to the same non-empty
    core tokens after dropping leading articles and trailing
    admin-qualifier suffixes.

    Examples — match:
        "Chocó" ↔ "Chocó department"
        "the Cabildo" ↔ "Cabildo"
        "Province of Antioquia" ↔ "Antioquia"   (after future stem rule)
        "el Atrato" ↔ "Atrato"

    Examples — no match:
        "Chocó" ↔ "Chocó River"          (River isn't in the vocab)
        "Cauca" ↔ "Cauca Valley"         (Valley isn't admin)
        "Bogotá" ↔ "Bogotá District"     (District IS in vocab, OK)
        "Lima" ↔ "Lima"                   (different types still need
                                           upsert's type-conflict check;
                                           this is name-only)
    """
    # Accent-fold (#1811) so "Peña" / "Pena department" reduce to the
    # same core tokens. Folding happens here rather than in
    # `_tokenise_lower` so the tokeniser's surface-preserving contract
    # (used elsewhere) is unchanged.
    core_a = _strip_admin_qualifiers(_tokenise_lower(_fold_accents(a)))
    core_b = _strip_admin_qualifiers(_tokenise_lower(_fold_accents(b)))
    return bool(core_a) and core_a == core_b


def _source_authority_weight(db: Database, doc_id: str) -> float:
    """Return the source-authority weight for one source document."""
    from fichero_server.models import AUTHORITY_WEIGHTS, Document

    held = _run_index()
    if held is not None and doc_id in held.authority:  # one document read a run, not one a claim (#8220)
        return held.authority[doc_id]
    doc = db.get(Document, doc_id)
    if doc is None:
        _warn_missing_source_document(doc_id, context="source authority")
        return 1.0
    authority = getattr(doc.source_authority, "value", doc.source_authority)
    if not isinstance(authority, str):
        authority = "unknown"
    weight = AUTHORITY_WEIGHTS.get(authority, 1.0)
    if held is not None:
        held.authority[doc_id] = weight
    return weight


def _warn_missing_source_document(doc_id: str, *, context: str) -> None:
    logger.warning(
        "Missing source document %s while deriving %s; using no substitute document.",
        doc_id,
        context,
    )


def _weighted_corroboration_count(db: Database, source_ids: set[str]) -> float:
    """Sum authority weights for a claim's distinct source documents."""
    return sum(_source_authority_weight(db, doc_id) for doc_id in source_ids)


def _fuzzy_match_existing(
    existing: list[KnowledgeEntity],
    canonical_name: str,
    threshold: float = 0.78,
) -> Optional[KnowledgeEntity]:
    """Return the best fuzzy match for ``canonical_name`` among existing
    entities of the same type, or None if nothing scores above threshold.

    Handles two divergence patterns observed on per-page extraction (#897):
    - **Surface variation**: "Eugenio Córdoba" vs "Eugenio Cordoba" vs
      "E. Córdoba". Caught by SequenceMatcher token-set similarity.
    - **Rephrasing the same recurring scene as N events**: the LLM
      titles the same monologue differently per page ("Narrator's
      Account of Racial Economic Exclusion" / "Narrator's Monologue
      on Race and Economic Marginalization" / etc.). Caught by
      token-overlap on the noun phrase after stop-word removal.

    Threshold defaults to 0.78 — empirically separates the 6-event
    monologue cluster (~0.85 between any two) from genuinely distinct
    events ("Filing of the Petition" vs "Sale of the Estate" — 0.30).

    The match is a heuristic, not a knowledge-graph linker. For a real
    entity-resolution pipeline we'd swap in splink or dedupe.io with
    learned model weights (#897 follow-up).
    """
    from difflib import SequenceMatcher

    if not canonical_name or not existing:
        return None

    # Normalise: accent-fold (#1811), lower, drop punctuation. Token-set
    # similarity is more forgiving of reordering than raw
    # SequenceMatcher.ratio. Diacritic folding makes "Peña"/"Pena" and
    # "Bogotá"/"Bogota" score as identical instead of 0.75 (which fell
    # under the 0.78 threshold and silently created near-duplicates).
    def _single_token_suffix_noise_match(a: str, b: str) -> bool:
        tokens_a = _folded_tokens(a)
        tokens_b = _folded_tokens(b)
        if len(tokens_a) != 1 or len(tokens_b) != 1:
            return False
        left, right = tokens_a[0], tokens_b[0]
        shorter, longer = sorted((left, right), key=len)
        if len(shorter) < 5 or not longer.startswith(shorter):
            return False
        suffix = longer[len(shorter):]
        return 0 < len(suffix) <= 3 and longer.endswith(shorter[-1])

    # High-precision short-circuit: identical normalized identity key
    # (accent/case/punctuation/article/admin-qualifier folded) is a
    # guaranteed-safe merge — no fuzzy tolerance, so distinct names
    # can never collide here.
    needle_key = _normalized_match_key(canonical_name)
    if needle_key:
        for ent in existing:
            if _normalized_match_key(ent.canonical_name) == needle_key:
                return ent
            if _single_token_suffix_noise_match(
                canonical_name, ent.canonical_name
            ):
                return ent

    needle_tokens = _match_tokens(canonical_name)
    # #6236: one matcher for the needle, and its cheap upper bounds first: a candidate whose bound can't reach the
    # threshold or beat the best so far can't change the answer. The needle stays the FIRST sequence: ratio() is
    # not symmetric, and near the floor the order decides the proposal.
    matcher = SequenceMatcher(None, a=_fold_accents(canonical_name.lower()))

    best: tuple[float, Optional[KnowledgeEntity]] = (0.0, None)
    for ent in existing:
        # A different terminal surname after a shared given name is a different
        # person — never let the shared-prefix seq ratio merge them (Spanish
        # two-surname corpus). Skip the candidate, so a genuine variant elsewhere
        # can still win.
        if _terminal_surname_diverges(canonical_name, ent.canonical_name):
            continue
        # Two metrics, take the max so either signal can hit threshold.
        ent_tokens = _match_tokens(ent.canonical_name)
        if needle_tokens and ent_tokens:
            intersection = len(needle_tokens & ent_tokens)
            union = len(needle_tokens | ent_tokens)
            token_ratio = intersection / union if union else 0.0
        else:
            token_ratio = 0.0
        floor = max(token_ratio, best[0])
        matcher.set_seq2(_fold_accents(ent.canonical_name.lower()))
        if max(threshold, floor) > matcher.real_quick_ratio() or floor >= matcher.quick_ratio():
            seq_ratio = 0.0
        else:
            seq_ratio = matcher.ratio()
        score = max(seq_ratio, token_ratio)
        if score > best[0]:
            best = (score, ent)

    return best[1] if best[0] >= threshold else None


def _coerce_date_values(
    values: Optional[list[EvidentialDateRange | dict]],
) -> list[EvidentialDateRange]:
    return [
        value
        if isinstance(value, EvidentialDateRange)
        else EvidentialDateRange.model_validate(value)
        for value in values or []
    ]


def _coerce_place_values(
    values: Optional[list[EvidentialPlace | dict]],
) -> list[EvidentialPlace]:
    return [
        value
        if isinstance(value, EvidentialPlace)
        else EvidentialPlace.model_validate(value)
        for value in values or []
    ]


def _coerce_attribution_chain(
    values: Optional[list[AttributionStep | dict]],
) -> list[AttributionStep]:
    return [
        value
        if isinstance(value, AttributionStep)
        else AttributionStep.model_validate(value)
        for value in values or []
    ]


def _coerce_source_supports(
    values: Optional[list[SourceSupport | dict]],
) -> list[SourceSupport]:
    return [
        value
        if isinstance(value, SourceSupport)
        else SourceSupport.model_validate(value)
        for value in values or []
    ]


def _range_from_date_text(
    raw_value: object,
    *,
    basis: EvidenceBasis,
    source_document_id: str,
    source_page_label: Optional[str] = None,
    source_field: Optional[str] = None,
    source_excerpt: Optional[str] = None,
    source_char_start: Optional[int] = None,
    source_char_end: Optional[int] = None,
    rationale: Optional[str] = None,
) -> Optional[EvidentialDateRange]:
    """Convert common document/claim date strings to bounded ranges."""
    if raw_value is None:
        return None
    raw = str(raw_value).strip()
    if not raw:
        return None

    circa = bool(re.search(r"\b(ca\.?|circa|c\.)\b", raw, flags=re.IGNORECASE))
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", raw)
    if match:
        date = match.group(0)
        return EvidentialDateRange(
            start=date,
            end=date,
            circa=circa,
            precision="day",
            label=raw,
            basis=basis,
            source_document_id=source_document_id,
            source_page_label=source_page_label,
            source_field=source_field,
            source_excerpt=source_excerpt,
            source_char_start=source_char_start,
            source_char_end=source_char_end,
            rationale=rationale,
        )

    match = re.search(r"(\d{4})-(\d{2})", raw)
    if match:
        year, month = match.groups()
        try:
            last_day = calendar.monthrange(int(year), int(month))[1]
        except (ValueError, calendar.IllegalMonthError):
            return None  # "1624-13" is no month: no range rather than an invented one
        return EvidentialDateRange(
            start=f"{year}-{month}-01",
            end=f"{year}-{month}-{last_day:02d}",
            circa=circa,
            precision="month",
            label=raw,
            basis=basis,
            source_document_id=source_document_id,
            source_page_label=source_page_label,
            source_field=source_field,
            source_excerpt=source_excerpt,
            source_char_start=source_char_start,
            source_char_end=source_char_end,
            rationale=rationale,
        )

    match = re.search(r"\b(\d{4})\b", raw)
    if match:
        year = match.group(1)
        return EvidentialDateRange(
            start=f"{year}-01-01",
            end=f"{year}-12-31",
            circa=circa,
            precision="year",
            label=raw,
            basis=basis,
            source_document_id=source_document_id,
            source_page_label=source_page_label,
            source_field=source_field,
            source_excerpt=source_excerpt,
            source_char_start=source_char_start,
            source_char_end=source_char_end,
            rationale=rationale,
        )
    return None


def _metadata_value(metadata: dict, keys: tuple[str, ...]) -> tuple[object, str] | None:
    for key in keys:
        value = metadata.get(key)
        if value not in (None, ""):
            return value, key
    return None


def _first_source_date_anchor(
    db: Database,
    source_document_id: str,
) -> tuple[object, str] | None:
    from fichero_server.models import Document

    doc = db.get(Document, source_document_id)
    if doc is None:
        _warn_missing_source_document(source_document_id, context="evidential date")
        return None

    source_metadata = doc.source_metadata or {}
    if isinstance(source_metadata, dict):
        value = _metadata_value(
            source_metadata,
            ("issued", "created", "date", "year", "publication_date", "creation_date"),
        )
        if value is not None:
            raw, key = value
            return raw, f"source_metadata.{key}"

    for index, step in enumerate(doc.provenance_chain or []):
        if not isinstance(step, dict):
            continue
        action = str(step.get("action") or "").lower()
        if action in {"scanned", "accessed", "downloaded", "digitized", "digitised"}:
            continue
        if step.get("date") not in (None, ""):
            return step["date"], f"provenance_chain[{index}].date"

    return None


def _first_source_place_anchor(
    db: Database,
    source_document_id: str,
) -> tuple[object, str] | None:
    from fichero_server.models import Document

    doc = db.get(Document, source_document_id)
    if doc is None:
        _warn_missing_source_document(source_document_id, context="evidential place")
        return None

    for field_name, metadata in (
        ("source_metadata", doc.source_metadata or {}),
        ("metadata", doc.metadata or {}),
    ):
        if not isinstance(metadata, dict):
            continue
        value = _metadata_value(
            metadata,
            ("place", "location", "origin_place", "publication_place", "region"),
        )
        if value is not None:
            raw, key = value
            return raw, f"{field_name}.{key}"

    for index, step in enumerate(doc.provenance_chain or []):
        if isinstance(step, dict) and step.get("location") not in (None, ""):
            return step["location"], f"provenance_chain[{index}].location"

    return None


def _first_source_recorder_anchor(
    db: Database,
    source_document_id: str,
) -> tuple[str | None, str, str] | None:
    from fichero_server.models import Document

    doc = db.get(Document, source_document_id)
    if doc is None:
        _warn_missing_source_document(source_document_id, context="source recorder")
        return None

    for index, step in enumerate(doc.provenance_chain or []):
        if not isinstance(step, dict):
            continue
        action = str(step.get("action") or "").lower()
        if action in {"scanned", "accessed", "downloaded", "digitized", "digitised"}:
            continue
        actor = step.get("actor")
        label = action or step.get("label") or "source provenance"
        if actor or action:
            return (
                str(actor) if actor else None,
                str(label),
                f"provenance_chain[{index}]",
            )
    return None


def _build_attribution_chain(
    db: Database,
    *,
    speaker_name: Optional[str],
    source_document_id: str,
    source_page_label: Optional[str],
    source_excerpt: Optional[str],
    provider: Optional[str],
    model: Optional[str],
    explicit_chain: Optional[list[AttributionStep | dict]],
) -> list[AttributionStep]:
    chain = _coerce_attribution_chain(explicit_chain)
    if chain:
        return chain

    order = 0
    if speaker_name:
        chain.append(
            AttributionStep(
                role=AttributionRole.asserter,
                name=speaker_name,
                basis=EvidenceBasis.asserted,
                source_excerpt=source_excerpt,
                order=order,
            )
        )
        order += 1
    recorder = _first_source_recorder_anchor(db, source_document_id)
    if recorder is not None:
        name, label, source_field = recorder
        chain.append(
            AttributionStep(
                role=AttributionRole.recorder,
                name=name,
                label=label,
                basis=EvidenceBasis.source_anchored,
                source_field=source_field,
                order=order,
            )
        )
        order += 1
    chain.append(
        AttributionStep(
            role=AttributionRole.source_document,
            document_id=source_document_id,
            label=source_page_label,
            basis=EvidenceBasis.source_anchored,
            source_field="KnowledgeClaim.source_document_id",
            order=order,
        )
    )
    order += 1
    if provider or model:
        chain.append(
            AttributionStep(
                role=AttributionRole.extractor,
                name=provider,
                label=model,
                basis=EvidenceBasis.inferred,
                order=order,
            )
        )
    return chain


def derive_evidential_dimensions(
    db: Database,
    *,
    source_document_id: str,
    source_page_label: Optional[str],
    source_excerpt: Optional[str],
    source_char_start: Optional[int],
    source_char_end: Optional[int],
    source_anchor: Optional[SourceAnchor],
    confidence: Optional[float],
    asserted_date_values: Optional[list[EvidentialDateRange | dict]] = None,
    asserted_place_values: Optional[list[EvidentialPlace | dict]] = None,
    time_start: Optional[str] = None,
    time_end: Optional[str] = None,
    time_precision: Optional[str] = None,
    claim_location: Optional[str] = None,
    claim_geo: Optional[GeoPoint] = None,
    # HOW the point was established (#4668). Defaults to `asserted`, which is
    # right for the manual claim-create route: a person placing a pin IS the
    # assertion. A GEOCODED point must arrive as `inferred` — a gazetteer hit
    # is not evidence from the manuscript, it is an inference about a name the
    # manuscript contains, and the map draws that difference (open pin vs
    # solid). Defaulting it to asserted would let the archive claim a
    # precision it never had.
    claim_geo_basis: EvidenceBasis = EvidenceBasis.asserted,
    claim_geo_source: Optional[str] = None,
    attribution_chain: Optional[list[AttributionStep | dict]] = None,
    speaker_name: Optional[str] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> tuple[
    list[EvidentialDateRange],
    list[EvidentialPlace],
    list[AttributionStep],
    SourceSupport,
]:
    date_values = _coerce_date_values(asserted_date_values)
    if not date_values and (time_start or time_end):
        date_values.append(
            EvidentialDateRange(
                start=time_start,
                end=time_end or time_start,
                precision=time_precision,
                basis=EvidenceBasis.asserted,
                confidence=confidence,
                source_document_id=source_document_id,
                source_page_label=source_page_label,
                source_excerpt=source_excerpt,
                source_char_start=source_char_start,
                source_char_end=source_char_end,
            )
        )
    if not date_values:
        anchor = _first_source_date_anchor(db, source_document_id)
        if anchor is not None:
            raw, source_field = anchor
            date_value = _range_from_date_text(
                raw,
                basis=EvidenceBasis.source_anchored,
                source_document_id=source_document_id,
                source_page_label=source_page_label,
                source_field=source_field,
                source_excerpt=source_excerpt,
                rationale=(
                    "Claim text lacks an asserted date; bounded from source "
                    "document metadata."
                ),
            )
            if date_value is not None:
                date_value.open_start = True
                date_values.append(date_value)

    place_values = _coerce_place_values(asserted_place_values)
    if not place_values and claim_location:
        place_values.append(
            EvidentialPlace(
                label=claim_location,
                geometry_type=(
                    PlaceGeometryType.point if claim_geo else PlaceGeometryType.unknown
                ),
                lat=claim_geo.lat if claim_geo else None,
                lon=claim_geo.lon if claim_geo else None,
                precision_m=claim_geo.precision_m if claim_geo else None,
                basis=claim_geo_basis if claim_geo else EvidenceBasis.asserted,
                confidence=confidence,
                source_document_id=source_document_id,
                source_page_label=source_page_label,
                source_excerpt=source_excerpt,
                rationale=claim_geo_source,
                created_by=(
                    "geocoder"
                    if claim_geo is not None
                    and claim_geo_basis == EvidenceBasis.inferred
                    else "extractor"
                ),
            )
        )
    if not place_values:
        anchor = _first_source_place_anchor(db, source_document_id)
        if anchor is not None:
            raw, source_field = anchor
            label = str(raw).strip()
            if label:
                place_values.append(
                    EvidentialPlace(
                        label=label,
                        geometry_type=PlaceGeometryType.region,
                        basis=EvidenceBasis.source_anchored,
                        source_document_id=source_document_id,
                        source_page_label=source_page_label,
                        source_field=source_field,
                        source_excerpt=source_excerpt,
                        rationale=(
                            "Claim text lacks an asserted place; derived from "
                            "source document place metadata."
                        ),
                    )
                )

    chain = _build_attribution_chain(
        db,
        speaker_name=speaker_name,
        source_document_id=source_document_id,
        source_page_label=source_page_label,
        source_excerpt=source_excerpt,
        provider=provider,
        model=model,
        explicit_chain=attribution_chain,
    )
    support = SourceSupport(
        source_document_id=source_document_id,
        source_page_label=source_page_label,
        source_excerpt=source_excerpt,
        source_char_start=source_char_start,
        source_char_end=source_char_end,
        source_anchor=source_anchor,
        support_basis=EvidenceBasis.asserted,
        support_confidence=confidence,
        date_values=date_values,
        place_values=place_values,
        attribution_chain=chain,
    )
    return date_values, place_values, chain, support


def _same_structured_claim(a: KnowledgeClaim, b: KnowledgeClaim) -> bool:
    if set(a.entity_ids) != set(b.entity_ids):
        return False

    a_svo = (
        a.svo_subject or a.subject_canonical,
        a.svo_verb or a.predicate_canonical or a.predicate_verb,
        a.svo_object or a.object_phrase,
    )
    b_svo = (
        b.svo_subject or b.subject_canonical,
        b.svo_verb or b.predicate_canonical or b.predicate_verb,
        b.svo_object or b.object_phrase,
    )
    if all(a_svo) and all(b_svo):
        a_key = _normalized_claim_svo_key(*a_svo)
        b_key = _normalized_claim_svo_key(*b_svo)
        return a_key is not None and a_key == b_key

    from difflib import SequenceMatcher

    return SequenceMatcher(None, a.text, b.text).ratio() >= 0.92


def claim_identity_snapshot(claim: KnowledgeClaim) -> dict:
    """The fields dedup identifies a claim by, as a plain dict.

    Taken before a person edits a claim so the reading they corrected away
    from stays comparable against a later extraction (#4499). Plain JSON so it
    round-trips through ``metadata`` untouched.
    """
    return {
        "text": claim.text,
        "entity_ids": sorted(claim.entity_ids or []),
        "svo_subject": claim.svo_subject or claim.subject_canonical,
        "svo_verb": claim.svo_verb or claim.predicate_canonical or claim.predicate_verb,
        "svo_object": claim.svo_object or claim.object_phrase,
    }


def _matches_claim_identity(
    identity: dict,
    *,
    entity_ids: set[str],
    text: str,
    svo_subject: str | None,
    svo_verb: str | None,
    svo_object: str | None,
) -> bool:
    """Return True when an incoming save duplicates the reading in ``identity``.

    One comparison, shared by live-row dedup and the superseded-reading guard:
    two rules for "is this the same claim?" would eventually disagree, and the
    disagreement would show up as exactly the duplicate this guard exists to
    prevent.
    """
    if set(identity.get("entity_ids") or []) != entity_ids:
        return False

    incoming_key = _normalized_claim_svo_key(svo_subject, svo_verb, svo_object)
    prior_key = _normalized_claim_svo_key(
        identity.get("svo_subject"),
        identity.get("svo_verb"),
        identity.get("svo_object"),
    )
    if incoming_key is not None and prior_key is not None:
        return incoming_key == prior_key

    from difflib import SequenceMatcher

    return SequenceMatcher(None, identity.get("text") or "", text).ratio() >= 0.9


def attach_geocoded_places(
    db: Database,
    *,
    document_ids: list[str],
    points_by_name: dict[str, tuple[GeoPoint, str]],
    online: bool = False,
) -> dict[str, int]:
    """Put a run's geocoded points onto the claims that run produced (#4668).

    THE HOLE THIS FILLS. ``KnowledgeClaim.claim_geo`` is the field the map
    plots, and until now the only caller that ever set it was the manual
    claim-create route. ``extract_geo`` geocoded place names and returned the
    points as TOOL OUTPUT — nothing consumed them — so ``claim_geo`` was null
    for every extracted claim in every library, and MapKit surfaces that have
    worked since #1267 plotted an empty map over a corpus full of places.

    Two integrity rules, both non-negotiable for archival data:

    * The point lands as ``inferred``, never ``asserted``. A gazetteer hit is
      not evidence from the manuscript; it is an inference about a name the
      manuscript contains. The map renders that distinction as an open pin
      rather than a solid one, and a reader has no other way to discover that
      a confident-looking pin was a guess.
    * The row records WHICH geocoder resolved WHICH string. "Condoto" is
      ambiguous across countries; a coordinate with no provenance cannot be
      checked, corrected, or curated later.

    A claim that already carries a point is LEFT ALONE: a person's placement,
    or an earlier better-sourced one, outranks a fresh gazetteer lookup.

    Matching is on the claim's own location text — ``claim_location`` (set by
    the writer for location-typed subjects) or ``subject_canonical`` — folded
    for case and accents so "Popayán" and "popayan" are the same place. No
    fuzzy matching: a near-miss here pins a claim onto a different town.

    Returns ``{"updated": n, "already_placed": n, "unmatched_names": n}``.
    """
    from fichero_server.models.knowledge import KnowledgeClaim

    folded_points = {
        _normalized_match_key(name): (name, point, source)
        for name, (point, source) in points_by_name.items()
        if _normalized_match_key(name)
    }
    if not folded_points or not document_ids:
        return {"updated": 0, "already_placed": 0, "unmatched_names": len(points_by_name)}

    matched_keys: set[str] = set()
    placed_claim_ids: list[str] = []
    updated = 0
    already_placed = 0

    for document_id in document_ids:
        for claim in db.query(KnowledgeClaim, source_document_id=document_id):
            key = _normalized_match_key(
                claim.claim_location or claim.subject_canonical or ""
            )
            if not key or key not in folded_points:
                continue
            matched_keys.add(key)
            if claim.claim_geo is not None:
                # Already placed by someone who knew better than a lookup.
                already_placed += 1
                continue
            queried, point, source = folded_points[key]
            claim.claim_geo = point
            claim.claim_location = claim.claim_location or queried
            rationale = _geocode_rationale(queried, point, source, online=online)
            claim.place_values = [
                value
                for value in (claim.place_values or [])
                if _normalized_match_key(value.label) != key
            ] + [
                EvidentialPlace(
                    label=queried,
                    geometry_type=PlaceGeometryType.point,
                    lat=point.lat,
                    lon=point.lon,
                    precision_m=point.precision_m,
                    # INFERRED. See this function's docstring: the manuscript
                    # named a place, it did not give a coordinate.
                    basis=EvidenceBasis.inferred,
                    source_document_id=document_id,
                    source_page_label=claim.source_page_label,
                    rationale=rationale,
                    created_by="geocoder",
                )
            ]
            db.save(claim)
            placed_claim_ids.append(claim.id)
            updated += 1

    if placed_claim_ids:
        # The claims gained a place: announce it here, as `_write_kg_rows` does, so the
        # Knowledge Graph inspector and the map read them again (#4420, change-event seam).
        from fichero_server.workflows.tools._workflow_change_emit import emit_workflow_kg_changes_for_db

        emit_workflow_kg_changes_for_db(db, claim_ids=placed_claim_ids, document_ids=list(document_ids))

    return {
        "updated": updated,
        "already_placed": already_placed,
        "unmatched_names": len(folded_points) - len(matched_keys),
    }


def _geocode_rationale(
    queried: str, point: GeoPoint, source: str, *, online: bool
) -> str:
    """One sentence a reader can check the pin against.

    Names the string that was looked up and the service that answered — and,
    when the service returned its own label for the match, that label too:
    "Condoto" resolving to "Condoto, Chocó, Colombia" is a different fact from
    "Condoto" resolving to a Condoto somewhere else.
    """
    resolved = (point.place_name or "").strip()
    detail = (
        f' resolved to "{resolved}"'
        if resolved and _normalized_match_key(resolved) != _normalized_match_key(queried)
        else ""
    )
    return (
        f'Geocoded from the place name "{queried}" by the {source}{detail}. '
        "Not attested by the source; the manuscript names a place, not a "
        "coordinate."
    )


def _record_additional_attribution(
    claim: KnowledgeClaim,
    provider: str | None,
    model: str | None,
    *,
    source_document_id: str | None = None,
    source_page_label: str | None = None,
    source_char_start: int | None = None,
    source_char_end: int | None = None,
) -> None:
    """Name a second extractor that produced the same statement, AND where.

    The claim's own ``provider``/``model`` fields describe ONE run and cannot
    honestly describe two, which is why dedup used to refuse to merge across
    them — at the cost of a duplicate row per model. The list keeps the fact
    that both produced it without lying about which one the row came from.

    IT ALSO KEEPS THE ANCHOR (#4672). The first version recorded only a
    "provider/model" label, so a corroborating run's page and character span
    were discarded at the moment of merging: the row could say two models
    agreed and could not say where the second one read it. A corroboration you
    cannot follow back to a page is a count, not evidence — and this is the
    one field of the ontological layer that CANNOT be backfilled, because the
    anchor is gone the instant the merge drops it. Every run between the merge
    landing and this fix lost them permanently, which is why it is not waiting
    for the larger build.

    Idempotent on the label: re-running the same model adds nothing.
    """
    label = "/".join(part for part in ((provider or "").strip(), (model or "").strip()) if part)
    same_attribution = (claim.provider, claim.model) == (provider, model)
    # A run that agrees with the row in BOTH who and where has nothing to add;
    # that is the ordinary idempotent re-extraction. But the same model reading
    # the same statement on ANOTHER page is a second attestation, and the old
    # early-out discarded it on the strength of the label alone — which is how
    # a page-scoped miss that falls through to the document-scoped merge lost
    # its anchor without anyone noticing.
    same_place = (
        claim.source_document_id == source_document_id
        and claim.source_page_label == source_page_label
    )
    if same_attribution and same_place:
        return
    metadata = dict(claim.metadata or {})
    if label and not same_attribution:
        also = list(metadata.get("also_extracted_by") or [])
        if label not in also:
            also.append(label)
            metadata["also_extracted_by"] = sorted(also)

    corroboration = {
        key: value
        for key, value in (
            ("provider", (provider or "").strip() or None),
            ("model", (model or "").strip() or None),
            ("document_id", source_document_id),
            ("page_label", source_page_label),
            ("char_start", source_char_start),
            ("char_end", source_char_end),
        )
        if value is not None
    }
    corroborations = list(metadata.get("corroborations") or [])
    # Keyed on the whole record, not on the label: the SAME model reading the
    # same statement on a DIFFERENT page is a second attestation and the row
    # should say so, which a label-keyed list could never express.
    if corroboration not in corroborations:
        corroborations.append(corroboration)
        metadata["corroborations"] = corroborations
    claim.metadata = metadata


def _same_claim_identity(
    prior: KnowledgeClaim,
    *,
    entity_ids: set[str],
    text: str,
    svo_subject: str | None,
    svo_verb: str | None,
    svo_object: str | None,
) -> bool:
    """Return True when an incoming save would duplicate ``prior``."""
    return _matches_claim_identity(
        claim_identity_snapshot(prior),
        entity_ids=entity_ids,
        text=text,
        svo_subject=svo_subject,
        svo_verb=svo_verb,
        svo_object=svo_object,
    )


def _same_assertion_slot(
    identity: dict,
    *,
    entity_ids: set[str],
    svo_subject: str | None,
    svo_verb: str | None,
    svo_object: str | None,
) -> bool:
    """True when two readings answer the same question with different answers.

    Same entities, same subject, same verb — a different object. That is a
    genuine disagreement about one span ("firmado Ocampo" vs "firmado
    Osorio"), as distinct from an unrelated claim that happens to sit on the
    same page. Kept narrow on purpose: a wider rule would swallow new claims
    the extractor is right to add.
    """
    if set(identity.get("entity_ids") or []) != entity_ids:
        return False

    prior_subject = _normalized_match_key(identity.get("svo_subject") or "")
    prior_verb = _normalized_match_key(identity.get("svo_verb") or "")
    prior_object = _normalized_match_key(identity.get("svo_object") or "")
    incoming_subject = _normalized_match_key(svo_subject or "")
    incoming_verb = _normalized_match_key(svo_verb or "")
    incoming_object = _normalized_match_key(svo_object or "")

    if not all((prior_subject, prior_verb, prior_object)):
        return False
    if not all((incoming_subject, incoming_verb, incoming_object)):
        return False

    return (
        prior_subject == incoming_subject
        and prior_verb == incoming_verb
        and prior_object != incoming_object
    )


def _corrected_claim_for_incoming(
    db: Database,
    *,
    source_document_id: str,
    source_page_label: Optional[str],
    entity_ids: set[str],
    text: str,
    svo_subject: Optional[str],
    svo_verb: Optional[str],
    svo_object: Optional[str],
) -> tuple[KnowledgeClaim, str] | None:
    """Find the corrected claim an incoming extraction is really about (#4499).

    ``save_claim``'s ordinary dedup keys on the row's *current* text and SVO.
    The moment a person edits a claim, that key changes — so a re-extraction
    reproducing the pre-edit reading matches nothing, is filed as a new claim,
    and the correction ends up stored alongside the thing it corrected. The
    archive then asserts both readings of one span and records nothing about
    which one the historian rejected.

    So the comparison is made against the readings she corrected *away* from
    as well as the one the row now holds (:func:`superseded_identities`,
    written by the claim-patch route). Returns the claim plus one of:

    - ``"agrees"`` — the re-run reproduces her edit. Nothing to add; any
      standing disagreement no longer holds and is cleared.
    - ``"superseded"`` — the re-run reproduces a reading she rejected. Not
      re-added. This is not news: it is the same machine reading she already
      overruled once.
    - ``"conflict"`` — the re-run offers a *third* answer for the same span.
      Her value stands, the candidate is recorded beside it (#4415's shape) so
      the disagreement is surfaced rather than resolved behind her back.

    Deliberately not scoped by provider/model: a person's correction outranks
    every extractor, not merely the one that produced the row. Deliberately
    limited to rows carrying a superseded reading — i.e. rows actually edited
    — so this cannot suppress claims the extractor is right to add.
    """
    from fichero_server.workflows.curation_guard import (
        read_curation,
        superseded_identities,
    )

    candidates: list[tuple[KnowledgeClaim, list[dict]]] = []
    for prior in db.query(KnowledgeClaim, source_document_id=source_document_id):
        if (
            source_page_label
            and prior.source_page_label
            and prior.source_page_label != source_page_label
        ):
            continue
        history = superseded_identities(prior)
        if not history or not read_curation(prior).is_protected:
            continue
        candidates.append((prior, history))

    if not candidates:
        return None

    identity_kwargs = {
        "entity_ids": entity_ids,
        "svo_subject": svo_subject,
        "svo_verb": svo_verb,
        "svo_object": svo_object,
    }

    # Agreement and rejected-reading matches are both exact-identity answers,
    # so they are settled before any disagreement is declared: a row that both
    # matches one reading and differs on another is a match, not a conflict.
    for prior, _history in candidates:
        if _same_claim_identity(prior, text=text, **identity_kwargs):
            return prior, "agrees"

    for prior, history in candidates:
        for identity in history:
            if _matches_claim_identity(identity, text=text, **identity_kwargs):
                return prior, "superseded"

    for prior, history in candidates:
        current = claim_identity_snapshot(prior)
        if any(
            _same_assertion_slot(identity, **identity_kwargs)
            for identity in (current, *history)
        ):
            return prior, "conflict"

    return None


def _find_cross_source_canonical_claim(
    db: Database,
    claim: KnowledgeClaim,
) -> Optional[KnowledgeClaim]:
    """Find an existing claim from another source that this claim corroborates."""
    for prior in db.all(KnowledgeClaim):
        if prior.source_document_id == claim.source_document_id:
            continue
        if _same_structured_claim(prior, claim):
            return prior
    return None


#: Every scalar (single) entity-id-carrying field a claim has, besides
#: `entity_ids` itself -- shared with `entity_curation.py::merge_entities_impl`
#: (#4859) so the two repointing sites can never drift apart on which fields
#: exist. `object_entity_id` is the object's id set at write (#6756);
#: `object_phrase`/`svo_object` stay the object's text.
CLAIM_ENTITY_ID_FIELDS: tuple[str, ...] = (
    "subject_entity_id",
    "object_entity_id",
    "speaker_entity_id",
    "subject_of_inquiry_entity_id",
    "scribe_entity_id",
    "editor_entity_id",
)


def _repoint_claim_entity_references(
    db: Database,
    *,
    duplicate_ids: set[str],
    survivor_id: str,
) -> list[str]:
    """Replace duplicate entity references in claims before deleting rows."""
    if not duplicate_ids:
        return []

    repointed_claim_ids: list[str] = []

    for claim in db.query(KnowledgeClaim):
        changed = False

        old_ids = claim.entity_ids or []
        if any(entity_id in duplicate_ids for entity_id in old_ids):
            new_ids = [
                survivor_id if entity_id in duplicate_ids else entity_id
                for entity_id in old_ids
            ]
            seen: set[str] = set()
            claim.entity_ids = [
                entity_id
                for entity_id in new_ids
                if not (entity_id in seen or seen.add(entity_id))
            ]
            changed = True

        for field_name in CLAIM_ENTITY_ID_FIELDS:
            if getattr(claim, field_name, None) in duplicate_ids:
                setattr(claim, field_name, survivor_id)
                changed = True

        if changed:
            db.save(claim)
            repointed_claim_ids.append(claim.id)

    return repointed_claim_ids


def _support_key(
    support: SourceSupport,
) -> tuple[str, str | None, int | None, int | None]:
    return (
        support.source_document_id,
        support.source_page_label,
        support.source_char_start,
        support.source_char_end,
    )


def _merge_unique_by_id(existing: list, incoming: list) -> list:
    seen = {getattr(item, "id", None) for item in existing}
    merged = list(existing)
    for item in incoming:
        item_id = getattr(item, "id", None)
        if item_id not in seen:
            merged.append(item)
            seen.add(item_id)
    return merged


def _merge_corroborating_claim(
    db: Database,
    canonical: KnowledgeClaim,
    incoming: KnowledgeClaim,
) -> None:
    """Fold a cross-source duplicate into the canonical claim's support set."""
    existing_support_keys = {
        _support_key(support) for support in canonical.source_supports
    }
    for support in incoming.source_supports:
        if _support_key(support) not in existing_support_keys:
            canonical.source_supports.append(support)
            existing_support_keys.add(_support_key(support))

    source_ids = {
        canonical.source_document_id,
        incoming.source_document_id,
        *canonical.source_ids,
        *incoming.source_ids,
        *canonical.corroborating_source_ids,
        *incoming.corroborating_source_ids,
        *(support.source_document_id for support in canonical.source_supports),
    }
    canonical.source_ids = sorted(source_ids - {canonical.source_document_id})
    canonical.corroborating_source_ids = sorted(source_ids)
    canonical.corroboration_count = len(source_ids)
    canonical.weighted_corroboration_count = _weighted_corroboration_count(
        db,
        source_ids,
    )

    page_labels = {
        label
        for label in [
            canonical.source_page_label,
            incoming.source_page_label,
            *canonical.source_page_labels,
            *incoming.source_page_labels,
        ]
        if label
    }
    canonical.source_page_labels = sorted(page_labels)
    canonical.date_values = _merge_unique_by_id(canonical.date_values, incoming.date_values)
    canonical.place_values = _merge_unique_by_id(canonical.place_values, incoming.place_values)
    canonical.attribution_chain = _merge_unique_by_id(
        canonical.attribution_chain,
        incoming.attribution_chain,
    )
    db.save(canonical)

    link_id = f"corroborates:{canonical.id}:{incoming.source_document_id}"
    if db.get(KnowledgeClaimLink, link_id) is None:
        db.save(
            KnowledgeClaimLink(
                id=link_id,
                claim_id=canonical.id,
                related_claim_id=canonical.id,
                relation_type=ClaimRelationType.corroborates,
                **({} if incoming.confidence is None else {"link_quality": incoming.confidence}),
                evidence=incoming.source_excerpt,
                metadata={
                    "source_document_id": incoming.source_document_id,
                    "source_page_label": incoming.source_page_label,
                    "self_link": True,
                    "reason": "Canonical claim has an additional corroborating source support.",
                },
            )
        )


def _record_source_page(
    db: Database,
    entity: "KnowledgeEntity",
    source_document_id: Optional[str],
) -> None:
    """Append ``source_document_id`` to the entity's per-page scope (#1562).

    Idempotent: only persists when the id is truthy and not already present,
    so an existing entity accumulates each page it appears on without dupes.
    """
    if not source_document_id:
        return
    existing_ids = list(entity.source_document_ids or [])
    if source_document_id in existing_ids:
        return
    existing_ids.append(source_document_id)
    entity.source_document_ids = existing_ids
    db.save(entity)


def _row_of(db: Database, entity_id: str) -> Any:
    """The entity as the run's index holds it (names, type, merge pointer, pages, curation state), else the row read
    from the database: either answers the attributes a lookup reads."""
    held = _run_index()
    row = held.row(db, entity_id) if held is not None else None
    return row if row is not None else db.get(KnowledgeEntity, entity_id)


def _note_source_page(db: Database, row: Any, source_document_id: Optional[str]) -> None:
    """`_record_source_page` for an entity known by its row: the entity is read and written only when the page is new
    to it, which is once a page, not once a mention."""
    if not source_document_id or source_document_id in (row.source_document_ids or []):
        return
    entity = row if isinstance(row, KnowledgeEntity) else db.get(KnowledgeEntity, row.id)
    _record_source_page(db, entity, source_document_id)
    index_entity_written(entity)


class MergeChainError(RuntimeError):
    """A `merged_into_id` chain that cannot be followed to a live entity (#5079).

    Raised, never swallowed: a cycle (A -> B -> A) or a pointer at a row that no longer exists
    means the tombstones are corrupt, and quietly picking a survivor would attach claims to the
    wrong entity for as long as the data stays wrong.
    """


#: A merge chain this long is not a chain, it is a cycle the seen-set missed or runaway data.
_MAX_MERGE_CHAIN = 32


def follow_merge_chain(db: Database, entity_id: str) -> str:
    """The id of the LIVE entity `entity_id` was merged into, following `merged_into_id` however
    many hops (A merged into B merged into C -> C). Returns `entity_id` itself when it is not
    a tombstone. Raises `MergeChainError` on a cycle, a dangling pointer or a runaway chain.

    Deliberately not `api/routes/document/inspector.py::_resolve_canonical`, which does the
    same walk: that one lives in an API route module (a workflow writer must not import the API
    layer) and it BREAKS OUT of a cycle and returns an entity inside it, which is right for a
    read-only display and wrong for a write. If you unify them, keep the loud failure.
    """
    seen: list[str] = []
    current = entity_id
    for _ in range(_MAX_MERGE_CHAIN):
        entity = _row_of(db, current)  # the run's index answers when it has the row, the database when it does not
        if entity is None:
            raise MergeChainError(
                f"entity {current!r} does not exist (merge chain from {entity_id!r}: {seen + [current]})"
            )
        if not entity.merged_into_id:
            return current
        seen.append(current)
        if entity.merged_into_id in seen:
            raise MergeChainError(
                f"merge cycle from {entity_id!r}: {seen + [entity.merged_into_id]}"
            )
        current = entity.merged_into_id
    raise MergeChainError(f"merge chain from {entity_id!r} is longer than {_MAX_MERGE_CHAIN}: {seen}")


def run_attribution(provider: Optional[str], model: Optional[str], run_id: Optional[str],
                    document_id: Optional[str] = None) -> dict:
    """The `extractor` entry a model run writes on what it finds; `document_id`: the page it found it on, so a page's
    names can be told from the same name's other pages (`recipes.done.pages_with_names`, #6127)."""
    from fichero_server.core.timeutil import utc_now

    return {"role": "extractor", "name": provider, "label": model, "run_id": run_id, "basis": "inferred",
            "document_id": document_id, "at": utc_now().isoformat()}


# =============================================================================
# The run's index of entities (#8220)
# =============================================================================
# A mention used to read every same-type entity (names, aliases) and every resolution rule from the database and
# derive their normalized names again, so a page of N names cost N whole-table reads. During a run the writers keep one
# index in memory instead: read on first use, then updated by each entity the writers insert, rename or delete, so it
# answers as the scan would. It lasts one run (`begin_run_index` ... `end_run_index`) and is dropped with it; outside a
# run, each mention builds a one-off index, which is the old scan. A resolution rule or an entity another process
# changes during the run is seen from the next run.

_RUN_INDEX: ContextVar["RunIndex | None"] = ContextVar("entity_run_index", default=None)


def begin_run_index() -> Token:
    """Start the run's entity index; the caller hands the token to `end_run_index` when the run ends."""
    return _RUN_INDEX.set(RunIndex())


def end_run_index(token: Token) -> None:
    _RUN_INDEX.reset(token)


def _run_index() -> "RunIndex | None":
    return _RUN_INDEX.get()


class _TypeIndex:
    """The live (not merged away) entities of one type, in the order the database gave them, and the first of them
    that answers to each normalized name."""

    def __init__(self, rows: list[SimpleNamespace]) -> None:
        from fichero_server.knowledge.dedupe import normalize_name
        from fichero_server.models.knowledge import derived_aliases

        self._normalize, self._derive = normalize_name, derived_aliases
        self.rows: dict[str, SimpleNamespace] = {}
        self._order: dict[str, int] = {}
        self._owner: dict[str, str] = {}  # normalized name -> id of the first row (in order) that has it
        self._next = 0
        for row in rows:
            if row.merged_into_id is None:
                self.put(row)

    def put(self, row: SimpleNamespace) -> None:
        """Add a row, or replace its names with `row`'s (it keeps its place in the order)."""
        row.raw_aliases = list(row.aliases)  # as stored: what a name is "already one of" (the derived forms are for matching)
        row.aliases = self._derive(row.aliases, row.names, row.canonical_name)
        if row.id not in self.rows:
            self._order[row.id] = self._next
            self._next += 1
        else:
            self._forget_keys(row.id)
        self.rows[row.id] = row
        for name in (row.canonical_name, *row.aliases):
            key = self._normalize(name)
            owner = self._owner.get(key)
            if owner is None or self._order[row.id] < self._order[owner]:
                self._owner[key] = row.id

    def drop(self, entity_id: str) -> None:
        if entity_id in self.rows:
            self._forget_keys(entity_id)
            del self.rows[entity_id]
            del self._order[entity_id]

    def _forget_keys(self, entity_id: str) -> None:
        gone = [key for key, owner in self._owner.items() if owner == entity_id]
        for key in gone:
            del self._owner[key]
        if gone:  # a later row that has the name now owns it
            wanted = set(gone)
            for row in sorted((r for r in self.rows.values() if r.id != entity_id), key=lambda r: self._order[r.id]):
                for name in (row.canonical_name, *row.aliases):
                    key = self._normalize(name)
                    if key in wanted and key not in self._owner:
                        self._owner[key] = row.id

    def first_with(self, key: str) -> SimpleNamespace | None:
        owner = self._owner.get(key)
        return self.rows[owner] if owner is not None else None


_ROW_FIELDS = ["id", "canonical_name", "entity_type", "aliases", "names", "merged_into_id", "source_document_ids",
               "curation_state"]


def _names_row(entity: Any) -> SimpleNamespace:
    return SimpleNamespace(id=entity.id, canonical_name=entity.canonical_name, entity_type=entity.entity_type,
                           aliases=list(entity.aliases or []), names=entity.names, merged_into_id=entity.merged_into_id,
                           source_document_ids=list(entity.source_document_ids or []),
                           curation_state=entity.curation_state)


def _is_rejected(row: Any) -> bool:
    return str(getattr(row.curation_state, "value", row.curation_state)) == EntityCurationState.rejected.value


class RunIndex:
    """What the writers read from the database once a run: every entity's names, type, merge pointer, pages and curation
    state (merged-away rows too, so a lookup answers as the query would), and the resolution rules."""

    def __init__(self) -> None:
        self._rows: dict[str, SimpleNamespace] | None = None  # every entity, in the order the database gave them
        self._order: dict[str, int] = {}
        self._by_name: dict[str, list[str]] = {}  # canonical_name -> ids having it, in that order
        self._next = 0
        self._types: dict[str, _TypeIndex] = {}
        self._rules: list | None = None
        self._claim_rules: list | None = None
        self.authority: dict[str, float] = {}  # document id -> source-authority weight

    @staticmethod
    def _type_key(entity_type: Any) -> str:
        return str(getattr(entity_type, "value", entity_type))

    def _load(self, db: Database) -> dict[str, SimpleNamespace]:
        if self._rows is None:
            self._rows = {}
            for row in db.query_fields(KnowledgeEntity, _ROW_FIELDS):
                self._add(row)
        return self._rows

    def _add(self, row: SimpleNamespace) -> None:
        if row.id not in self._rows:
            self._order[row.id] = self._next
            self._next += 1
        self._rows[row.id] = row
        self._by_name.setdefault(row.canonical_name, []).append(row.id)
        self._by_name[row.canonical_name].sort(key=self._order.__getitem__)

    def _unname(self, row: SimpleNamespace) -> None:
        ids = self._by_name.get(row.canonical_name, [])
        if row.id in ids:
            ids.remove(row.id)
            if not ids:
                del self._by_name[row.canonical_name]

    def row(self, db: Database, entity_id: str) -> SimpleNamespace | None:
        """The entity's row, or None when the run has not seen it (the caller reads the database then)."""
        return self._load(db).get(entity_id)

    def first_named(self, db: Database, canonical_name: str, entity_type: Any = None) -> SimpleNamespace | None:
        """What `db.query(KnowledgeEntity, canonical_name=..., [entity_type=...])[0]` answers: the first row, merged-away
        rows included."""
        rows = self._load(db)
        for entity_id in self._by_name.get(canonical_name, ()):
            if entity_type is None or self._type_key(rows[entity_id].entity_type) == self._type_key(entity_type):
                return rows[entity_id]
        return None

    def of_type(self, db: Database, entity_type: Any) -> _TypeIndex:
        key = self._type_key(entity_type)
        if key not in self._types:
            self._types[key] = _TypeIndex([copy.copy(row) for row in self._load(db).values()
                                           if self._type_key(row.entity_type) == key])
        return self._types[key]

    def resolution_rules(self, db: Database) -> list:
        if self._rules is None:
            self._rules = list(db.query(EntityResolutionRule))
        return self._rules

    def claim_suppression_rules(self, db: Database) -> list:
        if self._claim_rules is None:
            self._claim_rules = list(db.all(ClaimSuppressionRule))
        return self._claim_rules

    def entity_written(self, entity: Any) -> None:
        """An entity the writers inserted or changed: its row, and its names in its type's index, as they are now."""
        if self._rows is not None:
            old = self._rows.get(entity.id)
            if old is not None:
                self._unname(old)
            self._add(_names_row(entity))
        for key, index in self._types.items():
            if key != self._type_key(entity.entity_type):
                index.drop(entity.id)
        index = self._types.get(self._type_key(entity.entity_type))
        if index is not None:
            if entity.merged_into_id is None:
                index.put(_names_row(entity))
            else:
                index.drop(entity.id)

    def entity_removed(self, entity_id: str) -> None:
        if self._rows is not None and entity_id in self._rows:
            self._unname(self._rows.pop(entity_id))
            del self._order[entity_id]
        for index in self._types.values():
            index.drop(entity_id)


def _type_index_from_db(db: Database, entity_type: Any) -> _TypeIndex:
    # Only the names of every same-type row: reading each whole (its mentions and all) cost a page most of its
    # time (#6236).
    return _TypeIndex(db.query_fields(KnowledgeEntity, _ROW_FIELDS, entity_type=entity_type))


def _entities_of_type(db: Database, entity_type: Any) -> _TypeIndex:
    held = _run_index()
    return held.of_type(db, entity_type) if held is not None else _type_index_from_db(db, entity_type)


def index_entity_written(entity: Any) -> None:
    """For a writer elsewhere in a run that changed an entity (renamed, merged away): the run's index follows."""
    held = _run_index()
    if held is not None:
        held.entity_written(entity)


def upsert_entity(
    db: Database,
    canonical_name: str,
    entity_type: EntityType,
    aliases: Optional[list[str]] = None,
    description: Optional[str] = None,
    source_document_id: Optional[str] = None,
    asserted_by: Optional[dict] = None,
) -> str | None:
    """`_upsert_entity_matched`, with the answer resolved to the LIVE entity (#5079).

    Every match path (exact name, type-conflict, admin qualifier, embedding, fuzzy) can land on a
    row that was merged away: the merge leaves the absorbed entity as a tombstone, and a mention of
    its old spelling matches it. Returning the tombstone's id attached the new claim to an entity
    nobody sees. Resolving here, at the one door, covers every path instead of patching each.
    """
    entity_id = _upsert_entity_matched(
        db,
        canonical_name,
        entity_type,
        aliases=aliases,
        description=description,
        source_document_id=source_document_id,
    )
    if not entity_id:
        return None
    live_id = follow_merge_chain(db, entity_id)
    # #5072: rejecting an entity says "this is not a real one". A re-import that matched it attached
    # new claims to it anyway; the mention is dropped, as a suppress rule drops one.
    live = _row_of(db, live_id)
    if live is not None and _is_rejected(live):
        return None
    if live is not None and asserted_by:
        entity = live if isinstance(live, KnowledgeEntity) else db.get(KnowledgeEntity, live_id)
        if entity.add_attribution(asserted_by):
            db.save(entity)
            index_entity_written(entity)
    return live_id


@_serialized_entity_upsert
def _upsert_entity_matched(
    db: Database,
    canonical_name: str,
    entity_type: EntityType,
    aliases: Optional[list[str]] = None,
    description: Optional[str] = None,
    source_document_id: Optional[str] = None,
) -> str | None:
    """Look up entity by ``(canonical_name, entity_type)``; create if missing.

    Three-stage match (#897 → #899 Phase B):
    1. Exact ``(canonical_name, entity_type)`` lookup — covers stable
       names like "Eugenio Córdoba" repeated across pages.
    2. **Embedding cosine** via LanceDB (`kg.entity_vectors`) over
       same-type entities. Catches semantic divergence in noun
       phrases ("Racial Economic Exclusion" vs "Race and Economic
       Marginalization") that pure SequenceMatcher misses. Cosine
       >= 0.92 → auto-merge ONLY IF a lexical-agreement precision
       gate also passes (#1907 — otherwise routed to review so
       "San Pablo"/"San Juan" don't collapse); 0.75–0.92 → logged
       for the review gate (#377); <0.75 → fall through.
    3. SequenceMatcher fallback for the case where vectors aren't
       available yet (table empty, model failed to load, etc.). Keeps
       the 0.0.2 behaviour as a floor.

    On a successful merge (#2 or #3), the new ``canonical_name`` and
    ``aliases`` fold into the existing entity's ``aliases``. On a
    create, the new entity is indexed in LanceDB so future lookups
    can find it.

    Returns the entity ID. Idempotent on the exact path; the fuzzy
    paths preserve surface-form evidence via the aliases list.
    """
    # A pronoun is not an entity (#4666). Stage-1 NER emits "they" / "ellos" /
    # "nosotros" from pages it cannot read, and an entity row by that name
    # matches every document, anchors nothing, and shows up as the subject of
    # nearly every statement in the browser. Rejected here, at the single door
    # every extractor writes through, rather than in each of them.
    if is_pronoun_subject(canonical_name):
        logger.info(
            "upsert_entity: rejected pronoun entity %r (%s) — names no one (#4666)",
            canonical_name,
            entity_type,
        )
        return None

    # A bare role or title is not a person (svo-quality). Both the spaCy and LLM
    # tiers emit "ALCALDE" / "EL SEÑOR JUEZ 20" as PERSON entities — an office
    # with no human — which then anchor statements to the office. Rejected here,
    # at the one door every extractor writes through, for both tiers. A role
    # FOLLOWED by a real name ("el alcalde Pedro Nieto") keeps a non-role token
    # and survives.
    _type_val = entity_type.value if hasattr(entity_type, "value") else str(entity_type)
    if _type_val == "person" and _is_role_only_person_name(canonical_name):
        logger.info(
            "upsert_entity: rejected role-only person %r — a title, not a name (svo-quality)",
            canonical_name,
        )
        return None

    resolved = _apply_entity_resolution_rules(db, canonical_name, entity_type)
    if resolved is None:
        return None
    canonical_name, entity_type = resolved

    held = _run_index()
    if held is not None:  # the run's index answers as the query does: first row in database order, merged-away rows included
        existing = held.first_named(db, canonical_name, entity_type)
    else:
        found = db.query(KnowledgeEntity, canonical_name=canonical_name, entity_type=entity_type)
        existing = found[0] if found else None
    if existing is not None:
        _note_source_page(db, existing, source_document_id)  # #1562
        return existing.id

    # Stage 1.5 — Type-conflict detector (#1114 issue 1)
    # ----------------------------------------------------
    # The exact lookup keys on (canonical_name, entity_type), so
    # "Atrató River" entered first as `concept` and then later as
    # `location` produced two rows. For a deduplicated KG, a river
    # is a `location`; the `concept` row is the catchall the LLM
    # falls back to when section classification fails.
    #
    # Detection: if any other-type row exists with the same canonical
    # name, decide whether to:
    #   (a) promote the existing row's type if it's the catchall
    #       `concept` and the new claim names a more specific type
    #       (person / location / organization / event), OR
    #   (b) leave both rows and log a warning — type ambiguity that
    #       might be legitimate (e.g., "Mexico City" the location vs
    #       an event titled "Mexico City").
    #
    # We intentionally don't auto-merge in case (b); a false-positive
    # cross-type merge would silently collapse distinct entities and
    # users would have no audit trail. The warning + a review-queue
    # candidate row (see future work) is the safer path.
    if held is not None:
        prior = held.first_named(db, canonical_name)
    else:
        other_type = db.query(KnowledgeEntity, canonical_name=canonical_name)
        prior = other_type[0] if other_type else None
    if prior is not None:
        prior_type_val = (
            prior.entity_type.value
            if hasattr(prior.entity_type, "value")
            else str(prior.entity_type)
        )
        new_type_val = (
            entity_type.value
            if hasattr(entity_type, "value")
            else str(entity_type)
        )
        # `concept` is the catchall — promote to the more specific type.
        if prior_type_val == "concept" and new_type_val != "concept":
            logger.info(
                "upsert_entity: type-conflict promotion %r %s → %s (#1114)",
                canonical_name, prior_type_val, new_type_val,
            )
            promoted = prior if isinstance(prior, KnowledgeEntity) else db.get(KnowledgeEntity, prior.id)
            promoted.entity_type = entity_type
            db.save(promoted)
            index_entity_written(promoted)
            _note_source_page(db, promoted, source_document_id)  # #1562
            return promoted.id
        # Symmetric: existing row is specific, new request is `concept`.
        # Keep the existing specific type; just return the same id.
        if prior_type_val != "concept" and (new_type_val == "concept" or source_document_id in (prior.source_document_ids or [])):  # a re-run keeps the stored type (#8183)
            logger.info(
                "upsert_entity: ignoring concept-typed upsert for "
                "existing specific entity %r (%s) (#1114)",
                canonical_name, prior_type_val,
            )
            _note_source_page(db, prior, source_document_id)  # #1562
            return prior.id
        # Both types are specific (location vs event, etc.) — log and
        # fall through to create a new row. Human review can later
        # decide whether to collapse them.
        logger.warning(
            "upsert_entity: ambiguous type for %r — existing=%s, "
            "new=%s; creating a second row (#1114). Review the merge "
            "candidate via the review queue.",
            canonical_name, prior_type_val, new_type_val,
        )

    # Stage 1.6 — the same name written alike (`kg.entity.models-propose-merges`, #5409)
    # -----------------------------------------------------------------------------------
    # A model run adds a name to an existing entity only when the two are the same name once case,
    # accents, punctuation and spacing are set aside, or the name is already one of its names. Every
    # merely SIMILAR match below (admin qualifier, vector neighbour, SequenceMatcher) makes a new
    # entity and proposes the pair for a person; a model never decides two names are one.
    from fichero_server.knowledge.dedupe import normalize_name
    # The type's names come from the run's index (one read a type a run, #8220); outside a run, one read now.
    # Each row's aliases are as the validator derives them: a romanized form an older row's column lacks still matches.
    same_type = _entities_of_type(db, entity_type)
    key = normalize_name(canonical_name)
    if key:
        row = same_type.first_with(key)
        if row is not None:
            if canonical_name not in [row.canonical_name, *row.raw_aliases]:
                ent = db.get(KnowledgeEntity, row.id)
                ent.aliases = sorted({*ent.aliases, canonical_name})
                db.save(ent)
                index_entity_written(ent)
                row = _row_of(db, ent.id)
            _note_source_page(db, row, source_document_id)  # #1562
            return row.id

    # _pending_review: (survivor_id, score, survivor_name, method) when a merely similar entity exists;
    # written after stage 4 creates the new entity, so the pair names a real candidate id.
    _pending_review: Optional[tuple[str, float, str, str]] = None

    # ponytail: the admin-qualifier matcher ("Chocó" / "Chocó department") is not consulted here: every name it
    # catches, the SequenceMatcher stage below catches too, and both only propose now.

    # Stage 2: embedding cosine. Lazy-imports the model on first call;
    # subsequent calls are free. Failures fall through to stage 3.
    try:
        from fichero_server.knowledge import entity_vectors

        hits = entity_vectors.find_similar(
            db=db,
            canonical_name=canonical_name,
            entity_type=entity_type,
            description=description,
            top_k=3,
        )
        if hits and _pending_review is None:
            best_id, best_score, best_name = hits[0]
            if best_score >= entity_vectors.AUTO_MERGE_THRESHOLD and _lexical_agreement(
                canonical_name, best_name
            ):
                # #5409: even close and lexically alike, a vector neighbour is a proposal for a person,
                # never a merge a model makes.
                logger.info(
                    "upsert_entity: embedding cosine %.3f for %r ~ %r — proposed for review (#5409)",
                    best_score, canonical_name, best_name,
                )
                _pending_review = (best_id, best_score, best_name, "embedding_cosine")
            elif best_score >= entity_vectors.AUTO_MERGE_THRESHOLD:
                # Precision gate FAILED (#1907): cosine alone would
                # merge, but the surface forms materially differ
                # ("San Pablo" vs "San Juan"). Embedding similarity is
                # not enough to collapse distinct entities, so route to
                # the human review queue instead of auto-merging.
                logger.info(
                    "upsert_entity: embedding cosine %.3f for %r ~ %r but "
                    "lexical agreement low — routing to review instead of "
                    "auto-merge (#1907)",
                    best_score, canonical_name, best_name,
                )
                _pending_review = (best_id, best_score, best_name, "embedding_cosine")
            elif best_score >= entity_vectors.REVIEW_THRESHOLD:
                # Mid-band: surface for the human review queue (#377 /
                # #899 Phase D). We DON'T auto-merge here — false
                # positives would silently collapse distinct entities.
                # Defer the EntityMatchCandidate write until after we
                # know the new entity's id (stage 4 below).
                logger.info(
                    "upsert_entity: embedding flagged-for-review "
                    "%r ~ %s (%r, cosine=%.3f) — queued for human review",
                    canonical_name, best_id, best_name, best_score,
                )
                _pending_review = (best_id, best_score, best_name, "embedding_cosine")
    except Exception as exc:
        # Vector backend unhealthy — don't take down the catalogue.
        logger.warning("upsert_entity: embedding stage failed: %s", exc)

    # Stage 3: SequenceMatcher floor. Only run when embeddings didn't
    # decide a merge; mirrors the 0.0.2 behaviour as a safety net.
    if _pending_review is None:
        similar = _fuzzy_match_existing(list(same_type.rows.values()), canonical_name)
        if similar is not None:
            from difflib import SequenceMatcher

            score = SequenceMatcher(None, normalize_name(canonical_name), normalize_name(similar.canonical_name)).ratio()
            _pending_review = (similar.id, round(score, 4), similar.canonical_name, "similar_name")

    # Stage 4: create a brand-new entity + index its vector.
    entity = KnowledgeEntity(
        canonical_name=canonical_name,
        entity_type=entity_type,
        aliases=aliases or [],
        description=description,
        source_document_ids=[source_document_id] if source_document_id else [],  # #1562
    )
    db.save(entity)
    index_entity_written(entity)

    # Stage 4.5 — Race recovery (#1121)
    # ---------------------------------
    # Between Stage 1's "no existing row" lookup and this Stage 4 save,
    # a concurrent caller can hit Stages 1-4 with the same
    # (canonical_name, entity_type) and also create a new row. Both
    # writes succeed (different UUIDs, no PK conflict to upsert
    # against), leaving silent duplicates. The entity inspector then
    # aggregates against ONE id and misses claims attached to the
    # other.
    #
    # Recovery: re-query for siblings with the same canonical_name +
    # entity_type. If more than one row exists, keep the OLDEST
    # (lowest created_at) as canonical, fold every duplicate's
    # aliases + canonical_name into the survivor's aliases, then
    # delete the duplicates. Idempotent — if two concurrent callers
    # both reconcile, they converge on the same survivor and the
    # second cleanup is a no-op.
    #
    # The race window remains microscopic (DuckDB serializes writes
    # on a single connection; cross-thread sharing the same db_manager
    # cache is the realistic exposure), so the post-write re-query
    # almost always returns just our row. The cost is one extra
    # query per Stage 4 entity creation — negligible compared to the
    # LLM extraction cost upstream.
    siblings = db.query(
        KnowledgeEntity,
        canonical_name=canonical_name,
        entity_type=entity_type,
    )
    if len(siblings) > 1:
        siblings.sort(key=lambda e: e.created_at)
        survivor = siblings[0]
        duplicate_ids = {dup.id for dup in siblings[1:]}
        repointed_claim_ids = _repoint_claim_entity_references(
            db,
            duplicate_ids=duplicate_ids,
            survivor_id=survivor.id,
        )
        # Aliases-fold helper inline so it's local to the race path.
        seen_folded = {a.strip().casefold(): a.strip()
                       for a in (survivor.aliases or [])
                       if a and a.strip()}
        canonical_key = survivor.canonical_name.strip().casefold()
        for dup in siblings[1:]:
            for surface in (
                [dup.canonical_name] + list(dup.aliases or [])
            ):
                if not surface or not surface.strip():
                    continue
                key = surface.strip().casefold()
                if key != canonical_key and key not in seen_folded:
                    seen_folded[key] = surface.strip()
            db.delete(dup)
            held = _run_index()
            if held is not None:
                held.entity_removed(dup.id)
        survivor.aliases = sorted(seen_folded.values())
        db.save(survivor)
        index_entity_written(survivor)
        logger.warning(
            "upsert_entity: race-recovery merged %d duplicate(s) of "
            "%r → %s and repointed %d claim(s) (#1121)",
            len(siblings) - 1, canonical_name, survivor.id, len(repointed_claim_ids),
        )
        # The caller wants the surviving id, not the one we just
        # created (which we just deleted above if we lost the race).
        _record_source_page(db, survivor, source_document_id)  # #1562
        return survivor.id

    # The new entity's vector: db.save above already embedded it (the post-save hook, off this thread when a loop runs).
    # A second, synchronous index_entity here held a names page on a db.get + embed + LanceDB write per name (#6236).
    # ponytail: a name's vector may land after the page's next name is matched; stage 1 still matches it by name.

    # Stage 5: write the EntityMatchCandidate row when stage 2 hit the
    # review band. The survivor is the existing entity (higher claim
    # count typically, definitely the older one); the candidate is the
    # newly-created entity. Reviewer decides later via the review
    # queue API. (#899 Phase D / #377)
    if _pending_review is not None:
        survivor_id, score, survivor_name, method = _pending_review
        try:
            from fichero_server.models.knowledge import (
                EntityMatchCandidate,
                PendingMatchMethod,
                PendingMatchState,
            )
            db.save(EntityMatchCandidate(
                survivor_entity_id=survivor_id,
                candidate_entity_id=entity.id,
                score=float(score),
                method=PendingMatchMethod(method),
                state=PendingMatchState.pending,
                reason=(
                    f"embedding cosine {score:.3f} between {canonical_name!r} and {survivor_name!r}"
                    if method == "embedding_cosine" else
                    f"similar names ({score:.2f}): {canonical_name!r} and {survivor_name!r}"
                ),
            ))
        except Exception as exc:
            logger.warning("upsert_entity: failed to queue review candidate: %s", exc)

    return entity.id


# =============================================================================
# #1123 Phase D — heuristic attribution detection
# =============================================================================
# Cheap regex / string-shape detectors that derive attribution fields from
# the existing claim text + source excerpt — no extra LLM calls. Each
# detector returns ``None`` when it can't tell (honest absence over
# guessed mapping). The save_claim wrapper below applies them automatically
# unless the caller passed an explicit value.

# Reporting verbs that signal speech / testimony attribution. Detect on
# the predicate_verb (not on free-form text) so a sentence that merely
# *mentions* the verb in passing ("she said no when the deed was filed")
# doesn't trigger quotation_kind=verbatim on an unrelated claim.
_REPORTING_VERBS = {
    "said", "stated", "declared", "asserted", "claimed", "testified",
    "petitioned", "reported", "argued", "wrote", "denied",
    "testified about", "testified that",
}

# Smart quotes + double-angle + straight + Spanish low-9 / German quotes.
_QUOTE_CHARS_RE = re.compile(r'["“”‘’«»„‚]')

# "<Speaker> said/testified/declared ...". The name capture group accepts
# 1-4 capitalised tokens or a clearly-marked title-phrase ("the witness X").
_SPEAKER_BEFORE_RE = re.compile(
    r"(?:^|[\.\n;]\s*)"
    r"(?P<speaker>(?:the\s+)?(?:witness|petitioner|deponent|scribe|"
    r"alcalde|cabildo|notary|don|doña|señor|señora|king|queen|"
    r"viceroy|judge|priest|presbyter)?\s*"
    r"(?:[A-Z][\wÀ-ÖØ-öø-ÿ\.’']*\s*){1,4})"
    r"\s+(?:said|stated|declared|asserted|claimed|testified|"
    r"petitioned|reported|argued|wrote|denied)\b",
    re.IGNORECASE,
)

# "according to <Speaker>", "as stated by <Speaker>"
_SPEAKER_ACCORDING_RE = re.compile(
    r"(?:according to|as stated by|per the testimony of|in the words of)\s+"
    r"(?P<speaker>(?:the\s+)?[A-Z][\wÀ-ÖØ-öø-ÿ\.’']*"
    r"(?:\s+[A-Z][\wÀ-ÖØ-öø-ÿ\.’']*){0,3})",
    re.IGNORECASE,
)

# "addressed to / to the <Audience>" — for petitions, decrees, letters.
# Restrict to capitalised audiences (institutions / titles) so generic
# "to the place" prepositional phrases don't fire.
_AUDIENCE_RE = re.compile(
    r"(?:addressed\s+to|directed\s+to|to\s+the)\s+"
    r"(?P<audience>(?:the\s+)?"
    r"(?:Cabildo|Audiencia|Crown|King|Queen|Viceroy|Court|Tribunal|"
    r"Council|Assembly|Congress|Senate|Governor|Alcalde|Judge|"
    r"Bishop|Archbishop|Inquisition)"
    r"(?:\s+of\s+[A-Z][\wÀ-ÖØ-öø-ÿ\.’']*"
    r"(?:\s+[A-Z][\wÀ-ÖØ-öø-ÿ\.’']*)*)?)",
)


def _detect_quotation_kind(
    predicate_verb: str | None,
    source_excerpt: str | None,
) -> QuotationKind | None:
    """Heuristic: verbatim if quotes-around-the-claim + reporting verb,
    indirect if reporting verb without quotes, None otherwise.

    Conservative on purpose. We'd rather leave the field null than
    claim something is verbatim that isn't — the inspector treats
    verbatim as a warrant-strength signal, and a false positive
    propagates downstream credibility.
    """
    if not predicate_verb:
        return None
    verb_norm = predicate_verb.lower().strip()
    is_reporting = verb_norm in _REPORTING_VERBS or any(
        verb_norm.startswith(v + " ") for v in _REPORTING_VERBS
    )
    if not is_reporting:
        return None
    has_quotes = bool(_QUOTE_CHARS_RE.search(source_excerpt or ""))
    return QuotationKind.verbatim if has_quotes else QuotationKind.indirect


def _detect_speaker(
    claim_text: str | None,
    source_excerpt: str | None,
) -> str | None:
    """Pull a speaker name from "X said" / "according to X" patterns.

    Searches the source_excerpt first (where the original phrasing lives),
    then falls back to the composed claim text. Caps length to 80 chars
    so a runaway match doesn't pollute the field.
    """
    for blob in (source_excerpt, claim_text):
        if not blob:
            continue
        for pat in (_SPEAKER_ACCORDING_RE, _SPEAKER_BEFORE_RE):
            m = pat.search(blob)
            if m:
                speaker = m.group("speaker").strip(" .,;:'\"’")
                # Reject too-short (likely a stray pronoun match) and
                # too-long (likely the whole sentence) extractions.
                if 2 <= len(speaker) <= 80:
                    return speaker
    return None


def _detect_audience(
    claim_text: str | None,
    source_excerpt: str | None,
) -> str | None:
    """Pull "the Cabildo of Popayán" / "the Audiencia" type addressees
    from the source text. Limited to capitalised institutional nouns;
    a generic "to the place" doesn't match.
    """
    for blob in (source_excerpt, claim_text):
        if not blob:
            continue
        m = _AUDIENCE_RE.search(blob)
        if m:
            aud = m.group("audience").strip(" .,;:")
            if 3 <= len(aud) <= 80:
                return aud
    return None


def save_claim(
    db: Database,
    text: str,
    source_document_id: str,
    entity_ids: Optional[list[str]] = None,
    source_excerpt: Optional[str] = None,
    source_page_label: Optional[str] = None,
    claim_type: ClaimType = ClaimType.fact,
    confidence: Optional[float] = None,
    metadata: Optional[dict] = None,
    epistemic_status: Optional[EpistemicStatus] = None,
    source_char_start: Optional[int] = None,
    source_char_end: Optional[int] = None,
    source_anchor: Optional[SourceAnchor] = None,
    evidence_anchors: Optional[list[SourceAnchor]] = None, component_anchors: Optional[dict[str, list[SourceAnchor]]] = None,
    time_start: Optional[str] = None,
    time_end: Optional[str] = None,
    time_precision: Optional[str] = None,
    subject_canonical: Optional[str] = None,
    subject_entity_id: Optional[str] = None,
    object_entity_id: Optional[str] = None,
    resolve_object: bool = True,
    predicate_verb: Optional[str] = None,
    object_phrase: Optional[str] = None,
    # #730 SVO aliases. Callers (extractors) pass these alongside the legacy
    # subject_canonical/predicate_verb/object_phrase names; forward them to the
    # model's svo_* fields, defaulting to the legacy values when not supplied so
    # both naming sets stay consistent on every written claim.
    svo_subject: Optional[str] = None,
    svo_verb: Optional[str] = None,
    svo_object: Optional[str] = None,
    # English DISPLAY normalizations (#4494 follow-up). Display only — the
    # verbatim predicate_verb/object_phrase/text stay the grounding ground
    # truth; these render the statement in English on a non-English corpus.
    predicate_verb_en: Optional[str] = None,
    object_phrase_en: Optional[str] = None,
    claim_text_en: Optional[str] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    language: Optional[str] = None,
    # --- #1123 Phase D additions ---
    # All optional; auto-derive from claim text + source excerpt when
    # not passed. Callers who already have explicit values (e.g. a
    # later structured-extraction pass that detects speakers via LLM)
    # can override the heuristic.
    source_language: Optional[str] = None,
    quotation_kind: Optional[QuotationKind] = None,
    speaker_name: Optional[str] = None,
    # False when the caller knows there is no speaker (an unattributed quotation, #5598): the
    # "X said" heuristic below must not name one from the excerpt.
    detect_speaker: bool = True,
    audience: Optional[str] = None,
    confidence_origin: Optional[str] = None,
    claim_location: Optional[str] = None,
    claim_geo: Optional[GeoPoint] = None,
    # A geocoded point is INFERRED and names its geocoder (#4668); the default
    # keeps the manual claim-create route's meaning, where a person placing a
    # pin IS the assertion.
    claim_geo_basis: EvidenceBasis = EvidenceBasis.asserted,
    claim_geo_source: Optional[str] = None,
    date_values: Optional[list[EvidentialDateRange | dict]] = None,
    place_values: Optional[list[EvidentialPlace | dict]] = None,
    attribution_chain: Optional[list[AttributionStep | dict]] = None,
    source_supports: Optional[list[SourceSupport | dict]] = None,
    claim_recorded_at: Optional[str] = None,
) -> str | None:
    """Save a `KnowledgeClaim` row. Returns the claim ID.

    Claims are document-scoped textual assertions linked to entities via
    ``entity_ids``. Date-style claims (no canonical entity to dedup) pass
    an empty list for ``entity_ids``; the normalized date lives in
    ``metadata['date_normalized']``.

    ``source_page_label`` lands on the dedicated ``KnowledgeClaim`` field
    so cross-doc views and graph traversal can answer "which page of
    which document mentions this entity?"

    ``epistemic_status`` records the LLM-assigned confidence label
    (tentative/confirmed/rejected) so the inspector can filter and
    badge claims. None means leave the default on the model.

    Defense-in-depth dedup (#896): if a claim already exists for the
    same ``(source_document_id, source_page_label, entity_ids set)``
    with text overlap >= 90%, return that claim's ID instead of
    writing a new row. The Davidson ×6 incident landed before this
    check existed; per the issue, the upstream fan-out gets fixed
    separately but this guard means a partial regression can't
    repopulate the same six rows.

    Returns ``None`` when a matching `ClaimSuppressionRule` prunes the
    claim at write time.
    """
    entity_ids_set = set(entity_ids or [])

    # Promoted SVO fields (#984): also accept subject/verb/object via
    # the kwargs above; fall back to metadata['subject'/'verb'/'object']
    # for one release of backwards compat so existing callers keep
    # working before they migrate.
    meta = dict(metadata or {})
    sc = subject_canonical or (meta.get("subject") if isinstance(meta.get("subject"), str) else None)
    sv = predicate_verb or (meta.get("verb") if isinstance(meta.get("verb"), str) else None)
    so = object_phrase or (meta.get("object") if isinstance(meta.get("object"), str) else None)

    # Predicate canonicalisation (#1123 Phase C): a free-text predicate_verb gets its canonical slug at
    # write time. Unknown verbs → None (honest absence over guessed mapping); new
    # vocabulary in kg/_common.py reaches
    # every writer for free.
    from fichero_server.knowledge._common import canonical_verb as _canonical_verb
    pred_canonical = _canonical_verb(sv)

    incoming_svo_subject = svo_subject if svo_subject is not None else sc
    from fichero_server.knowledge.svo_quality import raise_if_date_subject
    raise_if_date_subject(sc, incoming_svo_subject)  # `kg.dates.never-a-subject-or-an-entity`
    incoming_svo_verb = svo_verb if svo_verb is not None else pred_canonical
    incoming_svo_object = svo_object if svo_object is not None else so

    def _resolve_object_id() -> Optional[str]:
        """The caller's object id, else the id of the entity the object's text names now."""
        if object_entity_id is not None or not resolve_object or not incoming_svo_object:
            return object_entity_id
        lowered = incoming_svo_object.strip().lower()
        return db.entity_ids_by_lowered_name([lowered]).get(lowered)

    if source_document_id:
        # Page-scoped when the caller knows the page, document-scoped when it
        # does not (#4666). The `source_page_label and ...` gate meant a
        # whole-document extraction — every non-paginated run — deduped against
        # nothing at all and re-wrote its rows on every pass.
        if source_page_label:
            existing = db.query(
                KnowledgeClaim,
                source_document_id=source_document_id,
                source_page_label=source_page_label,
            )
        else:
            existing = [
                prior
                for prior in db.query(
                    KnowledgeClaim, source_document_id=source_document_id
                )
                if not prior.source_page_label
            ]
        for prior in existing:
            if _same_claim_identity(
                prior,
                entity_ids=entity_ids_set,
                text=text,
                svo_subject=incoming_svo_subject,
                svo_verb=incoming_svo_verb or sv,
                svo_object=incoming_svo_object,
            ):
                # The extractor reproduced this row's current value, so any
                # disagreement recorded against it on an earlier run has been
                # abandoned and must not haunt the row (#4499).
                from fichero_server.workflows.curation_guard import clear_conflict

                clear_conflict(prior)
                # Attribution is RECORDED, not used as a licence to duplicate
                # (#4666). This loop used to `continue` past any row whose
                # provider/model differed, so re-running the same page on a
                # different model — or the same model with our heuristic SVO
                # label appended — wrote the statement again. Daniel saw the
                # result as "no duplicates" failing. One row now, with every
                # model that produced it named on it.
                _record_additional_attribution(
                    prior,
                    provider,
                    model,
                    source_document_id=source_document_id,
                    source_page_label=source_page_label,
                    source_char_start=source_char_start,
                    source_char_end=source_char_end,
                )
                prior.mention_count += 1
                if prior.object_entity_id is None:
                    prior.object_entity_id = _resolve_object_id()
                db.save(prior)
                return prior.id

    # A claim a person has corrected is not re-derivable from its current
    # text (#4499): the edit changed the very key dedup matches on. Compare
    # against what she corrected away from before writing anything new.
    if source_document_id:
        corrected = _corrected_claim_for_incoming(
            db,
            source_document_id=source_document_id,
            source_page_label=source_page_label,
            entity_ids=entity_ids_set,
            text=text,
            svo_subject=incoming_svo_subject,
            svo_verb=incoming_svo_verb or sv,
            svo_object=incoming_svo_object,
        )
        if corrected is not None:
            from fichero_server.workflows.curation_guard import (
                clear_conflict,
                record_conflict,
            )

            prior, outcome = corrected
            if outcome == "conflict":
                record_conflict(
                    prior,
                    proposal={
                        "text": text,
                        "svo_subject": incoming_svo_subject,
                        "svo_verb": incoming_svo_verb or sv,
                        "svo_object": incoming_svo_object,
                        "provider": provider,
                        "model": model,
                    },
                    reason="re-extraction disagrees with an edited claim",
                )
            else:
                if outcome == "agrees":
                    # The extractor now produces her value, so a disagreement
                    # recorded earlier no longer holds. A rejected reading
                    # turning up again settles nothing and clears nothing.
                    clear_conflict(prior)
                    # Only here does the incoming object equal the row's own.
                    if prior.object_entity_id is None:
                        prior.object_entity_id = _resolve_object_id()
                prior.mention_count += 1
            db.save(prior)
            return prior.id

    suppression_action = _claim_suppression_action(
        db,
        subject_canonical=sc,
        predicate_verb=sv,
        object_phrase=so,
        source_document_id=source_document_id,
    )
    if suppression_action == ClaimSuppressionRuleAction.prune:
        logger.info(
            "save_claim: pruned claim for subject=%r predicate=%r object=%r",
            sc,
            sv,
            so,
        )
        return None

    claim_confidence = confidence
    claim_curation_state = ClaimCurationState.unreviewed
    if suppression_action == ClaimSuppressionRuleAction.disable:
        claim_curation_state = ClaimCurationState.rejected
    elif suppression_action == ClaimSuppressionRuleAction.demote:
        claim_curation_state = ClaimCurationState.rejected
        # The rejection is the decision; the figure stays what the maker measured.

    # Attribution heuristics (#1123 Phase D): derive speaker / audience /
    # quotation_kind from the claim text + excerpt when not explicitly
    # passed. Same centralisation play as predicate_canonical — extractor
    # call sites stay short, new detection rules in this module reach
    # every writer for free. source_language defaults to the existing
    # `language` arg when the caller hasn't separated them (most do not
    # — the distinction matters when a doc has multilingual passages).
    if quotation_kind is None:
        quotation_kind = _detect_quotation_kind(sv, source_excerpt)
    if speaker_name is None and detect_speaker:
        speaker_name = _detect_speaker(text, source_excerpt)
    if audience is None:
        audience = _detect_audience(text, source_excerpt)
    if source_language is None:
        source_language = language

    (
        derived_date_values,
        derived_place_values,
        derived_attribution_chain,
        source_support,
    ) = derive_evidential_dimensions(
        db,
        source_document_id=source_document_id,
        source_page_label=source_page_label,
        source_excerpt=source_excerpt,
        source_char_start=source_char_start,
        source_char_end=source_char_end,
        source_anchor=source_anchor,
        confidence=confidence,
        asserted_date_values=date_values,
        asserted_place_values=place_values,
        time_start=time_start,
        time_end=time_end,
        time_precision=time_precision,
        claim_location=claim_location,
        claim_geo=claim_geo,
        claim_geo_basis=claim_geo_basis,
        claim_geo_source=claim_geo_source,
        attribution_chain=attribution_chain,
        speaker_name=speaker_name,
        provider=provider,
        model=model,
    )
    support_values = _coerce_source_supports(source_supports) or [source_support]
    evidential_confidence_source = (
        "source_anchored"
        if any(value.basis == EvidenceBasis.source_anchored for value in derived_date_values + derived_place_values)
        else confidence_origin
    )

    claim = KnowledgeClaim(
        text=text,
        source_document_id=source_document_id,
        entity_ids=entity_ids or [],
        source_excerpt=source_excerpt,
        source_page_label=source_page_label,
        source_char_start=source_char_start,
        source_char_end=source_char_end,
        source_anchor=source_anchor,
        evidence_anchors=evidence_anchors or [], component_anchors=component_anchors or {},
        time_start=time_start,
        time_end=time_end,
        time_precision=time_precision,
        date_values=derived_date_values,
        claim_location=claim_location,
        claim_geo=claim_geo,
        place_values=derived_place_values,
        claim_type=claim_type,
        curation_state=claim_curation_state,
        confidence=claim_confidence,
        metadata=meta,
        epistemic_status=epistemic_status,
        subject_canonical=sc,
        subject_entity_id=subject_entity_id,
        object_entity_id=_resolve_object_id(),
        predicate_verb=sv,
        predicate_canonical=pred_canonical,
        object_phrase=so,
        svo_subject=incoming_svo_subject,
        svo_verb=incoming_svo_verb,
        svo_object=incoming_svo_object,
        predicate_verb_en=predicate_verb_en,
        object_phrase_en=object_phrase_en,
        claim_text_en=claim_text_en,
        # Provider attribution (#1113): which LLM (and any heuristic post-processing) produced this claim, for the inspector.
        provider=provider,
        model=model,
        # #4869: this is the extraction pipeline writing the claim, never a
        # person -- `created_by` used to be left at the model's OLD default
        # ("human"), which was a lie every extracted claim told for free.
        # "extractor" matches this same function's existing sibling
        # convention on `EvidentialPlace`/date-value `created_by` values
        # elsewhere in this module.
        created_by="extractor",
        provenance_kind=ProvenanceKind.workflow,
        language=language,
        # #1123 Phase D — attribution fields populated automatically
        # from the claim text + source excerpt unless explicitly passed.
        # provenance_layer defaults to main_text on the model itself.
        source_language=source_language,
        quotation_kind=quotation_kind,
        speaker_name=speaker_name,
        audience=audience,
        confidence_source=confidence_origin,
        attribution_chain=derived_attribution_chain,
        source_supports=support_values,
        corroboration_count=len({support.source_document_id for support in support_values}),
        weighted_corroboration_count=_weighted_corroboration_count(
            db,
            {support.source_document_id for support in support_values},
        ),
        corroborating_source_ids=sorted({support.source_document_id for support in support_values}),
        evidential_confidence=claim_confidence,
        evidential_confidence_source=evidential_confidence_source,
        claim_recorded_at=claim_recorded_at,
    )
    if sc and sv and so:
        existing = db.query(
            KnowledgeClaim,
            subject_canonical=sc,
            predicate_verb=sv,
            object_phrase=so,
        )
        canonical = next(
            (
                prior
                for prior in existing
                if prior.source_document_id == source_document_id
            ),
            None,
        )
        if canonical:
            # Same document, same subject-verb-object. A second model reading
            # the same page is corroboration to record on the row, not a
            # second row (#4666).
            _record_additional_attribution(
                canonical,
                provider,
                model,
                source_document_id=source_document_id,
                source_page_label=source_page_label,
                source_char_start=source_char_start,
                source_char_end=source_char_end,
            )
            canonical.mention_count += 1
            _merge_corroborating_claim(db, canonical, claim)
            return canonical.id

    db.save(claim)
    return claim.id
