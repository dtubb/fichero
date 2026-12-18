"""spaCy first-pass NER (Phase C of #899).

Runs spaCy's pre-trained pipelines (en_core_web_sm,
es_core_news_sm) BEFORE the LLM extractor in the catalogue
workflow. The downstream LLM still produces the SVO predicate +
epistemic / ontological classification, but the entity boundaries
are detected deterministically by spaCy.

Why this matters:
- **Cost**: spaCy is ~100x faster than an on-device LLM call per
  entity. A 50-page archive PDF that runs Catalogue in ~5min today
  should drop to ~1min with NER moved out of the LLM's job.
- **Cleaner alias clustering**: parenthetical aliases (Davidson
  [Deibinson]) appear as one entity with two surface forms in
  spaCy's span output, then handed to the LLM as one item rather
  than two — directly attacks the #896 within-page duplication.
- **Better entity boundaries**: spaCy's models were trained on
  100Ms of labelled tokens; LLM entity recognition is a byproduct
  of next-token prediction. spaCy wins on consistency.

Why a pre-pass and not a replacement: spaCy doesn't produce SVO
predicates, epistemic_status, or claim_type. The LLM still owns the
hard part (interpretation, classification) — spaCy owns the easy
part (where in the text is a name).

Models lazy-loaded on first use per the
``feedback_lazy_import`` memory (no cold-start cost for users who
don't catalogue).
"""

from __future__ import annotations

import logging
import re
import sys
import time
import threading
from contextlib import contextmanager
import unicodedata
import dataclasses
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    pass

logger = logging.getLogger(__name__)


# Map spaCy entity labels (the ones produced by the small/medium
# pre-trained pipelines) to Fichero's EntityType enum. Anything not in
# the table maps to .other so we don't drop spans we don't recognise.
# Labels are documented at https://spacy.io/models/en
_SPACY_TO_FICHERO_EN = {
    "PERSON": "person",
    "ORG": "organization",
    "GPE": "location",  # Geo-political entity (country/city/state)
    "LOC": "location",  # Non-GPE locations (mountains, water)
    "FAC": "location",  # Facilities (airports, bridges)
    "EVENT": "event",
    "WORK_OF_ART": "concept",
    "LAW": "concept",
    "LANGUAGE": "concept",
    "NORP": "concept",  # Nationalities, religious or political groups
    "PRODUCT": "concept",
}
# Spanish (es_core_news_sm) uses a smaller label set; map the four
# OntoNotes-style labels the model emits.
_SPACY_TO_FICHERO_ES = {
    "PER": "person",
    "ORG": "organization",
    "LOC": "location",
    "MISC": "concept",
}


# A period used as a WORD SEPARATOR — sitting directly between two letters
# with no space on either side. Paleographic PDFs export their text layer this
# way ("Antonio.de.guzman.vezino" for "Antonio de guzman vezino"), and NER
# carries the surface form through verbatim, so entity display names come out
# dotted. A period after an initial ("Laura C. Hall" — a space follows) or
# between digits ("3.5") is NOT a separator and is left alone. ``\w`` minus
# digit and underscore is "a letter" (Unicode-aware for str patterns).
_SEPARATOR_DOT = re.compile(r"(?<=[^\W\d_])\.(?=[^\W\d_])")


def readable_surface_form(text: str) -> str:
    """An entity display name with separator-dots turned back into spaces.

    Turns ``Antonio.de.guzman.vezino.dela.cibdad.de.uitoria`` into
    ``Antonio de guzman vezino dela cibdad de uitoria`` — the dots that stood
    in for spaces become spaces; a space that was lost outright ("de la"→"dela")
    cannot be recovered here and is left as it is. Whitespace is then collapsed.

    This normalises the DISPLAY string only. Callers keep character offsets
    pointing at the original span, so a highlight still lands on the page.
    """
    if not text:
        return text
    return " ".join(_SEPARATOR_DOT.sub(" ", text).split())


