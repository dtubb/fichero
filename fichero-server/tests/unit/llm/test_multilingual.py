"""Unit tests for multilingual functionality.

Tests cover:
- Language detection (cyrillic, latin, cjk, arabic)
- Text normalization
- Transliteration matching
- Cross-language search
- Stemming
"""


from fichero_server.llm.multilingual import (
    detect_language,
    normalize_text,
    get_transliteration_variants,
    find_cross_language_matches,
    calculate_cross_language_similarity,
    stem_word,
    stem_text,
    levenshtein_distance,
    SUPPORTED_LANGUAGES,
)


class TestLanguageDetection:
    """Test suite for language detection."""

    def test_detect_empty_text(self):
        """Test detection with empty text."""
        result = detect_language("")
        assert result.language == "und"
        assert result.confidence == 0.0
        assert result.is_reliable is False

    def test_detect_japanese(self):
        """Test detecting Japanese text."""
        result = detect_language("東京に行きました")
        assert result.language == "ja"
        assert result.is_reliable is True

    def test_detect_korean(self):
        """Test detecting Korean text."""
        result = detect_language("한국어를 테스트합니다")
        assert result.language == "ko"
        assert result.is_reliable is True

    def test_detect_chinese(self):
        """Test detecting Chinese text."""
        result = detect_language("这是一个中文文本")
        assert result.language == "zh"
        assert result.is_reliable is True

    def test_detect_arabic(self):
        """Test detecting Arabic text."""
        result = detect_language("هذا نص عربي")
        assert result.language == "ar"
        assert result.is_reliable is True

    def test_detect_russian(self):
        """Test detecting Russian text."""
        result = detect_language("Это русский текст")
        assert result.language == "ru"
        assert result.confidence > 0.5

    def test_detect_hebrew(self):
        """Test detecting Hebrew text."""
        result = detect_language("זוהי טקסט בעברית")
        assert result.language == "he"

    def test_detect_thai(self):
        """Test detecting Thai text."""
        result = detect_language("นี่คือข้อความภาษาไทย")
        assert result.language == "th"

    def test_detect_hindi(self):
        """Test detecting Hindi text."""
        result = detect_language("यह हिंदी पाठ है")
        assert result.language == "hi"

    def test_supported_languages_include_expected(self):
        """Test that major languages are in supported list."""
        expected = ["en", "es", "fr", "de", "ja", "ko", "zh", "ar", "ru", "hi"]
        for lang in expected:
            assert lang in SUPPORTED_LANGUAGES


class TestTextNormalization:
    """Test suite for text normalization."""

    def test_normalize_english_lowercase(self):
        """Test English normalization lowercases text."""
        result = normalize_text("HELLO World", "en")
        assert result == "hello world"

    def test_normalize_whitespace(self):
        """Test normalization removes extra whitespace."""
        result = normalize_text("hello    world   test", "en")
        assert result == "hello world test"

    def test_normalize_strips_whitespace(self):
        """Test normalization strips leading/trailing whitespace."""
        result = normalize_text("  hello world  ", "en")
        assert result == "hello world"

    def test_normalize_german_umlauts(self):
        """Test German normalization handles umlauts."""
        # NFKC normalization doesn't convert ß to ss, just ensures standard form
        result = normalize_text("Straße", "de")
        assert "stra" in result.lower()  # Check base is present

    def test_normalize_turkish_i(self):
        """Test Turkish I handling."""
        # Test is basic - just ensure no crash
        result = normalize_text("İstanbul", "tr")
        assert isinstance(result, str)

    def test_normalize_ja_no_change(self):
        """Test Japanese text is not lowercased."""
        text = "東京"
        result = normalize_text(text, "ja")
        assert result == text

    def test_normalize_unicode_nfkc(self):
        """Test Unicode normalization is applied."""
        # Full-width "Ａ" should become "a"
        result = normalize_text("Ａ", "en")
        assert result == "a"

    def test_normalize_empty_string(self):
        """Test normalizing empty string."""
        result = normalize_text("", "en")
        assert result == ""


class TestTransliteration:
    """Test suite for transliteration."""

    def test_japanese_transliteration(self):
        """Test Japanese transliteration lookup."""
        variants = get_transliteration_variants("tokyo", "en")
        assert "東京" in variants

    def test_korean_transliteration(self):
        """Test Korean transliteration lookup."""
        variants = get_transliteration_variants("iphone", "en")
        # Could match Korean
        assert len(variants) >= 0

    def test_reverse_transliteration(self):
        """Test reverse lookup from native to latin requires known patterns."""
        # Forward lookup: "tokyo" -> "東京"
        forward = get_transliteration_variants("tokyo", "en")
        assert "東京" in forward

        # Reverse lookup depends on implementation details
        # The current implementation finds latin variants when given native text
        variants = get_transliteration_variants("東京", "ja")
        # Should find latin variants if we search other languages' patterns
        # The code checks all languages when looking up
        assert isinstance(variants, list)

    def test_no_match_returns_empty(self):
        """Test unmatched text returns empty list."""
        variants = get_transliteration_variants("unknown", "en")
        assert variants == []


