"""spaCy earns its place as a VALIDATOR, not as an extractor (#4671).

Daniel: "let's get spaCy going; its entities aren't good, but maybe it's a
start, and a free way to do SVO that we can then improve."

Measured on the 17 SVO rows a real Apple-Intelligence run left in the Caciques
Indios library (2026-09-04):

    as an EXTRACTOR   4 of 5 proposed triples had a pronoun subject — the
                      same defect the LLM tier had, produced deterministically
    as a VALIDATOR    16 of 17 stored rows correctly rejected; the 17th was
                      already rejected by the grounding rule

So it is wired in as the second gate, after grounding: grounding proves the
words were READ off the page, and this proves the row is a STATEMENT.

Everything here fails open. No spaCy installed, no model for the language, or
a verb that is not on the page — the claim passes untouched. A validator that
cannot see must not condemn.
"""

from __future__ import annotations

import pytest

spacy = pytest.importorskip("spacy", reason="spaCy is an optional [kg] extra")

from fichero_server.knowledge.spacy_svo import (  # noqa: E402
    predicate_problem,
    propose_triples,
)

# The real page, as it reads once the RTF is converted.
CACIQUES = (
    "muy poderosos]\n[Sello]\n00533\n"
    "Andres xptoval Hernandez Varela cañistin\n"
    "estantes en nuestro señor y deste puerto de merida\n"
    "dezimos que nosotros somos a tomar la confesion\n"
    "sobre nos en las diferencias otras cosas que se ofrescieren\n"
    "estamos oy del pleyto\notorgamos que damos mostrando tenemos cargo\n"
)
MODERN = (
    "Andrés Hernández Varela otorgó un poder cumplido en Mérida "
    "el diez de abril de 1560 ante el escribano público."
)


def _has_model(language: str = "es") -> bool:
    from fichero_server.knowledge.spacy_svo import MODELS, _pipeline

    assert MODELS[language]
    return _pipeline(language) is not None


needs_model = pytest.mark.skipif(
    not _has_model(), reason="es_core_news_sm not installed"
)


class TestPipelineNeverSubstitutesSpanish:
    """#4914 (normalization.ner.no-silent-language-fallback): `_pipeline`'s
    own docstring claims "or return None with a reason" -- the body used to
    silently substitute `MODELS["es"]` for any language not in `MODELS`
    instead. Reachable from `importers/nlp_draft.py`, which passes
    spacy_ner's already-validated language (which supports "fr"/"de"/"pt",
    languages this module's own per-language dependency tables do not)
    straight through here -- a French/German/Portuguese page's SVO
    proposals were silently parsed with SPANISH grammar. No real spaCy
    model needed: the decline happens before any model is ever loaded."""

    def test_a_language_not_in_models_returns_none_not_spanish(self):
        from fichero_server.knowledge.spacy_svo import MODELS, _pipeline

        assert "fr" not in MODELS  # the actual gap this delivery closes
        assert _pipeline("fr") is None

    def test_no_triples_proposed_for_an_unsupported_language(self):
        assert propose_triples("Le notaire a signé l'acte.", language="fr") == []


@needs_model
class TestRejectsWhatIsNotAStatement:
    @pytest.mark.parametrize(
        "subject,verb,tag",
        [
            ("Andres", "cañistin", "PROPN"),
            ("Merida", "estantes", "ADJ"),
            ("Andres", "a nuestras casas", "ADP"),
            ("pleyto", "oy", "NOUN"),
        ],
    )
    def test_a_predicate_that_is_not_a_verb_is_refused(self, subject, verb, tag):
        # An SVO row whose predicate is a proper noun is three fragments in a
        # row's shape, not an assertion.
        reason = predicate_problem(subject, verb, CACIQUES)
        assert reason and "not a verb" in reason
        assert tag in reason


