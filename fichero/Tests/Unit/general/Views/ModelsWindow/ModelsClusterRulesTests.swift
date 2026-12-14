@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// `models.cluster.add-a-model` (#6588; the owner's brief: "there's no way to add a model to a cluster. Add one + at the
/// bottom of the list, with − to remove, scoped to models that can run there"): the add sheet offers only what the engine
/// says can run on that cluster, and the cluster's chosen models are cards that − takes off.
@Suite struct ModelsClusterRulesTests {
    private func candidate(_ id: String, on places: [Components.Schemas.PlaceOption]) -> Components.Schemas.ModelCandidate {
        .init(id: id, name: id, shortName: id, source: .huggingFace, offeredBecause: "found", pin: .init(),
              jobs: ["read-a-line"], openLicence: true, size: "2 GB", measured: "unmeasured", inRecipeRules: true,
              places: places, runsWhere: .thisMac, availability: .download, availabilityWords: "Download")
    }

    private func cluster(_ name: String, can: Bool) -> Components.Schemas.PlaceOption {
        .init(place: "cluster", name: name, can: can)
    }

    @Test func theAddSheetOffersOnlyWhatTheEngineSaysCanRunThereAndNotWhatIsAlreadyAdded() {
        let all = [candidate("a", on: [cluster("ACENET", can: true)]), candidate("b", on: [cluster("ACENET", can: false)]),
                   candidate("c", on: [cluster("Cedar", can: true)]), candidate("d", on: [cluster("ACENET", can: true)])]
        #expect(ModelsClusterRules.runnable(all, on: "ACENET", chosen: ["d"]).map(\.id) == ["a"])
    }

    @Test func aClustersModelsAreAddedCardsThatMinusTakesOffEvenOnesTheFinderNoLongerLists() {
        let cards = ModelsClusterRules.cards(["a", "gone"], candidates: [candidate("a", on: [])])
        #expect(cards.map(\.title) == ["a", "gone"])
        #expect(cards.allSatisfy { $0.state == .added })
        #expect(cards.map(\.removal) == [.chosen("a"), .chosen("gone")])
    }
}