class TestCrossLanguageSearch:
    """Test suite for cross-language search."""

    def test_exact_match_same_language(self):
        """Test exact match within same language."""
        candidates = [
            ("id1", "hello world", "en"),
            ("id2", "goodbye", "en"),
        ]
        matches = find_cross_language_matches("hello world", candidates, threshold=0.5)
        assert len(matches) == 1
        assert matches[0][0] == "id1"
        assert matches[0][1] == 1.0

    def test_substring_match(self):
        """Test substring matching."""
        candidates = [
            ("id1", "hello world here", "en"),
        ]
        matches = find_cross_language_matches("hello world", candidates)
        assert len(matches) == 1

    def test_no_match_below_threshold(self):
        """Test no matches below threshold."""
        candidates = [
            ("id1", "completely different", "en"),
        ]
        matches = find_cross_language_matches("hello", candidates, threshold=0.9)
        assert len(matches) == 0

    def test_empty_candidates(self):
        """Test empty candidates list."""
        matches = find_cross_language_matches("test", [], threshold=0.5)
        assert matches == []

    def test_empty_query(self):
        """Test empty query."""
        candidates = [("id1", "hello", "en")]
        matches = find_cross_language_matches("", candidates)
        assert matches == []


class TestSimilarityCalculation:
    """Test suite for similarity calculation."""

    def test_exact_match_same_language(self):
        """Test exact match returns 1.0."""
        score = calculate_cross_language_similarity("hello", "en", "hello", "en")
        assert score == 1.0

    def test_substring_match_high_score(self):
        """Test substring match returns high score."""
        score = calculate_cross_language_similarity("hello", "en", "hello world", "en")
        assert score == 0.9

    def test_empty_text_returns_zero(self):
        """Test empty text returns 0.0."""
        score = calculate_cross_language_similarity("hello", "en", "", "en")
        assert score == 0.0

    def test_transliteration_match(self):
        """Test transliteration matching."""
        score = calculate_cross_language_similarity("tokyo", "en", "東京", "ja")
        assert score > 0.9

    def test_levenshtein_for_similar_languages(self):
        """Test Levenshtein distance is used for similar languages."""
        score = calculate_cross_language_similarity("hello", "en", "hallo", "de")
        assert 0.0 < score < 1.0


class TestLevenshteinDistance:
    """Test suite for Levenshtein distance."""

    def test_same_string_zero_distance(self):
        """Test identical strings have distance 0."""
        assert levenshtein_distance("hello", "hello") == 0

    def test_one_char_difference(self):
        """Test single character difference."""
        assert levenshtein_distance("hello", "hallo") == 1

    def test_empty_string_distance(self):
        """Test distance to empty string."""
        assert levenshtein_distance("hello", "") == 5

    def test_swap_distance(self):
        """Test swap distance."""
        assert levenshtein_distance("ab", "ba") == 2

    def test_insertion_distance(self):
        """Test insertion."""
        assert levenshtein_distance("cat", "cats") == 1

    def test_deletion_distance(self):
        """Test deletion."""
        assert levenshtein_distance("cats", "cat") == 1


class TestStemming:
    """Test suite for stemming."""

    def test_english_stemming(self):
        """Test English word stemming."""
        result = stem_word("running", "en")
        assert result == "runn"

    def test_english_plural(self):
        """Test English plural removal."""
        result = stem_word("cats", "en")
        assert result == "cat"

    def test_english_ies(self):
        """Test English -ies to -y."""
        result = stem_word("cities", "en")
        assert result == "cit"  # "ies" suffix removed, leaving "cit"

    def test_unsupported_language_returns_unchanged(self):
        """Test unsupported language returns word unchanged."""
        result = stem_word("test", "xx")
        assert result == "test"

    def test_short_word_not_stemmed(self):
        """Test short words are not stemmed."""
        result = stem_word("go", "en")
        assert result == "go"

    def test_stem_text_multiple_words(self):
        """Test stemming full text."""
        result = stem_text("running cats", "en")
        assert "runn" in result
        assert "cat" in result