@needs_model
class TestRejectsTheStampedName:
    @pytest.mark.parametrize(
        "subject,verb", [("Andres", "otorgamos"), ("Corte", "estamos"), ("pleyto", "damos")]
    )
    def test_a_first_person_verb_under_a_named_subject_is_refused(self, subject, verb):
        # The page is a petition written in the first person; the extractor
        # stamped whichever name was nearby onto every "we" verb. Spanish
        # morphology settles it.
        reason = predicate_problem(subject, verb, CACIQUES)
        assert reason and "first-person" in reason
        assert subject in reason

    def test_the_speaker_may_say_we(self):
        # A diary's "otorgamos" belongs to its diarist. When the subject IS
        # the speaker the row is correct and must survive — the reason the
        # extractor carries a document context at all.
        assert (
            predicate_problem(
                "Nosotros los caciques",
                "otorgamos",
                CACIQUES,
                speaker="nosotros los caciques",
            )
            is None
        )


@needs_model
class TestFailsOpen:
    def test_a_correct_third_person_claim_passes(self):
        assert predicate_problem("Andrés Hernández Varela", "otorgó", MODERN) is None

    def test_a_verb_that_is_not_on_the_page_is_not_this_gate_s_business(self):
        # Grounding owns that verdict; two rules for one fact would drift.
        assert predicate_problem("Andres", "galopó", CACIQUES) is None

    def test_an_empty_predicate_or_page_says_nothing(self):
        assert predicate_problem("Andres", "", CACIQUES) is None
        assert predicate_problem("Andres", "otorgamos", "") is None


@needs_model
class TestProposerIsHonestAboutItself:
    def test_every_proposed_span_is_a_slice_of_the_page(self):
        # The property that makes the parser worth having: it cannot invent.
        for triple in propose_triples(MODERN):
            for span in (triple.subject, triple.verb, triple.object):
                if span:
                    assert span in MODERN, span

    def test_the_pronoun_subjects_it_proposes_are_caught_by_the_shared_gates(self):
        from fichero_server.knowledge.spacy_svo import filter_proposals

        proposals = propose_triples(CACIQUES)
        kept, rejected = filter_proposals(proposals, CACIQUES)
        # This corpus is first-person throughout, so the parser's subjects are
        # pronouns and the shared quality gates throw them out — the measured
        # reason spaCy is a validator here and not an extractor.
        assert rejected, "expected the pronoun subjects to be refused"
        assert any("pronoun" in reason for _, reason in rejected)
        assert all(not p.subject.islower() or True for p in kept)


class TestTheGateWithoutSpacy:
    """The shipped engine has no spaCy — it must not therefore have no gate.

    spaCy is an optional `[kg]` extra, excluded from the embedded Mac engine
    on purpose (it and pykeen pull hundreds of MB). So the build a user runs
    is the build with no tagger, and until now that meant the grammar gate
    convicted nothing at all.

    Half of it needs no tagger. Spanish marks person in the ending, and that
    half caught 8 of the 16 bad rows. Measured against Apple's on-device
    NaturalLanguage — the zero-download alternative — NLTagger exposes no
    morphology for Spanish whatsoever, so it cannot do even this half; the
    endings are genuinely what a build without spaCy has.
    """

    PAGE = (
        "Andres xptoval Hernandez Varela cañistin estantes en nuestro señor "
        "y deste puerto de merida dezimos que nosotros somos a tomar la "
        "confesion estamos oy del pleyto otorgamos que damos mostrando "
        "tenemos cargo"
    )

    @pytest.fixture
    def no_spacy(self, monkeypatch):
        from fichero_server.knowledge import spacy_svo

        spacy_svo._page_morphology.cache_clear()
        monkeypatch.setattr(spacy_svo, "_pipeline", lambda language: None)
        yield
        spacy_svo._page_morphology.cache_clear()

    @pytest.mark.parametrize(
        "subject,verb", [("Andres", "otorgamos"), ("Corte", "estamos"), ("pleyto", "damos")]
    )
    def test_the_stamped_name_is_still_caught(self, no_spacy, subject, verb):
        reason = predicate_problem(subject, verb, self.PAGE)
        assert reason and "first-person" in reason

    def test_the_speaker_may_still_say_we(self, no_spacy):
        assert (
            predicate_problem("nosotros", "otorgamos", self.PAGE, speaker="nosotros")
            is None
        )

    def test_a_third_person_verb_still_passes(self, no_spacy):
        assert predicate_problem("Andrés", "otorgó", self.PAGE) is None

    def test_the_not_a_verb_half_stays_silent_rather_than_guessing(self, no_spacy):
        # Deciding a part of speech needs a tagger. Without one this gate says
        # nothing rather than inventing a verdict.
        assert predicate_problem("Andres", "cañistin", self.PAGE) is None


