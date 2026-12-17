@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

// swiftlint:disable static_over_final_class switch_case_alignment

/// Teach a model from the start sheet: start, watch, stop, score on the held-out pages (#5941, #6588, #7819;
/// `compute.tune.start`). Through the real `TrainedModelsStore` over the generated client; only the transport is stubbed.
private final class TeachEngine: URLProtocol {
    struct Seen { let path: String; let body: [String: Any] }
    nonisolated(unsafe) static var seen: [Seen] = []
    /// The state the job reads as.
    nonisolated(unsafe) static var jobState = "running"
    /// Whether the landed reader's card carries its score yet.
    nonisolated(unsafe) static var scored = false

    static let modelId = "kraken-trained-0f4e"

    override class func canInit(with request: URLRequest) -> Bool { request.url?.host == "teach.test" }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let path = request.url?.path ?? ""
        let body = (try? JSONSerialization.jsonObject(with: request.bodyOrStream())) as? [String: Any] ?? [:]
        Self.seen.append(Seen(path: path, body: body))
        var json = "{}"
        let scores = Self.scored
            ? #"{"pages":2,"cer":{"diplomatic":0.05,"layout-insensitive":null}}"# : "null"
        switch path {
        case "/api/training/models":
            json = #"{"models":[{"id":"\#(Self.modelId)","name":"Notebook reader","kind":"kraken-reader","#
                + #""base":"kraken-mccatmus","teacher":"google/gemini-3-flash-preview","#
                + #""training_set":{"pages":8,"lines":210},"may_publish":false},"#
                + #"{"id":"kraken-trained-new","name":"New reader","kind":"kraken-reader","base":"kraken-mccatmus","#
                + #""may_publish":false,"scores":\#(scores)}]}"#
        case "/api/training/model":
            json = #"{"id":"\#(Self.modelId)","name":"Notebook reader","kind":"kraken-reader","base":"kraken-mccatmus","#
                + #""teacher":"google/gemini-3-flash-preview","may_publish":false,"evaluation_history":[],"#
                + #""card":{"training_set":{"trained_on":["p1","p2"]},"held_out":[{"document_id":"p3","name":"c"}]}}"#
        case "/api/actions/invoke":
            json = #"{"ok":true,"audit_id":"audit-1","changed_domains":["job"],"result":{"job_id":"job-1"}}"#
        case "/api/training/jobs/job-1":
            json = #"{"job_id":"job-1","state":"\#(Self.jobState)","phase":"running","#
                + #""reason":"Training on Hugging Face","reader_id":"kraken-trained-new"}"#
        case "/api/training/jobs/job-1/cancel":
            Self.jobState = "cancelled"
            json = #"{"job_id":"job-1","state":"cancelled"}"#
        default:
            break
        }
        let response = HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}
// swiftlint:enable static_over_final_class switch_case_alignment

@MainActor
@Suite(.serialized)
struct TrainingRunFromTheSheetTests {
    private let modelId = TeachEngine.modelId

    private func store() async -> TrainedModelsStore {
        TeachEngine.seen = []
        TeachEngine.jobState = "running"
        TeachEngine.scored = false
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [TeachEngine.self]
        let store = TrainedModelsStore(client: FicheroClient(
            baseURL: URL(string: "https://teach.test")!, libraryPath: "/tmp/teach.fichero",
            session: URLSession(configuration: configuration)
        ))
        await store.loadModels()
        return store
    }

    @Test("the start, watch and score controls are for the dev tier only")
    func devTierOnly() {
        #expect(TrainingRunFacts.isShown(on: .dev))
        #expect(!TrainingRunFacts.isShown(on: .release))
    }

    @Test("only the places the engine can start are offered a button, and only Hugging Face sends pages away")
    func startActions() {
        #expect(TrainingRunFacts.startAction(recipe: "kraken-reader", place: "this-mac") == "training.start_here")
        #expect(TrainingRunFacts.startAction(recipe: "kraken-reader", place: "huggingface") == "training.start")
        #expect(TrainingRunFacts.startAction(recipe: "vision-lora", place: "huggingface") == "training.start_vision_lora")
        #expect(TrainingRunFacts.startAction(recipe: "vision-lora", place: "this-mac") == nil)
        #expect(TrainingRunFacts.startAction(recipe: "kraken-reader", place: "acenet") == nil)
        #expect(TrainingRunFacts.sendsPagesAway(place: "huggingface") && !TrainingRunFacts.sendsPagesAway(place: "this-mac"))
    }

