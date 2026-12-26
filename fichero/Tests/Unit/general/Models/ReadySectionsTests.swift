@testable import Fichero
import FicheroCore
import FicheroAPIClient
import Foundation
import Testing

/// Ready is grouped sections (#5840): the steps numbered in run order, then what runs by itself, the two optional parts,
/// and the last box.
struct ReadySectionsTests {
    @Test("each step is its own numbered box in run order, then the parts, the optional ones marked, Start last")
    func order() {
        let sections = ReadySection.order(steps: [(id: "s1", title: "Find Lines"), (id: "s2", title: "Read")])
        #expect(sections == [
            .step(number: 1, stepId: "s1", title: "Find Lines"), .step(number: 2, stepId: "s2", title: "Read"),
            .runsByItself, .checkOnYourPages, .keepAnExport, .start
        ])
        #expect(sections.map(\.title) == ["1. Find Lines", "2. Read", "What runs by itself", "Check on your pages",
                                          "Keep an export", "Start"])
        #expect(sections.filter(\.isOptional) == [.checkOnYourPages, .keepAnExport])
    }

    @Test("a training offer is a section of its own, before Start, only when there is one")
    func trainingOffer() {
        #expect(ReadySection.order(steps: [], offersTraining: true)
                == [.runsByItself, .checkOnYourPages, .keepAnExport, .trainOffer, .start])
        #expect(!ReadySection.order(steps: []).contains(.trainOffer))
    }

    @Test("with no steps the parts still follow in order")
    func noSteps() {
        #expect(ReadySection.order(steps: []) == [.runsByItself, .checkOnYourPages, .keepAnExport, .start])
    }
}

struct ReadyRefusalTests {
    @Test("a refusal names its step by id, or none")
    func refusalJob() {
        #expect(RecipeStartFields.stepId(ofRefusal: "step 1 (find-regions): no model") == "find-regions")
        #expect(RecipeStartFields.stepId(ofRefusal: "Nothing to run") == nil)
    }
}

/// `designer.ready.one-line-per-step-with-change` (#7186): Ready shows the recipe as it will run, one line per step with its one tool.
struct ReadyOneLinePerStepTests {
    @MainActor @Test("a recipe of four steps shows four lines, each naming its one tool")
    func fourStepsFourTools() throws {
        let tools = [("lines", "find-lines", "Kraken line finder"), ("read", "read-a-line", "Kraken CATMuS"),
                     ("correct", "correct", "Claude"), ("names", "find-names-tag-words", "spaCy names")]
        let steps = try tools.map { id, job, note -> Components.Schemas.RecipeStep in
            let json = #"{"id":"\#(id)","job":"\#(job)","card":{"id":"\#(id):card","note":"\#(note)"},"runs_on":"this-mac"}"#
            return try JSONDecoder().decode(Components.Schemas.RecipeStep.self, from: Data(json.utf8))
        }
        let store = RecipeSetupStore(client: FicheroClient(libraryPath: nil))
        #expect(ReadySection.order(steps: steps.map { (id: $0.id, title: store.title(of: $0)) })
            .filter { if case .step = $0 { true } else { false } }.count == 4)
        for (step, tool) in zip(steps, tools.map(\.2)) {
            let places = RecipeStepsView.lines(for: step, store: store, inSetup: true).compactMap { line -> String? in
                if case .place(let words, _) = line { words } else { nil }
            }
            #expect(places.count == 1, "one tool for \(step.id)")
            #expect(places.first?.contains(tool) == true)
        }
    }
}