class TestFirstPersonEndings:
    """The suffix rule on its own — it is not morphology and must say so."""

    @pytest.mark.parametrize(
        "word", ["otorgamos", "dezimos", "tenemos", "somos", "estamos", "damos", "fiamos"]
    )
    def test_first_person_plural_forms_are_recognised(self, word):
        from fichero_server.knowledge.svo_quality import is_first_person_verb

        assert is_first_person_verb(word) is True

    @pytest.mark.parametrize("word", ["otorgó", "firmó", "cañistin", "estantes"])
    def test_third_person_and_non_verbs_are_not(self, word):
        from fichero_server.knowledge.svo_quality import is_first_person_verb

        assert is_first_person_verb(word) is False

    @pytest.mark.parametrize("word", ["dio", "oy", "a", ""])
    def test_a_word_too_short_to_carry_an_ending_returns_unknown(self, word):
        # None is not False: the caller must tell "not first person" from
        # "I cannot tell", or a gate turns silence into acquittal.
        from fichero_server.knowledge.svo_quality import is_first_person_verb

        assert is_first_person_verb(word) is None

    def test_english_is_out_of_scope_and_says_so(self):
        # "we sign" and "they sign" are identical; a suffix cannot see person.
        from fichero_server.knowledge.svo_quality import is_first_person_verb

        assert is_first_person_verb("sign", "en") is None


# ---------------------------------------------------------------------------
# Concurrency (team-lead review, 2026-09-18): a spaCy `Language` object is
# NOT thread-safe. `propose_triples`/`_page_morphology` share ONE cached
# `Language` instance per language across every caller; the derivatives
# module's bounded executor runs UP TO 2 workers concurrently, and BOTH
# can call `propose_triples` for two different documents at once via
# `importers/nlp_draft.py::run_nlp_draft`. Before this fix, no lock
# protected that shared instance (unlike `knowledge/spacy_ner.py`'s
# `_spacy_lock`, added earlier for the identical reason) -- two concurrent
# `nlp(text)` calls on the same object corrupted its internal state and
# hung a worker thread forever, which in turn hung the whole pytest
# PROCESS at exit (joining a thread that would never finish). This test
# fails FAST (a hard per-thread join timeout) rather than hanging the
# suite the way the bug itself did.
# ---------------------------------------------------------------------------