# Residence, role and kinship nouns that, following a personal name, begin a
# trailing DESCRIPTOR rather than continuing the name: "Antonio de Guzman
# vecino de la ciudad de Vitoria" — the person is "Antonio de Guzman", the rest
# is an appositive. spaCy (given the dotted, spaceless page text) swallows the
# whole run-on into one PERSON span; cutting at the first of these restores the
# name and lets its mentions cluster as one entity.
#
# Deliberately EXCLUDES leading titles that PRECEDE a name (don, doña, fray,
# capitán, licenciado): those are not trailing descriptors, and cutting at them
# would behead the name. Kept short and role-specific — a personal name that
# genuinely contains one of these is vanishingly rare in this corpus.
_PERSON_DESCRIPTOR_STOPWORDS = frozenset(
    {
        "vecino", "vezino", "vecina", "vezina", "vzo", "vza", "vz",
        "morador", "moradora", "natural", "naturales", "residente",
        "estante", "estantes", "difunto", "difunta", "difuntos",
        "hijo", "hija", "hijos", "hijas", "mujer", "muger", "esposa",
        "esposo", "viuda", "viudo", "padre", "madre", "hermano", "hermana",
        "escribano", "escrivano", "alcalde", "gobernador", "governador",
        "cacique", "principal", "indio", "india", "indios", "indias",
        "regidor", "alguacil", "corregidor", "encomendero", "criado", "criada",
    }
)


# Anaphoric "the aforesaid X" heads (dicho/dicha/…) and the articles that lead
# them (el/la/…). "el dicho Pablo", "la dicha india María" are the SAME person
# as "Pablo" / "María" — the anaphora is pure boilerplate in colonial records.
# An article is stripped only when ANOTHER leading stopword follows it (below),
# so real article-surnames — "Las Casas", "La Cruz" — keep their article.
_LEADING_ANAPHORA = frozenset({"dicho", "dicha", "dichos", "dichas"})
_LEADING_ARTICLES = frozenset({"el", "la", "los", "las"})
_LEADING_STOPWORDS = _PERSON_DESCRIPTOR_STOPWORDS | _LEADING_ANAPHORA | _LEADING_ARTICLES


def _fold_word(word: str) -> str:
    """Accent-, case- and edge-punctuation-folded single word, for lookup."""
    decomposed = unicodedata.normalize("NFKD", word)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.casefold().strip(".,;:()[]\"'")


def trim_person_name(name: str) -> str:
    """Strip descriptor boilerplate around a PERSON name; return the core name.

    Two cuts, so the SAME person written either way collapses to one canonical
    name (critical for the Caciques Indios corpus, where "indio"/"la dicha
    india" lead a name as often as they trail it):

    - LEADING descriptor/anaphora run: "indio Pablo de la Cruz vecino" and
      "el dicho Juan" lose their front boilerplate. A bare article
      (el/la/los/las) is only stripped when another stopword follows it, so
      "Las Casas" / "La Cruz" keep their article and are NOT beheaded.
    - TRAILING descriptor: "Antonio de Guzman vezino de la cibdad" →
      "Antonio de Guzman" (the appositive is dropped).

    Neither cut can empty the span: a run made entirely of descriptors
    ("vecino", "el dicho") is returned whole for the write-tier role-reject to
    reject. Clean names ("Juan de la Cruz") pass through unchanged.
    """
    words = name.split()
    folded = [_fold_word(w) for w in words]

    # LEADING run: advance past front stopwords, but stop at a bare article
    # that a name (not another stopword) follows — that article belongs to the
    # name ("Las Casas"), it is not anaphora.
    i = 0
    while i < len(words) and folded[i] in _LEADING_STOPWORDS:
        if folded[i] in _LEADING_ARTICLES and not (
            i + 1 < len(words) and folded[i + 1] in _LEADING_STOPWORDS
        ):
            break
        i += 1
    if 0 < i < len(words):  # never empty the span
        words = words[i:]

    # TRAILING cut at the first descriptor (from the second word on, so a lone
    # leading descriptor is never emptied here either).
    for j in range(1, len(words)):
        if _fold_word(words[j]) in _PERSON_DESCRIPTOR_STOPWORDS:
            return " ".join(words[:j]).strip(" ,;:")
    return " ".join(words).strip(" ,;:")


