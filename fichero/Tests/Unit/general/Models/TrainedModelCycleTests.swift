@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The model Inspector's Model Cycle section and the start sheet Fine-tune… opens (#5941, #5440;
/// `compute.tune.loop-is-one-visible-cycle`, `compute.tune.start-sheet`, `training-window.stage.model-cycle-section`).
/// Through the real `TrainedModelsStore` over the generated client; only the transport is stubbed.
private final class ModelCycleEngine: URLProtocol {
    struct Seen { let path: String; let query: String; let body: [String: Any] }
    nonisolated(unsafe) static var seen: [Seen] = []
    /// The offer is open until it is taken.
    nonisolated(unsafe) static var taken = false
    /// The cycle read fails with this status when set.
    nonisolated(unsafe) static var cycleStatus = 200

    static let modelId = "kraken-trained-0f4e"
    static let score = #"{"policy":"diplomatic","reader":"kraken","error_per_step":0.05,"range":[0.04,0.06],"#
        + #""base":{"model":"kraken-mccatmus","error_per_step":0.08,"range":[0.07,0.09]}}"#
    static let offer = #"{"step":"read","model":"kraken-trained-0f4e","words":"better by 3.0 points","#
        + #""noise_band":0.01,"pages":20,"policy":"diplomatic","table":["#
        + #"{"model":"kraken-mccatmus","role":"current","error_per_step":0.08},"#
        + #"{"model":"kraken-trained-0f4e","role":"trained","error_per_step":0.05}]}"#

    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "model-cycle.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let path = request.url?.path ?? ""
        let body = (try? JSONSerialization.jsonObject(with: request.bodyOrStream())) as? [String: Any] ?? [:]
        Self.seen.append(Seen(path: path, query: request.url?.query ?? "", body: body))
        var json = "{}"
        var status = 200
        switch path {
        case "/api/training/models":
            json = #"{"models":[{"id":"kraken-trained-0f4e","name":"Notebook reader","kind":"kraken-reader","#
                + #""base":"kraken-mccatmus","training_set":{"pages":8,"lines":210},"may_publish":false},"#
                + #"{"id":"from-nothing","name":"From nothing","kind":"kraken-reader","may_publish":false}]}"#
        case "/api/training/cycle":
            status = Self.cycleStatus
            json = status == 200
                ? #"{"model":"kraken-trained-0f4e","facts":{"teacher":"google/gemini-3-flash-preview","#
                    + #""set":{"pages":8,"lines":210},"place":"huggingface-jobs","cost":0.6,"score":\#(Self.score),"#
                    + #""switch":"\#(Self.taken ? "not offered" : "offered")"},"#
                    + #""offer":\#(Self.taken ? "null" : Self.offer)}"#
                : #"{"detail":"the cycle could not be read"}"#
        case "/api/training/offers/take":
            Self.taken = true
            json = #"{"step":"read","model":"kraken-trained-0f4e","version":2}"#
        case "/api/training/start-sheet":
            json = #"{"recipe":"kraken-reader","base_model":"kraken-mccatmus","set":{"pages":8,"lines":210},"places":["#
                + #"{"place":"this-mac","label":"this Mac","cost_usd":null,"minutes":null,"allowed":true,"#
                + #""refusal":null},"#
                + #"{"place":"huggingface","label":"Hugging Face","cost_usd":0.6,"minutes":40.0,"allowed":true,"#
                + #""refusal":null},{"place":"acenet","label":"the cluster","cost_usd":null,"minutes":null,"#
                + #""allowed":false,"refusal":"Your places do not include the cluster."}]}"#
        default:
            break
        }
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

@MainActor
@Suite(.serialized)
struct TrainedModelCycleTests {
    private let modelId = ModelCycleEngine.modelId

    private func store() -> TrainedModelsStore {
        ModelCycleEngine.seen = []
        ModelCycleEngine.taken = false
        ModelCycleEngine.cycleStatus = 200
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ModelCycleEngine.self]
        return TrainedModelsStore(client: FicheroClient(
            baseURL: URL(string: "https://model-cycle.test")!, libraryPath: "/tmp/model-cycle.fichero",
            session: URLSession(configuration: configuration)
        ))
    }

