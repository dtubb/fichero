import FicheroAPIClient
import Foundation
import OpenAPIRuntime

public enum IntegrationsError: LocalizedError {
    case invalidURL
    case serverError
    case appNotAvailable(String)
    case createFailed
    /// The engine refused with its own words (#3931).
    case engineRefused(String)

    /// The error for an undocumented status: the engine's `detail` when it gave one, else `serverError`.
    public static func refused(_ payload: UndocumentedPayload) async -> IntegrationsError {
        guard let words = await EngineErrorDetail.message(from: payload) else { return .serverError }
        return .engineRefused(words)
    }

    public var errorDescription: String? {
        switch self {
        case .engineRefused(let words):
            return words
        case .invalidURL:
            return "Invalid URL"
        case .serverError:
            return "Server error"
        case .appNotAvailable(let app):
            return "\(app) is not available"
        case .createFailed:
            return "Failed to create item"
        }
    }
}
