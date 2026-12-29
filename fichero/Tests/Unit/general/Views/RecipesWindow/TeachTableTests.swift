@testable import Fichero
import FicheroCore
import Foundation
import Testing

/// `training-window.stage.teacher-and-students`, `.worst-first`, `training-window.one-mechanism` and
/// `.switch.offered-within-the-margin` (#7715).
@MainActor
struct TeachTableTests {
    private func facts(unit: String = "lines", measure: String = "Error per character",
                       worst: [[String: Any]] = []) throws -> TeachViewFacts {
        let tree: [String: Any] = [
            "rows": [["kind": "step", "id": "s1", "name": "Read Each Line", "unit": unit,
                      "state": ["code": "enough", "text": "Enough"], "contract": ["measure": measure]]],
            "truth": ["pages": 12, "lines": 340, "others": ["count": 0]]
        ]
        let base: [String: Any] = ["model": "base", "at": "2026-11-01", "pages": 20, "error_per_step": 0.060, "range": [0.05, 0.07]]
        let mine: [String: Any] = ["model": "mine", "at": "2026-12-01", "pages": 20, "error_per_step": 0.042,
                                   "range": [0.03, 0.054], "worst_lines": worst]
        let trend: [String: Any] = [
            "lines": [["points": [base, mine], "new_because": NSNull()]],
            "switches": [["at": "2026-10-01", "from": ["trained": "old"], "to": ["trained": "base"], "by": "Ana"]]
        ]
        return try #require(TeachViewFacts(tree: tree, trend: trend, stepName: "Read Each Line"))
    }

    private let offer = TeachTableFacts.Offer(stepId: "s1", model: "mine", words: "mine beat base by 1.8 points on 20 pages.")

    @Test func aCandidateRowShowsScoreDifferenceAndVerdictBesideTheCurrentModel() throws {
        let table = TeachTableFacts(facts: try facts(), offers: [offer])
        #expect(table.headline == "mine beat base by 1.8 points on 20 pages.")
        #expect(table.rows.map(\.model) == ["base", "mine"])
        #expect(table.rows[0].isCurrent)
        #expect(table.rows[1].score == "4.2%, between 3.0% and 5.4%")
        #expect(table.rows[1].difference == "1.8 points better than base")
    }

    @Test func switchIsOfferedOnlyWhenTheGatePassedAndSaysWhy() throws {
        let passed = TeachTableFacts(facts: try facts(), offers: [offer])
        #expect(passed.rows[1].canUse)
        #expect(!passed.rows[0].canUse)
        let failed = TeachTableFacts(facts: try facts(), offers: [])
        #expect(!failed.rows[1].canUse)
        #expect(failed.rows[1].lost)
        #expect(failed.rows[1].verdict == "Better, but not past the noise band: not offered.")
        #expect(failed.headline == "No candidate beat the current model past the noise band on 20 pages.")
    }

    @Test func aReadingIsMarkedInBothTextsWhereItDiffers() {
        let marked = WorstLine(segment: "l1", truth: "the", reading: "tbe").marked
        #expect(marked.truth == "t[h]e")
        #expect(marked.reading == "t[b]e")
    }

    @Test func showErrorsKeepsTenWorstExamplesAndSaysWhenThereAreNone() throws {
        let many = (0..<12).map { ["segment": "l\($0)", "truth": "the", "reading": "tbe"] as [String: Any] }
        #expect(TeachTableFacts(facts: try facts(worst: many), offers: []).worst.count == 10)
        #expect(TeachTableFacts(facts: try facts(), offers: []).worst.isEmpty)
    }

    @Test func aStageKindTheAppHasNeverSeenStillDraws() throws {
        let table = TeachTableFacts(facts: try facts(unit: "glyph clusters", measure: "Sign accuracy"), offers: [offer])
        #expect(table.rows.count == 2)
        #expect(try facts(unit: "glyph clusters", measure: "Sign accuracy").measureLine.hasPrefix("Sign accuracy: 4.2%"))
    }
}