    /// WHY: a set of one page read "1 pages", and the score line was joined from pieces no translation could reorder.
    @Test("the set size agrees in number, and the score line is one sentence for each shape of score")
    func theSetSizeAgreesInNumberAndTheScoreIsOneSentence() {
        #expect(ModelCycleFacts.setSize(["pages": 1, "lines": 1]) == "1 page, 1 line")
        #expect(ModelCycleFacts.setSize(["pages": 8, "lines": 210]) == "8 pages, 210 lines")
        #expect(ModelCycleFacts.setSize(["pages": 8]) == ModelCycleFacts.notRecorded)

        let percent = ModelNodeFacts.percent
        let base: [String: Any] = ["model": "kraken-mccatmus", "error_per_step": 0.08]
        #expect(ModelCycleFacts.score(["error_per_step": 0.05]) == percent(0.05))
        #expect(ModelCycleFacts.score(["error_per_step": 0.05, "range": [0.04, 0.06]])
            == "\(percent(0.05)) (\(percent(0.04)) to \(percent(0.06)))")
        #expect(ModelCycleFacts.score(["error_per_step": 0.05, "base": base])
            == "\(percent(0.05)); kraken-mccatmus \(percent(0.08))")
        #expect(ModelCycleFacts.score(["error_per_step": 0.05, "range": [0.04, 0.06], "base": base])
            == "\(percent(0.05)) (\(percent(0.04)) to \(percent(0.06))); kraken-mccatmus \(percent(0.08))")
        #expect(ModelCycleFacts.score(nil) == ModelNodeFacts.notEvaluated)
    }

    /// WHY: the loop was six facts in six places and an offer nobody could take from the app; the section shows them
    /// from one answer, and Take It is the one act that moves the recipe.
    @Test("the Model Cycle section shows the six facts and the offer, and Take It sends the step and the model")
    func theModelCycleSectionShowsTheSixFactsAndTakingBumpsTheVersion() async throws {
        let store = store()
        await store.loadCycle(modelId)

        let facts = try #require(store.cycles[modelId])
        #expect(facts.rows.map(\.label) == ["Teacher", "Training Set", "Trained On", "Cost", "Error per Step", "Switch"])
        #expect(facts.rows[0].value == "google/gemini-3-flash-preview")
        #expect(facts.rows[1].value == "8 pages, 210 lines")
        #expect(facts.rows[2].value == "Hugging Face Jobs")
        #expect(facts.rows[3].value == 0.6.formatted(.currency(code: "USD")))
        let percent = ModelNodeFacts.percent
        #expect(facts.rows[4].value
            == "\(percent(0.05)) (\(percent(0.04)) to \(percent(0.06))); kraken-mccatmus \(percent(0.08))")
        #expect(facts.rows[5].value == ModelCycleFacts.offered)
        let offer = try #require(facts.offer)
        #expect(offer.words == "better by 3.0 points")
        #expect(offer.table == [.init(label: "kraken-mccatmus", value: percent(0.08)),
                                .init(label: modelId, value: percent(0.05))])

        await store.takeOffer(modelId)

        let sent = try #require(ModelCycleEngine.seen.first { $0.path == "/api/training/offers/take" })
        #expect(sent.body["step_id"] as? String == "read" && sent.body["model"] as? String == modelId)
        let after = try #require(store.cycles[modelId])
        #expect(after.offer == nil, "read again after the take: the offer is gone")
        #expect(after.rows[5].value == ModelCycleFacts.notOffered)
        #expect(store.cycleNotes[modelId] == nil && !store.takingOffer.contains(modelId))

        await store.takeOffer(modelId)
        #expect(ModelCycleEngine.seen.filter { $0.path == "/api/training/offers/take" }.count == 1,
                "with no offer open, Take It sends nothing")
    }

    /// WHY: a failed read that blanked the section would hide what the person last saw.
    @Test("a cycle that cannot be read says why and keeps the last answer")
    func aFailedReadKeepsTheLastAnswer() async throws {
        let store = store()
        await store.loadCycle(modelId)
        let first = try #require(store.cycles[modelId])

        ModelCycleEngine.cycleStatus = 500
        await store.loadCycle(modelId)

        #expect(store.cycles[modelId] == first)
        #expect(store.cycleNotes[modelId] == "the cycle could not be read")
    }

    /// WHY: the engine's start sheet had no caller in the app. Fine-tune… on a model opens it for that model, with the
    /// model's own recipe, base and set, and shows each place's figures or that none was measured.
    @Test("Fine-tune… opens the start sheet for the model and lists each place with its figures and refusal")
    func fineTuneOpensTheStartSheet() async throws {
        let store = store()
        await store.loadModels()
        let target = try #require(TrainedModelMenuTarget.make(modelId: modelId, store: store))
        #expect(FineTuneModelMenuItem.disabledReason(target) == nil)
        #expect(store.startSheetModelId == nil)

        target.openStartSheet()
        #expect(store.startSheetModelId == modelId)
        await store.loadStartSheet(modelId)

        let asked = try #require(ModelCycleEngine.seen.first { $0.path == "/api/training/start-sheet" })
        for part in ["recipe=kraken-reader", "base_model=kraken-mccatmus", "pages=8", "lines=210"] {
            #expect(asked.query.contains(part), "\(part) missing from \(asked.query)")
        }
        let sheet = try #require(store.startSheets[modelId])
        #expect(sheet.baseModel == "kraken-mccatmus" && sheet.setSize == "8 pages, 210 lines")
        #expect(sheet.places.map(\.id) == ["this-mac", "huggingface", "acenet"])
        #expect(sheet.places[0].time == TrainingStartSheetFacts.notMeasured)
        #expect(sheet.places[0].cost == TrainingStartSheetFacts.notMeasured)
        #expect(sheet.places[1].time == TrainingStartSheetFacts.time(minutes: 40))
        #expect(sheet.places[1].cost == 0.6.formatted(.currency(code: "USD")))
        #expect(!sheet.places[2].allowed && sheet.places[2].refusal == "Your places do not include the cluster.")
    }

    /// WHY: a menu item that is on when it can do nothing is a dead end; one with no base cannot be trained again.
    @Test("Fine-tune… says why it cannot act: no model selected, or a model whose card names no base")
    func fineTuneReasons() async throws {
        let store = store()
        await store.loadModels()
        #expect(FineTuneModelMenuItem.disabledReason(nil) == "Select a model in the Models node")
        let noBase = try #require(TrainedModelMenuTarget.make(modelId: "from-nothing", store: store))
        #expect(FineTuneModelMenuItem.disabledReason(noBase) == "This model's card names no base model to train from")
        #expect(FineTuneModelMenuItem.title == "Fine-tune…")
        #expect(FineTuneModelMenuItem.accessibilityId == "training-window.action.fine-tune")

        await store.loadStartSheet("from-nothing")
        #expect(store.startSheetNotes["from-nothing"] == "This model has no base model to train from.")
        #expect(!ModelCycleEngine.seen.contains { $0.path == "/api/training/start-sheet" })
    }
}
