import FicheroAPIClient
import Foundation
import OpenAPIRuntime

// MARK: - Errors

enum ActionLibraryError: LocalizedError {
    case invalidURL
    case serverError
    case cannotDeleteBuiltin
    /// The engine refused with its own words (#3931).
    case engineRefused(String)

    /// The error for an undocumented status: the engine's `detail` when it gave one, else `serverError`.
    static func refused(_ payload: UndocumentedPayload) async -> ActionLibraryError {
        guard let words = await EngineErrorDetail.message(from: payload) else { return .serverError }
        return .engineRefused(words)
    }

    var errorDescription: String? {
        switch self {
        case .engineRefused(let words):
            return words
        case .invalidURL:
            return "Invalid URL"
        case .serverError:
            return "Server error"
        case .cannotDeleteBuiltin:
            return "Cannot delete built-in action"
        }
    }
}