@dataclass(frozen=True)
class EntitySpan:
    """One spaCy-detected mention.

    ``start`` and ``end`` are character offsets into the input
    text — call sites use them to highlight the source span in the
    PDF preview (#893) and to feed the LLM with the surrounding
    sentence as context.
    """
    text: str
    fichero_type: str
    start: int
    end: int
    label: str  # raw spaCy label, kept for downstream inspection
    #: Every place this name is written in the input text, as (start, end), the first one included, each
    #: cut to the name where a person's span ran on into a descriptor (#5488: a name found is a mention
    #: per occurrence). Not part of the span's identity.
    occurrences: tuple[tuple[int, int], ...] = field(default=(), compare=False)


# Model preference PER LANGUAGE, best first. `md` before `sm` for the two
# bundled languages: the medium pipeline is the same tagger the SVO gate reads
# plus word vectors, so when a user has added it (from the model catalog) the
# gate uses it, and otherwise falls straight back to the small model that ships
# in the app. The order is a preference, not a requirement — a language with
# only the small model installed loads the small model with no fuss.
_MODEL_PREFERENCE: dict[str, tuple[str, ...]] = {
    "en": ("en_core_web_md", "en_core_web_sm"),
    "es": ("es_core_news_md", "es_core_news_sm"),
    "fr": ("fr_core_news_sm",),
    "de": ("de_core_news_sm",),
    "pt": ("pt_core_news_sm",),
}


# Cached pipeline objects per language. Keys are language codes
# ("en", "es"); values are the loaded spaCy Language objects.
_pipelines: dict[str, object] = {}

# A spaCy ``Language`` object is NOT thread-safe: calling ``nlp(text)`` mutates
# shared per-pipe state and the shared Vocab/StringStore, so two pages extracted
# in parallel (per-page NER fan-out, separate workflow runs) crashed on the one
# cached pipeline. Daniel: concurrent spaCy "should DELAY not FAIL for no
# reason." This process-global lock serialises spaCy load+inference so the
# second caller WAITS instead of erroring. spaCy inference is GIL-bound anyway,
# so the throughput cost of serialising is small; correctness is not.
_spacy_lock = threading.Lock()
#: Who goes first at that lock (#5690): a plain lock is not fair, and the import's NLP drafts, reading page after
#: page, took it again each time, so a recipe's Names step a person started never got a turn (0 of 92 for 15
#: minutes). Work a person started waits only for the page in hand; background work waits while it waits.
_turns = threading.Condition()
_people_waiting = 0


@contextmanager
def _turn(background: bool):
    """The spaCy lock, a person's work first: a background caller takes it only while nobody else waits for it."""
    global _people_waiting
    if background:
        with _turns:
            _turns.wait_for(lambda: _people_waiting == 0)
        _spacy_lock.acquire()
    else:
        with _turns:
            _people_waiting += 1
        try:
            _spacy_lock.acquire()
        finally:
            with _turns:
                _people_waiting -= 1
                _turns.notify_all()
    try:
        yield
    finally:
        _spacy_lock.release()
        if _pipelines:
            mark_used()


#: When a spaCy pipeline was last used (monotonic seconds), for the idle release.
_last_use = 0.0


def mark_used() -> None:
    """Record a use of a spaCy pipeline (NER's or SVO's) and keep the idle releaser running while one is held."""
    global _last_use
    _last_use = time.monotonic()
    from fichero_server.db import embeddings

    embeddings._start_releaser()  # the idle releaser also frees spaCy's pipelines


def loaded() -> bool:
    """Whether a spaCy pipeline is held, by NER or by SVO."""
    svo = sys.modules.get("fichero_server.knowledge.spacy_svo")
    return bool(_pipelines) or (svo is not None and svo._pipeline.cache_info().currsize > 0)


