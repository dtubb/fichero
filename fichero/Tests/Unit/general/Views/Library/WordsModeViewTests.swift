//
//  WordsModeViewTests.swift
//  FicheroTests
//
//  terms.vocabulary.table-of-any-set (#7017): the Library offers a Words view mode, persisted under its own raw value,
//  whose table names the reading it counted. See docs/contributor_manual/specs/explore/concepts-and-terms.md.
//

@testable import Fichero
import FicheroAPIClient
import Testing

@MainActor
struct WordsModeViewTests {
    @Test("Words is a selectable Library view mode that persists and maps to its menu layout")
    func wordsIsAViewMode() {
        #expect(ViewDisplayMode.selectableCases.contains(.words))
        #expect(ViewDisplayMode.persisted("Words") == .words)
        #expect(ViewDisplayMode.words.libraryLayout == .words)
        #expect(LibraryLayout.words.displayMode == .words)
        #expect(!LibraryView.usesSpatialProjection(.words))
    }

    @Test("the table's head names the reading counted and what was read")
    func headingNamesTheReading() {
        let vocabulary = Components.Schemas.VocabularyResponse(
            kind: "transcription", level: nil, wordsRead: 10, linesRead: 3, tooUnsureToCount: 0, termCount: 1, terms: [], waitsFor: []
        )
        #expect(WordsModeView.heading(vocabulary) == "Counted: the transcription reading · 3 lines read · 10 words")
    }

    @Test("the table's head agrees each noun with its count")
    func headingInflectsOneLineAndOneWord() {
        let vocabulary = Components.Schemas.VocabularyResponse(
            kind: "transcription", level: nil, wordsRead: 1, linesRead: 1, tooUnsureToCount: 0, termCount: 1, terms: [], waitsFor: []
        )
        #expect(WordsModeView.heading(vocabulary) == "Counted: the transcription reading · 1 line read · 1 word")
    }

    @Test("first and last attestation show the year of their Julian day number")
    func yearOfAJulianDay() {
        #expect(WordsModeView.year(2_451_545) == "2000")
        #expect(WordsModeView.year(nil) == "–")
    }
}
