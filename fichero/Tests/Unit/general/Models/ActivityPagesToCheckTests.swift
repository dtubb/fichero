@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// #7328: the Prepare Images stage's card in Activity's details says "Pages to check: N" with the count the engine sent
/// in the run status (`pages_to_check`); the app never counts it, and a stage that sent none says nothing.
@MainActor
struct ActivityPagesToCheckTests {
    private func cards(_ prepareStage: String) throws -> [ActivityDetails.StageCard] {
        let json = """
        {"id":"r1","kind":"run-a-recipe","name":"Run the recipe","subject":"r1","state":"done","done":3,"total":3,
         "stages":[\(prepareStage)],"children":[]}
        """
        let tree = try JSONDecoder().decode(Components.Schemas.JobTree.self, from: Data(json.utf8))
        return ActivityDetails.stageCards(of: ActivityJobNode(tree))
    }

    @Test func thePrepareStageSaysTheEnginesCount() throws {
        let prepare = try cards(#"{"steps":["prepare-the-image"],"card":"prepare","state":"done","pages_to_check":4}"#)
            .first { $0.id == "prepare-images" }
        #expect(try #require(prepare).made.contains("Pages to check: 4"))
    }

    @Test func aStageWithNoCountSaysNothing() throws {
        let prepare = try cards(#"{"steps":["prepare-the-image"],"card":"prepare","state":"done"}"#)
            .first { $0.id == "prepare-images" }
        #expect(try #require(prepare).made.allSatisfy { !$0.contains("Pages to check") })
    }
}
