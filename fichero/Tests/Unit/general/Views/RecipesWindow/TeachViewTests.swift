@testable import Fichero
import FicheroCore
import Foundation
import Testing

/// `recipes-window.teach.view-holds-the-long-parts`, `training-window.stage.truth-listed-with-links` (counts and the others'
/// line), `.measure-fits-the-stage` and `.trend` (#7714).
@MainActor
struct TeachViewTests {
    private let tree: [String: Any] = [
        "rows": [["kind": "step", "id": "s1", "name": "Read Each Line", "unit": "lines",
                  "state": ["code": "enough", "text": "Enough to train"], "contract": ["measure": "Error per character"]]],
        "truth": ["editors_only": true, "pages": 12, "lines": 340, "others": ["count": 7, "by": []]]
    ]

    private func trend(_ points: [[String: Any]], newBecause: String? = nil) -> [String: Any] {
        ["lines": [["points": points, "new_because": newBecause as Any]],
         "switches": [["at": "2026-12-01", "from": ["trained": "base"], "to": ["trained": "mine"], "by": "Ana"]]]
    }

    private let point: [String: Any] = ["model": "mine", "at": "2026-12-01", "pages": 20, "error_per_step": 0.042,
                                        "range": [0.03, 0.054]]

    @Test func theTruthIsTheEditorsOnlyAndTheOthersAreOneLineBeneath() throws {
        let facts = try #require(TeachViewFacts(tree: tree, trend: nil, stepName: "read each line"))
        #expect(facts.stepId == "s1")
        #expect(facts.truthLine == "340 corrected lines on 12 pages, by the project's editors")
        #expect(facts.othersLine == "7 answers from other people: kept, not ground truth")
    }

    @Test func aStepWithNoCorrectionsAndNoEvaluationSaysSoInSentences() throws {
        var bare = tree
        bare["truth"] = ["pages": 0, "lines": 0, "others": ["count": 0]]
        let facts = try #require(TeachViewFacts(tree: bare, trend: nil, stepName: "Read Each Line"))
        #expect(facts.truthLine == TeachViewFacts.noTruthSentence)
        #expect(facts.othersLine == nil)
        #expect(facts.measureLine == TeachViewFacts.noEvaluationSentence)
    }

    @Test func theMeasureIsTheContractsWithItsRangeAndWhatItRestsOn() throws {
        let facts = try #require(TeachViewFacts(tree: tree, trend: trend([point]), stepName: "Read Each Line"))
        #expect(facts.measureLine == "Error per character: 4.2% for mine, between 3.0% and 5.4%, on 20 pages held out, 2026-12-01")
    }

    @Test func aPointWithTooFewPagesSaysThereIsNoRange() throws {
        var thin = point
        thin["range"] = NSNull()
        let facts = try #require(TeachViewFacts(tree: tree, trend: trend([thin]), stepName: "Read Each Line"))
        #expect(facts.lines[0].points[0].help == "mine, 2026-12-01, 20 pages, too few pages to give a range")
    }

    @Test func theTrendKeepsWhereTheModelChangedAndWhyANewLineBegan() throws {
        let facts = try #require(TeachViewFacts(tree: tree, trend: trend([point], newBecause: "different held-out set"),
                                                stepName: "Read Each Line"))
        #expect(facts.switches == [.init(date: "2026-12-01", from: "base", replacement: "mine", madeBy: "Ana")])
        #expect(facts.lines[0].newBecause == "different held-out set")
    }

    @Test func aStepNotInTheTreeHasNoFacts() {
        #expect(TeachViewFacts(tree: tree, trend: nil, stepName: "Find Lines") == nil)
    }
}