    @Test("the score reads as the error on the held-out pages, and as not measured until there is one")
    func scoreWords() {
        #expect(TrainingRunFacts.heldOutScore(cer: nil, pages: nil) == TrainingStartSheetFacts.notMeasured)
        #expect(TrainingRunFacts.heldOutScore(cer: ["diplomatic": nil], pages: 2) == TrainingStartSheetFacts.notMeasured)
        #expect(TrainingRunFacts.heldOutScore(cer: ["diplomatic": 0.05], pages: 1)
            == "Error on 1 held-out page: diplomatic \(ModelNodeFacts.percent(0.05))")
    }

    /// WHY: the sheet started nothing; Start must send the pages the model was taught on and the ones kept back.
    @Test("Start on this Mac posts the engine's action with the model's pages, teacher and base, and sends nothing away")
    func startOnThisMacSendsTheModelsPages() async throws {
        let store = await store()
        await store.startTraining(modelId, place: "this-mac", pagesMayLeave: false)

        let sent = try #require(TeachEngine.seen.first { $0.path == "/api/actions/invoke" })
        #expect(sent.body["name"] as? String == "training.start_here")
        let params = try #require(sent.body["params"] as? [String: Any])
        #expect(params["scope_ids"] as? [String] == ["p1", "p2"])
        #expect(params["held_out_ids"] as? [String] == ["p3"])
        #expect(params["teacher"] as? String == "google/gemini-3-flash-preview")
        #expect(params["base"] as? String == "kraken-mccatmus")
        #expect(params["pages_may_leave"] == nil)
        #expect(store.trainingRuns[modelId]?.jobId == "job-1")
        #expect(store.trainingRuns[modelId]?.state == "running")
    }

    @Test("Hugging Face starts nothing until the person has said yes")
    func huggingFaceNeedsTheYes() async throws {
        let store = await store()
        await store.startTraining(modelId, place: "huggingface", pagesMayLeave: false)
        #expect(!TeachEngine.seen.contains { $0.path == "/api/actions/invoke" })
        #expect(store.trainingNotes[modelId] != nil && store.trainingRuns[modelId] == nil)

        await store.startTraining(modelId, place: "huggingface", pagesMayLeave: true)
        let sent = try #require(TeachEngine.seen.first { $0.path == "/api/actions/invoke" })
        #expect(sent.body["name"] as? String == "training.start")
        #expect((sent.body["params"] as? [String: Any])?["pages_may_leave"] as? Bool == true)
    }

    @Test("Stop cancels the run's job and reads it again")
    func stopCancelsTheJob() async throws {
        let store = await store()
        await store.startTraining(modelId, place: "this-mac", pagesMayLeave: false)
        await store.stopTraining(modelId)

        #expect(TeachEngine.seen.contains { $0.path == "/api/training/jobs/job-1/cancel" })
        #expect(store.trainingRuns[modelId]?.state == "cancelled")
        #expect(store.trainingRuns[modelId]?.isFinished == true)
    }

    /// WHY: a run's last line is its score on pages it never saw; until the engine writes it the sheet says so.
    @Test("a done run shows the held-out score once it lands on the new model's card")
    func doneRunShowsTheScore() async throws {
        let store = await store()
        await store.startTraining(modelId, place: "this-mac", pagesMayLeave: false)
        TeachEngine.jobState = "done"
        await store.refreshTraining(modelId)
        #expect(store.trainingRuns[modelId]?.isDone == true)
        #expect(store.trainingScore(modelId) == nil)

        TeachEngine.scored = true
        await store.watchTraining(modelId, every: 0.01, scoreReads: 2)
        #expect(store.trainingScore(modelId)
            == "Error on 2 held-out pages: diplomatic \(ModelNodeFacts.percent(0.05))")
    }
}
