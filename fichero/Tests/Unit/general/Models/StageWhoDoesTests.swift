//
//  StageWhoDoesTests.swift
//  FicheroTests
//
//  #5838: Find Lines says on screen which finders can find lines; no other stage says it.
//

@testable import Fichero
import FicheroAPIClient
import XCTest

final class StageWhoDoesTests: XCTestCase {
    func testFindLinesNamesTheLineFindersAndSaysCloudModelsCannot() throws {
        let words = try XCTUnwrap(StageCandidateChooser.whoDoes(stageId: "find-lines"))
        for name in ["Kraken", "Apple Vision", "Cloud vision models can't find lines"] {
            XCTAssertTrue(words.contains(name), name)
        }
    }

    func testOtherStagesSayNothing() {
        XCTAssertNil(StageCandidateChooser.whoDoes(stageId: "read"))
    }

    /// The chooser draws the engine's list for the stage and adds none: a Find Lines list of line finders stays exactly that.
    func testTheChooserListsOnlyTheFindersTheEngineOffersForFindLines() throws {
        let list = try JSONDecoder().decode([Components.Schemas.ModelCandidate].self, from: Data("""
        [{"id":"kraken","name":"Kraken","source":"shipped","offered_because":"","pin":{},"jobs":["find-lines"],
          "open_licence":true,"size":"","measured":"","in_recipe_rules":true,"runs_where":"this_mac",
          "availability":"installed","availability_words":"On this Mac","other_period":false,"compared_by_default":true},
         {"id":"apple","name":"Apple Vision","source":"shipped","offered_because":"","pin":{},"jobs":["find-lines"],
          "open_licence":true,"size":"","measured":"","in_recipe_rules":true,"runs_where":"this_mac",
          "availability":"installed","availability_words":"On this Mac","other_period":false,"compared_by_default":true}]
        """.utf8))
        XCTAssertEqual(StageCandidateChooser.split(list).fitting.map(\.name), ["Kraken", "Apple Vision"])
        XCTAssertTrue(StageCandidateChooser.split(list).otherPeriods.isEmpty)
        XCTAssertTrue(list.allSatisfy { $0.jobs.contains("find-lines") })
        XCTAssertFalse(list.map(\.name).contains { $0.contains("Opus") })
    }
}
