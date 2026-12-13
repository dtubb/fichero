@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// A step's place is a menu of the engine's own options (`where_it_runs.py`, #6816): the row lists them, an unavailable one
/// says the engine's reason, and a step the person put on Hugging Face Jobs says "Hugging Face Jobs".
struct RecipeStepPlaceTests {
    private func step(_ extra: String = "") throws -> Components.Schemas.RecipeStep {
        let json = #"{"id":"read","job":"read-a-line","uses_cloud":false,"runs_on":"this-mac","card":{"id":"kraken:x","note":"Kraken"}\#(extra)}"#
        return try JSONDecoder().decode(Components.Schemas.RecipeStep.self, from: Data(json.utf8))
    }

    private let options: [StepChoiceMenu.Place] = [
        .init(place: "this-mac", name: "this Mac", can: true, needs: "", why: "", blocked: ""),
        .init(place: "huggingface-jobs", name: "Hugging Face Jobs", can: false, needs: "",
              why: "add a Hugging Face token in Settings › AI to run it there", blocked: ""),
        .init(place: "cluster", name: "acenet", can: true, needs: "", why: "", blocked: "waits for the app's key and sign-in step")
    ]

    @MainActor @Test func theRowOffersTheEnginesOptionsAndNoOthers() throws {
        let store = RecipeSetupStore(client: FicheroClient(libraryPath: nil))
        let lines = RecipeStepsView.lines(for: try step(), store: store, inSetup: true, places: options)
        let picker = try #require(lines.compactMap { line -> PlacePicker? in
            if case .placePicker(let picker) = line { picker } else { nil }
        }.first)
        #expect(picker.options.map(\.place) == ["this-mac", "huggingface-jobs", "cluster"])
        #expect(picker.selectedName == "this Mac")
        #expect(!lines.contains { if case .place = $0 { true } else { false } }, "the menu replaces the plain line")
    }

    @MainActor @Test func anUnavailableOptionShowsTheEnginesReason() throws {
        let hf = options[1], cluster = options[2]
        #expect(!hf.isOffered)
        #expect(hf.unavailableReason == "add a Hugging Face token in Settings › AI to run it there")
        #expect(!cluster.isOffered)
        #expect(cluster.unavailableReason == "waits for the app's key and sign-in step")
        #expect(options[0].isOffered && options[0].unavailableReason == nil)
    }

    @MainActor @Test func aStepOnHuggingFaceJobsSaysSo() throws {
        let store = RecipeSetupStore(client: FicheroClient(libraryPath: nil))
        let on = options.map { StepChoiceMenu.Place(place: $0.place, name: $0.name, can: true, needs: "", why: "", blocked: "") }
        let lines = RecipeStepsView.lines(for: try step(#","place":"huggingface-jobs""#), store: store, inSetup: true, places: on)
        let picker = try #require(lines.compactMap { line -> PlacePicker? in
            if case .placePicker(let picker) = line { picker } else { nil }
        }.first)
        #expect(picker.selectedName == "Hugging Face Jobs")
    }

    @MainActor @Test func aStepWithOnePlaceKeepsTheStatement() throws {
        let store = RecipeSetupStore(client: FicheroClient(libraryPath: nil))
        let lines = RecipeStepsView.lines(for: try step(), store: store, inSetup: true, places: [options[0]])
        #expect(lines.contains(.place("On this Mac · Kraken", cloud: false)))
    }

    @MainActor @Test func theMenuTakesTheOptionsOfTheStepsPickedModel() {
        let picked = StepChoiceMenu.Candidate(card: "kraken:x", name: "Kraken", runsOn: "this-mac", isLocal: true, isPicked: true,
                                              isRecommended: true, isAvailable: true, needs: [], costUsd: nil, costWords: nil,
                                              places: options)
        let other = StepChoiceMenu.Candidate(card: "y", name: "Y", runsOn: "this-mac", isLocal: true, isPicked: false,
                                             isRecommended: false, isAvailable: true, needs: [], costUsd: nil, costWords: nil)
        let menu = StepChoiceMenu(step: "read", name: "Read", chosenBy: .setup, candidates: [other, picked])
        #expect(StepChoiceMenu.places(ofStep: "read", in: [menu]) == options)
        #expect(StepChoiceMenu.places(ofStep: "missing", in: [menu]).isEmpty)
    }

    @Test func setUpOpensTheModelsWindowAtThePlace() {
        #expect(ModelsWindowModel.Item.forPlace(options[1]) == .huggingFaceJobs)
        #expect(ModelsWindowModel.Item.forPlace(options[2]) == .cluster("acenet"))
        #expect(ModelsWindowModel.Item.forPlace(options[0]) == nil)
    }
}
