@testable import Fichero
import Foundation
import Testing

/// `models.row.loaded-and-active`, `models.row.credit-and-limits`, `models.place.egress-from-the-address`,
/// `models.trained.are-rows`, `models.ground-truth.counts`, `models.row.what-unloading-gives-back`,
/// `models.row.installed-means-it-loads` (#6588): the rows say what the one answer already has.
struct ModelsRowsSayWhatTheAnswerHasTests {
    private let broken = ActivityModelEntry(id: "this-mac|MLX|chandra", name: "chandra", place: .thisMac, provider: "MLX",
                                            lastFailed: .init(words: "Model failed to load", kind: "model-broken", button: "retry"),
                                            modelType: "omlx", modelId: "chandra")

    @Test("a loaded row is filled, an idle one hollow, a working one has the green dot, a broken install a red X")
    func marks() {
        let loaded = ActivityModelEntry(id: "a", name: "a", place: .thisMac, provider: "Kraken", loaded: true, active: true)
        let idle = ActivityModelEntry(id: "b", name: "b", place: .thisMac, provider: "Kraken")
        #expect(ModelsWindowModel.mark(for: loaded) == "cpu.fill" && ModelsWindowModel.showsActiveDot(loaded))
        #expect(ModelsWindowModel.mark(for: idle) == "cpu" && !ModelsWindowModel.showsActiveDot(idle))
        #expect(ModelsWindowModel.mark(for: broken) == "xmark.circle.fill")
    }

    @Test("an installed model that will not load has Download again as its one button")
    func downloadAgain() {
        #expect(ModelsWindowModel.isBroken(broken))
        #expect(ModelsWindowModel.button(for: broken) == "Download again")
        #expect(ModelsWindowModel.fixVerbs.contains("Download again"))
        #expect(ModelsWindowModel.fixVerbs == ["Add Key…", "Retry", "Open provider page", "Download again"])
    }

    @Test("the place's egress, credit and calls in flight are read from the place, and are dashes where the answer has none")
    func placeLines() {
        let row = ActivityModelEntry(id: "c", name: "claude", place: .cloud, provider: "Anthropic")
        let place = ActivityModelEntry.SetUp(place: .cloud, provider: "Anthropic", egress: .provider, callsInFlight: 2, callsCap: 4,
                                             credit: .init(words: "Out of credit", kind: "no-credit", button: nil))
        let lines = ModelsWindowModel.placeLines(for: row, in: [place]).map { "\($0.label)=\($0.value)" }
        #expect(lines == ["Data goes to=The provider", "Credit=Out of credit", "Calls=2 of 4 calls in flight"])
        let none = ModelsWindowModel.placeLines(for: row, in: []).map(\.value)
        #expect(none == ["—", "—", "—"])
        #expect(ActivityModelEntry.Egress.thisMac.words == "Stays on this Mac")
    }

    @Test("a trained model is a row under Trained here, and its ground-truth counts are said with their names")
    func trained() {
        let model = ActivityModelEntry.Trained(
            id: "kraken-1", name: "My reader", kind: "kraken", sizeBytes: nil,
            groundTruth: ["pages": 120, "lines": 3400, "lines_checked_by_a_person": 900, "held_out_pages": 12])
        #expect(model.row.provider == "Trained here" && model.row.place == .thisMac)
        #expect(model.groundTruthWords == "120 pages · 3,400 lines · 900 checked by a person · 12 held out")
        #expect(ActivityModelEntry.Trained(id: "x", name: "x", kind: "k").groundTruthWords == "—")
        let answer = ActivityModelsAnswer.merged([ActivityModelsAnswer(trained: [model]), ActivityModelsAnswer(trained: [model])])
        #expect(answer.trained.count == 1)
    }

    @Test("Unload says which models it gave back, or that nothing was loaded")
    func unloadWords() {
        #expect(ModelsWindowModel.unloadWords(freed: ["blla", "small"]) == "Freed blla, small.")
        #expect(ModelsWindowModel.unloadWords(freed: []) == "No idle model was loaded, so nothing was freed.")
    }

    @Test("the pane's three 'Backend not connected' strings say Fichero Server")
    func serverWords() throws {
        let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        for file in ["AI/AISettingsView.swift", "AI/LocalModelsSettingsView.swift", "Knowledge/KnowledgeSettingsView.swift"] {
            let text = try String(contentsOf: root.appendingPathComponent("fichero/Views/Settings/\(file)"), encoding: .utf8)
            #expect(!text.contains("Backend not connected") && text.contains("Fichero Server not connected"))
        }
    }
}