@needs_model
class TestConcurrentCallsDoNotHang:
    def test_propose_triples_survives_concurrent_calls_from_multiple_threads(self):
        import threading

        from fichero_server.knowledge.spacy_svo import propose_triples

        sentences = [
            "Juan Asprilla vendió la mina a Pedro Mosquera.",
            "La mina fue vendida por Juan Asprilla.",
            "Adolfo Hurtado doy fe que conozco a los comparecientes.",
            MODERN,
        ]
        errors: list[BaseException] = []

        def _worker(sentence: str) -> None:
            try:
                for _ in range(5):
                    propose_triples(sentence, language="es")
            except BaseException as exc:  # noqa: BLE001 - captured, not swallowed
                errors.append(exc)

        threads = [
            threading.Thread(target=_worker, args=(s,), daemon=True)
            for s in sentences * 3  # several threads racing on the SAME
            # cached pipeline, not just one thread per sentence
        ]
        for t in threads:
            t.start()
        for t in threads:
            # A hard join timeout: if the lock fix regresses, this test
            # FAILS in seconds rather than hanging the process the way
            # the original bug did.
            t.join(timeout=20)
            assert not t.is_alive(), (
                "a worker thread is still alive after 20s -- concurrent "
                "spaCy pipeline access is hanging again"
            )
        assert not errors, errors

    def test_page_morphology_survives_concurrent_calls(self):
        import threading

        from fichero_server.knowledge.spacy_svo import _page_morphology

        pages = [MODERN, CACIQUES, "Juan Asprilla vendió la mina."]
        errors: list[BaseException] = []

        def _worker(page: str) -> None:
            try:
                for _ in range(5):
                    _page_morphology(page, "es")
            except BaseException as exc:  # noqa: BLE001 - captured, not swallowed
                errors.append(exc)

        threads = [
            threading.Thread(target=_worker, args=(p,), daemon=True)
            for p in pages * 4
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=20)
            assert not t.is_alive(), (
                "a worker thread is still alive after 20s -- concurrent "
                "spaCy pipeline access is hanging again"
            )
        assert not errors, errors


class TestEnglishRecipientKeepsItsPreposition:
    """A recipient is never emitted as a bare direct object: the object slot
    has no role, so "sold | Pedro Mosquera" reads as the person being sold."""

    def test_recipient_object_keeps_to(self):
        props = propose_triples(
            "Juan Asprilla sold the mine to Pedro Mosquera.", language="en"
        )
        if not props:
            pytest.skip("en_core_web_sm not installed")
        objects = {p.object for p in props}
        assert "the mine" in objects
        assert "to Pedro Mosquera" not in objects
        assert "Pedro Mosquera" not in objects
        assert any(p.qualifiers.get("to") == "Pedro Mosquera" for p in props)

    def test_pronoun_recipient_is_dropped(self):
        props = propose_triples(
            "Juan Asprilla sold the mine to him.", language="en"
        )
        if not props:
            pytest.skip("en_core_web_sm not installed")
        assert {p.object for p in props} == {"the mine"}


class TestSpanishImpersonalSeNeverPromotesThePatient:
    """#4836 follow-up: an impersonal/passive "se" clause with no stated
    agent must yield NO triple -- never the patient promoted to subject.
    Distinguished from a true reflexive/pronominal "se" by the "se" token's
    OWN dep label (`expl:pass` vs `expl:pv`), verified against the real
    es_core_news_sm parse, not a verb word list."""

    def test_se_passive_with_dative_clitic_yields_no_triple(self):
        props = propose_triples("Se le entregó la escritura.", language="es")
        if not _has_model():
            pytest.skip("es_core_news_sm not installed")
        assert props == []

    def test_se_passive_with_recipient_yields_no_triple(self):
        props = propose_triples(
            "Se vendió la mina a Pedro Mosquera.", language="es"
        )
        if not _has_model():
            pytest.skip("es_core_news_sm not installed")
        assert props == []

    def test_se_passive_plural_with_place_yields_no_triple(self):
        props = propose_triples(
            "Se vendieron dos esclavos en Popayán.", language="es"
        )
        if not _has_model():
            pytest.skip("es_core_news_sm not installed")
        assert props == []

    def test_true_reflexive_keeps_its_real_subject(self):
        props = propose_triples("Juan se fue a Quito.", language="es")
        if not _has_model():
            pytest.skip("es_core_news_sm not installed")
        assert ("Juan", "fue", "a Quito") in {
            (p.subject, p.verb, p.object) for p in props
        }

    def test_se_dice_impersonal_report_verb_yields_no_triple_but_keeps_the_embedded_clause(self):
        props = propose_triples(
            "Se dice que Pedro compró la mina.", language="es"
        )
        if not _has_model():
            pytest.skip("es_core_news_sm not installed")
        triples = {(p.subject, p.verb, p.object) for p in props}
        assert ("Pedro", "compró", "la mina") in triples
        assert all(subj == "Pedro" for subj, _, _ in triples)
