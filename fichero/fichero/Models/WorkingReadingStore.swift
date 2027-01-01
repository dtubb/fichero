import FicheroAPIClient
import Foundation
import Observation

/// Loads the engine's answer to "which reading is this page's working one, and why" (`GET /api/documents/{doc_id}/working-reading`,
/// `runs.working.named-and-why`, `runs.working.not-on-the-image`). The engine names the reading and words the reason; this holds
/// the answer and the words when it cannot be had.
@MainActor @Observable
final class WorkingReadingStore {
    private let client: FicheroClient
    let pageId: String
    private(set) var answer: Components.Schemas.WorkingReadingResponse?
    private(set) var failure: String?

    init(client: FicheroClient, pageId: String) {
        self.client = client
        self.pageId = pageId
    }

    /// The working reading's name and why, for example "Transcription · by rule: it is the newest reading".
    var workingLine: String? {
        guard let working = answer?.working else { return nil }
        return "\(working.name) · \(working.reason)"
    }

    /// The readings with no line boxes, each said as the engine notes it ("not on the image").
    var notOnImageLines: [String] {
        (answer?.notOnImage ?? []).map { "\($0.name) · \($0.note)" }
    }

    func load() async {
        do {
            switch try await client.api.getWorkingReadingApiDocumentsDocIdWorkingReadingGet(path: .init(docId: pageId)) {
            case .ok(let success):
                answer = try success.body.json
                failure = nil
            default:
                failure = "Could not read which reading is working on this page."
            }
        } catch {
            if error.isCancellationError { return }
            failure = "Could not read which reading is working on this page: \(error.localizedDescription)"
        }
    }
}