def release_idle_pipelines(idle_seconds: float, reason: str = "idle") -> list[str]:
    """Drop every cached spaCy pipeline (NER's and SVO's) and the page tags, when none is in use and none was used for
    `idle_seconds`; the names released. Collected at once, so the model's memory goes back to the system."""
    if time.monotonic() - _last_use < idle_seconds or not _spacy_lock.acquire(blocking=False):
        return []
    try:
        names = [str(k) for k in _pipelines]
        _pipelines.clear()
        svo = sys.modules.get("fichero_server.knowledge.spacy_svo")
        if svo is not None:
            if svo._spacy_svo_lock.acquire(blocking=False):
                try:
                    if svo._pipeline.cache_info().currsize:
                        names.append("svo")
                    svo._pipeline.cache_clear()
                    svo._page_morphology.cache_clear()
                finally:
                    svo._spacy_svo_lock.release()
    finally:
        _spacy_lock.release()
    if names:
        import gc

        gc.collect()
        logger.info("model-lane: unload spacy %s (%s)", ", ".join(names), reason)
    return names


def _installed_models(spacy_module) -> set[str]:
    """Which pipeline packages this interpreter can load, empty on any doubt."""
    try:
        return set(spacy_module.util.get_installed_models())
    except Exception:  # noqa: BLE001 — never let a probe break NER
        return set()


class PipelineMissing(RuntimeError):
    """A step is pinned to a spaCy pipeline that is not on this Mac (`runtime.spacy.pin-is-honoured`)."""


def _stored_path(name: str):
    from fichero_server.llm.local_models import spacy_pipeline_path

    return spacy_pipeline_path(name)


def _available(spacy_module, name: str, installed: set[str] | None = None) -> bool:
    """In the model store, or bundled with the app (`runtime.spacy.store-first`)."""
    return _stored_path(name) is not None or name in (installed if installed is not None else _installed_models(spacy_module))


def _open(spacy_module, name: str):
    """Load a pipeline from the model store by path when downloaded there, else the bundled one by name."""
    from fichero_server.llm.local_models import load_spacy_pipeline

    return load_spacy_pipeline(name)  # the one pipeline NER and SVO share (#5370)


def _load_named(name: str):
    """The pipeline a step is pinned to, and no other; raises when it is not on this Mac."""
    key = f"model:{name}"
    if key in _pipelines:
        return _pipelines[key]
    import spacy

    if not _available(spacy, name):
        raise PipelineMissing(f"the spaCy pipeline {name} is not on this Mac: download it (Settings, or the "
                              f"project's Start plan) before running this step")
    _pipelines[key] = _open(spacy, name)
    return _pipelines[key]


def is_pipeline_available(language: str) -> bool:
    """True when a spaCy model for ``language`` is installed, WITHOUT loading
    it. For a caller (#4823's import-time NLP draft) that needs to tell "the
    model is genuinely missing" apart from "it loaded fine but found
    nothing" — the difference between a visible, honest not-installed state
    and a silently empty result. Cheap: reuses `_load_pipeline`'s own cache
    when a language was already loaded this process, otherwise a bare
    installed-package check (no load).
    """
    if language in _pipelines:
        return True
    try:
        import spacy
    except ImportError:
        return False
    candidates = _MODEL_PREFERENCE.get(language) or _MODEL_PREFERENCE["en"]
    installed = _installed_models(spacy)
    return any(_available(spacy, model_name, installed) for model_name in candidates)


def _load_pipeline(language: str):
    """Lazy-load and cache the best installed spaCy pipeline for ``language``.

    Tries the language's models in preference order (medium before small where
    both exist) and loads the first one actually installed. Returns None when
    spaCy is absent or no model for the language is installed, so callers fall
    through to the LLM-only path rather than crashing the workflow.
    """
    if language in _pipelines:
        return _pipelines[language]

    try:
        import spacy
    except ImportError as exc:
        logger.warning(
            "spacy_ner: spaCy is not installed (%s) — falling through to LLM-only NER",
            exc,
        )
        return None

    candidates = _MODEL_PREFERENCE.get(language)
    if not candidates:
        # #4914 (normalization.ner.no-silent-language-fallback): this used to
        # log a warning and then silently substitute English -- a French,
        # Latin, or Syriac source got entities found by English grammar
        # rules, stored as draft claims, with nothing downstream marking
        # that the wrong-language model produced them. The project rule is
        # raise or decline loudly, never substitute a different
        # implementation. Decline exactly like the "spaCy not installed"
        # branch above: name the language, return None, let the caller
        # fall through to the LLM-only path (or, for the import-time draft
        # layer, record why NER did not run).
        logger.warning(
            "spacy_ner: no entity model for language=%r — declining NER for "
            "this language rather than substituting English",
            language,
        )
        return None

    installed = _installed_models(spacy)
    for model_name in candidates:
        if not _available(spacy, model_name, installed):
            continue
        try:
            nlp = _open(spacy, model_name)
        except OSError as exc:
            # Reported installed but did not load — try the next candidate
            # rather than giving up on the language entirely.
            logger.warning(
                "spacy_ner: model %r reported installed but failed to load (%s)",
                model_name, exc,
            )
            continue
        _pipelines[language] = nlp
        return nlp

    # Nothing installed for this language — say what would fix it, then let the
    # caller fall through to LLM-only NER.
    logger.warning(
        "spacy_ner: no installed model for language=%r (looked for %s) — "
        "falling through to LLM-only NER. Run: python -m spacy download %s",
        language, ", ".join(candidates), candidates[-1],
    )
    return None


