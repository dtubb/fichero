@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// `models.cards.one-card-view` (#6588; owner 2026-12-13: "the green checkmark with the Delete beside it is unclear";
/// "Kraken and Whisper have the cards then below the models, that makes no sense"; "for Anthropic and Hugging Face we also
/// want cards"): every model is one card with one state and no button of its own; only what can be removed offers −.
@Suite struct ModelsCardRulesTests {
    private func entry(_ id: String, installed: Bool = false, supported: Bool = true, source: Components.Schemas.LocalModelSource? = nil)
        -> Components.Schemas.LocalModelCatalogEntry {
        .init(providerType: .kraken, modelId: id, displayName: id.capitalized, capabilities: ["segmentation"],
              installed: installed, downloadSizeBytes: 16_000_000, supported: supported,
              unsupportedReason: supported ? nil : "Needs macOS 15", licenseLabel: "CC-BY 4.0", source: source)
    }

    @Test func aLocalModelHasOneStateAndOnlyADownloadedOneCanBeRemoved() {
        let made = "Benjamin Kiessling and contributors"
        let onMac = ModelsCardRules.card(entry("catmus", installed: true), madeBy: made)
        #expect(onMac.state == .onThisMac && onMac.removal == .localModel("catmus"))
        #expect(onMac.madeBy == made && onMac.licence == "CC-BY 4.0" && onMac.capabilities == ["segmentation"])
        let builtIn = ModelsCardRules.card(entry("blla", installed: true, source: .bundled), madeBy: made)
        #expect(builtIn.state == .builtIn && builtIn.removal == nil)
        let toGet = ModelsCardRules.card(entry("tridis"), madeBy: made)
        #expect(toGet.removal == nil && toGet.localModelId == "tridis")
        guard case .download(let size) = toGet.state else { Issue.record("not a download"); return }
        #expect(!size.isEmpty && toGet.state.words == "Download \(size)")
        #expect(ModelsCardRules.card(entry("old", supported: false), madeBy: made).state == .unavailable("Needs macOS 15"))
    }

    @Test func aCloudModelIsAddedWithItsPriceAndCanBeRemoved() {
        let row = ModelsProviderRules.rows(
            catalog: [.init(type: "anthropic", name: "Anthropic", summary: "", isLocal: false, isBuiltin: false, hasKey: true)],
            added: [.init(type: "anthropic", enabled: true, hasKey: true, error: nil)])[0]
        let chosen = Components.Schemas.UserModelResponse(
            id: "m1", providerId: "p1", name: "Claude Sonnet", modelId: "claude-sonnet", capabilities: ["vision"],
            isDefault: false, enabled: true, inputCost: 3, outputCost: 15)
        let card = ModelsCardRules.card(chosen, provider: row)
        #expect(card.state == .added && card.removal == .chosen("m1") && card.madeBy == "Anthropic")
        #expect(card.price == "$3.00 in · $15.00 out per million tokens")
        #expect(ModelsCardRules.priceWords(in: nil, out: nil) == nil)
    }

    @Test func appleIntelligenceThatCannotRunHereSaysWhyAndRemovesNothing() {
        var row = ActivityModelEntry(id: "this-mac|Apple Intelligence|Foundation Models", name: "Foundation Models",
                                     place: .thisMac, provider: "Apple Intelligence", licence: "Apple")
        row.fitsHere = .wontFit
        row.fitsNote = "Not available in this build of Fichero, or on this Mac."
        let card = ModelsCardRules.card(row, madeBy: "Apple")
        #expect(card.state == .unavailable("Not available in this build of Fichero, or on this Mac."))
        #expect(card.removal == nil)
    }

    @Test func theInspectorSaysWhatItRanHereTodayAndItsFacts() {
        var row = ActivityModelEntry(id: "this-mac|Kraken|catmus", name: "catmus", place: .thisMac, provider: "Kraken")
        row.pagesToday = 240
        row.callsToday = 2
        let card = ModelsCardRules.withToday(ModelsCardRules.card(entry("catmus", installed: true), madeBy: "Kraken"), row: row)
        let lines = Dictionary(uniqueKeysWithValues: card.lines.map { ($0.label, $0.value) })
        #expect(lines["Here today"] == "240 pages · 2 calls")
        #expect(lines["By"] == "Kraken" && lines["Licence"] == "CC-BY 4.0" && lines["State"] == "On this Mac")
        #expect(lines["Price"] == nil)
    }

    @Test func cardsOnThisMacComeFirstThenDownloadsThenWhatCannotRun() {
        let cards = [entry("old", supported: false), entry("tridis"), entry("catmus", installed: true),
                     entry("blla", installed: true, source: .bundled)].map { ModelsCardRules.card($0, madeBy: nil) }
        #expect(ModelsCardRules.sorted(cards).map(\.title) == ["Blla", "Catmus", "Tridis", "Old"])
    }
}

/// `models.search.reaches-online-for-the-words` (#6588; owner 2026-12-13: "show reliability, success, etc."): a search
/// result's card says where it is and how far to trust it: what it reads, its years, its published accuracy, what is
/// measured here and why it is offered, with its download through the finder.
@Suite struct ModelsSearchCardTests {
    private func candidate(availability: Components.Schemas.CandidateAvailability, cer: Double? = 0.062)
        -> Components.Schemas.ModelCandidate {
        .init(id: "mlx:hf/acme/hands@main", name: "acme/hands", shortName: "Hands", source: .huggingFace,
              offeredBecause: "an MLX build on Hugging Face that runs on this Mac", pin: .init(),
              jobs: ["read-a-line"], scripts: ["Latn"], languages: ["de"], licence: "Apache-2.0", openLicence: true,
              size: "2.1 GB", cerPublished: cer, measured: "unmeasured until a bake-off", inRecipeRules: true,
              runsWhere: .thisMac, availability: availability, availabilityWords: "Download (2.1 GB)",
              link: "https://huggingface.co/acme/hands", madeBy: "acme on Hugging Face", period: "1600–1650",
              material: ["handwriting"])
    }

    @Test func aFoundModelSaysWhatItReadsAndHowFarToTrustIt() {
        let card = ModelsCardRules.card(candidate(availability: .download))
        #expect(card.title == "Hands" && card.madeBy == "acme on Hugging Face" && card.candidateId == "mlx:hf/acme/hands@main")
        #expect(card.state == .download("2.1 GB") && card.removal == nil)
        let lines = Dictionary(uniqueKeysWithValues: card.lines.map { ($0.label, $0.value) })
        #expect(lines["Reads"] == "handwriting · de · Latn")
        #expect(lines["Years"] == "1600–1650")
        #expect(lines["Published accuracy"] == "6.2% characters wrong")
        #expect(lines["Measured here"] == "unmeasured until a bake-off")
        #expect(card.lines.last?.label == "State")
        #expect(card.link?.absoluteString == "https://huggingface.co/acme/hands")
    }

    @Test func whereAFoundModelIsDecidesItsOneState() {
        #expect(ModelsCardRules.card(candidate(availability: .installed)).state == .onThisMac)
        #expect(ModelsCardRules.card(candidate(availability: .ships)).state == .builtIn)
        #expect(ModelsCardRules.card(candidate(availability: .elsewhere)).state == .elsewhere("Download (2.1 GB)"))
        let unmeasured = ModelsCardRules.card(candidate(availability: .download, cer: nil))
        #expect(!unmeasured.lines.contains { $0.label == "Published accuracy" })
    }
}
