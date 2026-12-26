import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime

/// Test on these pages: the app half of `POST /api/recipes/project/material-tests` (`source.try.test-on-your-material`, #2116).
/// The engine plans the run, refuses in words before any paid call (no corrected reading, no cap, an estimate over the cap, an
/// unpriced model not accepted) and reads, scores and keeps each model's measurement; this store only sends the pages and the
/// spend cap and says what the engine said. The measurement then shows on each candidate (`CandidateEvidence`).
@MainActor
@Observable
final class MaterialTestStore {
    typealias Started = Components.Schemas.MaterialTestStarted

    /// The spend cap a run is offered with, in US$; the person changes it before pressing the button.
    static let defaultCapUSD = 1.0

    /// The cap in the field beside the button, in US$; `start` sends it. Never below zero.
    var capUSD = MaterialTestStore.defaultCapUSD

    /// Test models with no listed price too; the cap still holds them at the assumed price.
    var acceptUnpriced = false

    private(set) var isStarting = false
    private(set) var started: Started?
    /// The run's state as the engine last said it (`GET …/material-tests/{id}`): "running", "done", ...; nil until read.
    private(set) var state: String?
    private(set) var stateReason: String?
    /// The engine's sentence when it would not run the test; nothing was sent.
    private(set) var refusal: String?
    private(set) var errorMessage: String?

    private let client: FicheroClient

    init(client: FicheroClient) { self.client = client }

    /// Read the pages with the best candidates (`POST …/material-tests`). Returns whether a run started.
    @discardableResult
    func start(pages: [String], capUSD: Double? = nil) async -> Bool {
        let capUSD = max(0, capUSD ?? self.capUSD)
        isStarting = true
        refusal = nil
        errorMessage = nil
        defer { isStarting = false }
        do {
            let body = Operations.StartMaterialTestApiRecipesProjectMaterialTestsPost.Input.Body.json(
                .init(pages: pages, capUsd: capUSD, acceptAllUnpriced: acceptUnpriced))
            switch try await client.api.startMaterialTestApiRecipesProjectMaterialTestsPost(body: body) {
            case .ok(let success):
                started = try success.body.json
                return true
            case .unprocessableContent(let error):
                refusal = (try? error.body.json)?.detail?.description ?? "The engine would not test these pages."
            case .undocumented(let code, let body):
                errorMessage = await EngineErrorDetail.message(from: body) ?? "Could not test these pages (HTTP \(code))"
            }
        } catch {
            if error.isCancellationError { return false }
            errorMessage = "Could not test these pages: \(error.localizedDescription)"
        }
        return false
    }

    /// Read the run again (`GET …/material-tests/{job_id}`): its state, and why when the engine gives one.
    func refresh() async {
        guard let id = started?.jobId else { return }
        do {
            switch try await client.api.materialTestStatusApiRecipesProjectMaterialTestsJobIdGet(path: .init(jobId: id)) {
            case .ok(let success):
                let status = try success.body.json
                state = status.state
                stateReason = status.reason
            case .unprocessableContent:
                errorMessage = "The engine did not understand which test to read."
            case .undocumented(let code, let body):
                errorMessage = await EngineErrorDetail.message(from: body) ?? "Could not read the test (HTTP \(code))"
            }
        } catch {
            if error.isCancellationError { return }
            errorMessage = "Could not read the test: \(error.localizedDescription)"
        }
    }

    /// States after which the run changes no more.
    static let finalStates: Set<String> = ["done", "failed", "cancelled", "cleared"]

    /// Read the run every few seconds until it ends or the task is cancelled.
    func follow(everySeconds: Double = 3) async {
        while !Task.isCancelled {
            await refresh()
            if let state, Self.finalStates.contains(state) { return }
            try? await Task.sleep(for: .seconds(everySeconds))
        }
    }

    /// What a started run says beside the button: how many models, on how many pages, for up to how much.
    static func summary(_ started: Started) -> String {
        let models = started.candidates.count == 1 ? "1 model" : "\(started.candidates.count) models"
        let pages = started.pages == 1 ? "1 page" : "\(started.pages) pages"
        return "Testing \(models) on \(pages); about " + String(format: "$%.2f", started.estimatedCostUsd)
            + " of at most " + String(format: "$%.2f", started.capUsd) + ". It runs in Activity."
    }
}
