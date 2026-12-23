import CoreGraphics
import Foundation
import Testing

@testable import Fichero

/// `source.disagree.pick-a-candidate-with-its-origin-and-the-word-as-written` (#8492): the owner's page, four runs, "FICINI"
/// twice and "FISCINI" twice. Every candidate in the popover is actionable: choosing one sends the line's text with it in
/// the word's place and the readers that gave it; Edit… sends a typed reading with no proposers; the popover carries the
/// crop of the clicked word, or the line's picture when the word has no box.
@MainActor
struct DisagreementPickTests {
    nonisolated static let json = """
    {"page_id":"p","readers":[{"id":"f#1","label":"Gemini 3 Flash, run 1"},{"id":"f#2","label":"Gemini 3 Flash, run 2"},
      {"id":"p#1","label":"Gemini 3.1 Pro, run 1"},{"id":"p#2","label":"Gemini 3.1 Pro, run 2"}],
     "page_agreement":0.9,"normalised_as":"as_written","image_width":2000,"image_height":3000,
     "lines":[{"segment_id":"l1","reference_reader":"f#1","text":"Marsilio FICINI opera","agreement":0.9,
       "checked":{"text":"Marsilio FISCINI opera","by":"owner","at":"2026-12-23T10:00:00Z","proposed_by":["p#1","p#2"]},
       "words":[{"text":"Marsilio","char_start":0,"char_end":8,"agreement":1,"bbox":[100,200,300,60],
                 "variants":[{"text":"Marsilio","readers":["f#1","f#2","p#1","p#2"]}]},
                {"text":"FICINI","char_start":9,"char_end":15,"agreement":0.5,"bbox":[420,200,240,60],
                 "variants":[{"text":"FICINI","readers":["f#1","f#2"]},{"text":"FISCINI","readers":["p#1","p#2"]}]},
                {"text":"opera","char_start":16,"char_end":21,"agreement":1,
                 "variants":[{"text":"opera","readers":["f#1","f#2","p#1","p#2"]}]}]},
      {"segment_id":"l2","reference_reader":"f#1","text":"sine boxes","agreement":0.5,
       "words":[{"text":"sine","char_start":0,"char_end":4,"agreement":0.5,
                 "variants":[{"text":"sine","readers":["f#1","f#2"]},{"text":"siue","readers":["p#1","p#2"]}]}]}]}
    """

    private func page() throws -> ReadingDisagreement { try ReadingDisagreement.decode(Data(Self.json.utf8)) }
    private let ficini = ReadingDisagreement.WordRef(line: 0, word: 1)

    @Test func eachRowCarriesWhatChoosingItSendsAndWhoProposedIt() throws {
        let page = try page()
        let rows = page.variantRows(for: try #require(page.word(ficini)), inLine: 0)
        #expect(rows.map(\.choice) == ["FICINI", "FISCINI"])
        #expect(rows.map(\.readerIds) == [["f#1", "f#2"], ["p#1", "p#2"]])
    }

    @Test func choosingACandidateComposesTheLineWithItInTheWordsPlace() throws {
        let page = try page()
        #expect(page.lineText(choosing: "FISCINI", for: ficini) == "Marsilio FISCINI opera")
        #expect(page.lineText(choosing: "", for: ficini) == "Marsilio opera")
        #expect(page.lineText(choosing: "x", for: .init(line: 9, word: 0)) == nil)
    }

    @Test func thePopoverRowsAreActionableAndSendTheLineToThePick() throws {
        let page = try page()
        struct Picked { let segmentId: String, text: String, proposedBy: [String] }
        var picked: [Picked] = []
        let view = DisagreementPageView(state: .loaded(page), selected: .constant(nil), readWithAnotherModel: {},
                                        pick: { picked.append(Picked(segmentId: $0, text: $1, proposedBy: $2)) })
        let popover = view.wordPopover(page, ficini, try #require(page.word(ficini)))

        let lower = try #require(popover.rows.last)
        popover.choose(lower.choice, lower.readerIds)
        popover.choose("FICINO", [])  // Edit…: a reading no run gave

        #expect(picked.count == 2)
        #expect(picked[0].segmentId == "l1" && picked[0].text == "Marsilio FISCINI opera")
        #expect(picked[0].proposedBy == ["p#1", "p#2"])
        #expect(picked[1].text == "Marsilio FICINO opera" && picked[1].proposedBy.isEmpty)
        #expect(DisagreementWordPopover.editTitle == "Edit…")
    }

    @Test func thePopoverCarriesTheCropOfTheClickedWord() throws {
        let page = try page()
        let popover = DisagreementPageView(state: .loaded(page), selected: .constant(nil), readWithAnotherModel: {})
            .wordPopover(page, ficini, try #require(page.word(ficini)))
        // The word's box [420, 200, 240, 60], one height either side and half a height above and below.
        #expect(popover.crop == .page(CGRect(x: 360, y: 170, width: 360, height: 120)))
    }

    @Test func aWordWithNoBoxIsCutWithItsLinesBoxesAndALineWithNoneUsesTheLinesPicture() throws {
        let page = try page()
        let opera = ReadingDisagreement.WordRef(line: 0, word: 2)
        #expect(DisagreementCrop.of(page, opera) == .page(CGRect(x: 40, y: 170, width: 680, height: 120)))
        #expect(DisagreementCrop.of(page, .init(line: 1, word: 0)) == .line(segmentId: "l2"))
    }

    @Test func aCheckedLineSaysWhoProposedIt() throws {
        let checked = try #require(try page().lines[0].checked)
        #expect(checked.text == "Marsilio FISCINI opera")
        #expect(checked.proposedBy == ["p#1", "p#2"])
        #expect(try page().lines[1].checked == nil)
    }
}
