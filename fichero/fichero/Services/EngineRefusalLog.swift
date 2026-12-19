import FicheroAPIClient
import OpenAPIRuntime
import OSLog

nonisolated extension Logger {
    /// One line for a refusal that is read by its status alone: the status, and the engine's words when the body had them (#3931).
    func refusal(_ what: String, _ statusCode: Int, _ payload: UndocumentedPayload) async {
        let words = await EngineErrorDetail.message(from: payload) ?? "no detail"
        info("\(what, privacy: .public) refused: HTTP \(statusCode): \(words, privacy: .public)")
    }
}