# A language reaches NER in one of two shapes: an ISO code ("en") or a canonical
# English NAME ("English"). The shared language-policy resolver and lang_detect
# emit NAMES; node config and the detect helpers emit CODES. Both must route to
# the same spaCy model. The old boundary test `language in {"en", "es"}` matched
# only codes, so a resolved "English"/"Spanish" name silently failed the test,
# the declared language was dropped, and NER fell back to guessing — which let a
# Spanish model run on English pages and mislabel their entities. Normalise both
# shapes to the model code here so the declared language is what actually loads.
_LANGUAGE_ALIASES = {
    "en": "en", "eng": "en", "english": "en", "ingles": "en", "inglés": "en",
    "es": "es", "spa": "es", "spanish": "es",
    "espanol": "es", "español": "es", "castellano": "es",
    "fr": "fr", "fra": "fr", "french": "fr", "francais": "fr", "français": "fr",
    "de": "de", "ger": "de", "deu": "de", "german": "de", "deutsch": "de",
    "pt": "pt", "por": "pt", "portuguese": "pt", "portugues": "pt", "português": "pt",
}


def normalize_language(language: str | None) -> str | None:
    """Map a language name or code to a bundled spaCy model code, or None.

    Accepts ISO codes ("en", "es", region-tagged "en-US") and canonical
    English names ("English", "Spanish"). Returns None when the value is
    empty, ``auto``, or a language with no model in ``_MODEL_PREFERENCE`` —
    the caller then detects the language from the text rather than forcing
    a wrong one.
    """
    if not language:
        return None
    key = language.strip().casefold()
    if key in {"", "auto"}:
        return None
    base = re.split(r"[-_]", key, maxsplit=1)[0]
    code = _LANGUAGE_ALIASES.get(key) or _LANGUAGE_ALIASES.get(base)
    return code if code in _MODEL_PREFERENCE else None