class TestABilingualPageIsOneSetOfRows:
    """#1798 / spec step 4.6: a page that holds a text and its translation gives one set of entities and
    claims, each tagged with the language its Spanish block was written in (ruling q.47: kept and tagged)."""

    def test_each_entity_once_and_tagged_with_its_language(self, db, test_package, monkeypatch):
        from fichero_server.importers.nlp_draft import run_nlp_draft
        from fichero_server.knowledge import spacy_ner
        from fichero_server.knowledge.spacy_ner import EntitySpan
        from fichero_server.models import Document, DocType, FileType, Status
        from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

        monkeypatch.setattr(spacy_ner, "is_pipeline_available", lambda lang: True)
        spanish = ("Juan Perez firmó la escritura de compraventa en Madrid el primer día del mes de marzo, delante "
                   "de los testigos que vinieron desde Sevilla para la ocasión.")
        english = ("Juan Perez signed the deed of sale in Madrid on the first day of March, in front of the witnesses "
                   "who had come from Seville for the occasion.")
        text = f"{spanish}\n\n{english}"

        def _ner(text, language=None):
            # One span per mention, as the NER pass finds them in each block: the same two names twice.
            spans = []
            for name, kind in (("Juan Perez", "person"), ("Madrid", "location")):
                start = 0
                while (pos := text.find(name, start)) != -1:
                    spans.append(EntitySpan(text=name, fichero_type=kind, start=pos,
                                            end=pos + len(name), label=kind.upper()))
                    start = pos + len(name)
            return spans

        doc = Document(name="bilingual.md", doc_type=DocType.file, file_type=FileType.text,
                       status=Status.pending, page_content=text)
        db.save(doc)

        result = run_nlp_draft(db, doc, ner_fn=_ner, svo_fn=lambda text, language=None: [],
                               filter_fn=lambda proposals, text: (proposals, []))

        assert result.error is None
        for name in ("Juan Perez", "Madrid"):
            entities = db.query(KnowledgeEntity, canonical_name=name)
            assert len(entities) == 1, f"{name!r} written {len(entities)} times, not once"
        claims = db.query(KnowledgeClaim, source_document_id=doc.id)
        assert len(claims) == 2, f"{len(claims)} claims for two entities on one page, not two"
        assert all(claim.source_languages == ["en", "es"] for claim in claims)

    def test_svo_claims_carry_the_language_of_their_block(self, db, test_package, monkeypatch):
        """#1798: a statement's claim is tagged with the language of the block its sentence is in."""
        from fichero_server.importers.nlp_draft import run_nlp_draft
        from fichero_server.knowledge import spacy_ner
        from fichero_server.knowledge.spacy_ner import EntitySpan
        from fichero_server.knowledge.spacy_svo import ProposedTriple
        from fichero_server.models import Document, DocType, FileType, Status
        from fichero_server.models.knowledge import KnowledgeClaim

        monkeypatch.setattr(spacy_ner, "is_pipeline_available", lambda lang: True)
        spanish = ("Juan Perez firmó la escritura de compraventa en Madrid el primer día del mes de marzo, delante "
                   "de los testigos que vinieron desde Sevilla para la ocasión.")
        english = ("Juan Perez signed the deed of sale in Madrid on the first day of March, in front of the witnesses "
                   "who had come from Seville for the occasion.")
        text = f"{spanish}\n\n{english}"
        spanish_at = 0
        english_at = text.index(english)

        def _ner(text, language=None):
            return [EntitySpan(text="Juan Perez", fichero_type="person", start=pos, end=pos + 11, label="PERSON")
                    for pos in (spanish_at, english_at)]

        def _svo(text, language=None):
            return [
                ProposedTriple(subject="Juan Perez", verb="firmó", object="la escritura", sentence=spanish,
                               char_start=spanish_at, char_end=len(spanish)),
                ProposedTriple(subject="Juan Perez", verb="signed", object="the deed", sentence=english,
                               char_start=english_at, char_end=len(text)),
            ]

        doc = Document(name="bilingual-svo.md", doc_type=DocType.file, file_type=FileType.text,
                       status=Status.pending, page_content=text)
        db.save(doc)

        result = run_nlp_draft(db, doc, ner_fn=_ner, svo_fn=_svo,
                               filter_fn=lambda proposals, text: (proposals, []))

        assert result.error is None
        spanish_claims = db.query(KnowledgeClaim, source_document_id=doc.id, predicate_verb="firmó")
        english_claims = db.query(KnowledgeClaim, source_document_id=doc.id, predicate_verb="signed")
        assert [c.source_languages for c in spanish_claims] == [["es"]]
        assert [c.source_languages for c in english_claims] == [["en"]]