def extract_entities(text: str, language: str | None = None, model: str | None = None, *,
                     background: bool = False) -> list[EntitySpan]:
    """Run spaCy NER over ``text`` and return Fichero-typed spans.

    ``language`` overrides the heuristic guess. ``model`` pins the pipeline: that one runs and no other, and
    `PipelineMissing` is raised when it is not on this Mac (`runtime.spacy.pin-is-honoured`). Unpinned, returns
    an empty list when no pipeline for the language is available — callers should treat this as "LLM gets to do
    all the work" and continue rather than fail.

    Spans are deduplicated on (text, fichero_type) within a single
    call so identical mentions ("Davidson" appearing 6 times on the
    same page) collapse to one span with the earliest offsets.

    ``background`` (the import's NLP drafts): it waits while work a person started waits for the pipeline (#5690).
    """
    if not text or not text.strip():
        return []

    if language:
        lang = language
    else:
        from fichero_server.llm.multilingual import detect_language

        found = detect_language(text)
        if not found.is_reliable:
            return []
        lang = found.language

    # Serialise load + inference + Doc reads on the shared, non-thread-safe
    # pipeline (see _spacy_lock). Concurrent callers queue here rather than
    # crashing — "delay not fail".
    with _turn(background):
        nlp = _load_named(model) if model else _load_pipeline(lang)
        if nlp is None:
            return []

        label_map = _SPACY_TO_FICHERO_ES if lang == "es" else _SPACY_TO_FICHERO_EN
        doc = nlp(text)

        seen: dict[tuple[str, str], EntitySpan] = {}
        written: dict[tuple[str, str], list[tuple[int, int]]] = {}
        for ent in doc.ents:
            fichero_type = label_map.get(ent.label_)
            if not fichero_type:
                continue
            # Display surface form: dotted paleographic text ("Antonio.de.guzman")
            # reads naturally. Offsets stay on the original span so a highlight
            # still lands; the cleaned form also drives dedup, so a dotted and a
            # spaced mention of the same name collapse.
            name = readable_surface_form(ent.text)
            if fichero_type == "person":
                # Stop the name at a trailing residence/role descriptor so the
                # same person's mentions collapse to one entity, not fragment.
                name = trim_person_name(name)
            key = (name, fichero_type)
            # The name's own stretch: a span that ran on past the trimmed name is cut back to it.
            end = ent.start_char + len(name) if name and ent.text.startswith(name) else ent.end_char
            written.setdefault(key, []).append((ent.start_char, end))
            if key in seen:
                # Keep the earliest occurrence — the LLM later sees this
                # one span and can include the parenthetical variants
                # via alternative_spellings.
                continue
            seen[key] = EntitySpan(
                text=name,
                fichero_type=fichero_type,
                start=ent.start_char,
                end=ent.end_char,
                label=ent.label_,
            )
    return [dataclasses.replace(span, occurrences=tuple(written[key])) for key, span in seen.items()]


def cluster_aliases(spans: list[EntitySpan]) -> dict[EntitySpan, list[str]]:
    """Group spans whose text is one a substring of another into
    alias clusters.

    Use case: ``Davidson`` and ``Davidson [Deibinson]`` and
    ``[Deibinson]`` all reference the same person — spaCy detects all
    three as separate PERSON spans, but they belong together. The
    cluster picks the longest as canonical and treats the others as
    aliases.

    Returns a dict mapping each canonical span → list of alias surface
    forms. Spans that aren't a member of any cluster appear as keys
    with an empty alias list.
    """
    # Sort by length descending so longer spans (likely canonical
    # forms) anchor the clusters.
    by_length = sorted(spans, key=lambda s: -len(s.text))
    clusters: dict[EntitySpan, list[str]] = {}
    tokens_of: dict[str, frozenset[str]] = {}

    for span in by_length:
        st = tokens_of.setdefault(span.text, _name_tokens(span.text))
        absorbed = False
        for canonical in clusters:
            if canonical.fichero_type != span.fichero_type:
                continue
            ct = tokens_of.setdefault(canonical.text, _name_tokens(canonical.text))
            # WHOLE-TOKEN subset, not character substring. Raw substring merged
            # distinct people who merely share letters — "Ana"⊂"Susana",
            # "Juan"⊂"Juana", "Luis"⊂"Luisa", "Mari"⊂"María" — a disaster on a
            # Spanish corpus. Requiring the shorter name's tokens to ALL be
            # whole tokens of the longer keeps the real cases ("Davidson" and
            # "[Deibinson]" under "Davidson [Deibinson]") and drops the false
            # ones. Empty token sets never match.
            if st and ct and (st <= ct or ct <= st):
                if span.text != canonical.text and span.text not in clusters[canonical]:
                    clusters[canonical].append(span.text)
                absorbed = True
                break
        if not absorbed:
            clusters[span] = []

    return clusters


def _name_tokens(text: str) -> frozenset[str]:
    """Accent/case/punct-folded whole-word tokens of a name, for subset tests.

    ``_fold_word`` strips surrounding brackets and accents, so "[Deibinson]"
    and "Deibinson" fold to the same token and "María" to "maria". Empty tokens
    (a word that was pure punctuation) are dropped.
    """
    return frozenset(t for t in (_fold_word(w) for w in text.split()) if t)


__all__ = [name for name in globals() if not name.startswith("__")]
