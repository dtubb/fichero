import FicheroAPIClient
import Foundation
import OpenAPIRuntime

/// User-facing auth errors. Messages never include the submitted password or
/// any token — only the failure category.
enum AuthError: LocalizedError, Equatable {
    case invalidInput
    case login(statusCode: Int)
    case createOwner(statusCode: Int)
    case redeemInvite(statusCode: Int)
    /// The engine refused, with a status the app has no sentence for, in its own words (#3931).
    case engineRefused(statusCode: Int, words: String)

    /// This error when the app has its own sentence for the status; else the engine's words when the body has them.
    func orEngineWords(_ payload: UndocumentedPayload) async -> AuthError {
        guard ownWords == nil, let statusCode = statusCode, let words = await EngineErrorDetail.message(from: payload) else { return self }
        return .engineRefused(statusCode: statusCode, words: words)
    }

    private var statusCode: Int? {
        switch self {
        case .invalidInput: return nil
        case .login(let statusCode), .createOwner(let statusCode), .redeemInvite(let statusCode): return statusCode
        case .engineRefused(let statusCode, _): return statusCode
        }
    }

    /// The app's sentence for a refusal it knows; nil for a status it has none for.
    private var ownWords: String? {
        switch self {
        case .invalidInput:
            return "Please enter a valid username and password."
        case .engineRefused(_, let words):
            return words
        case .login(let statusCode):
            switch statusCode {
            case 401: return "Incorrect username or password."
            case 403: return "This account is disabled. Ask an owner to re-enable it."
            case 404: return "Multi-user login is not enabled on this server."
            case 429: return "Too many attempts. Wait a moment and try again."
            default: return nil
            }
        case .createOwner(let statusCode):
            switch statusCode {
            case 403: return "Owner setup must run on the same Mac as the engine."
            case 409: return "That username is already taken."
            case 404: return "Multi-user login is not enabled on this server."
            default: return nil
            }
        case .redeemInvite(let statusCode):
            switch statusCode {
            case 401: return "This invite has expired or was already used. Ask for a new one."
            case 409: return "That account already exists. Sign in instead."
            case 404: return "Multi-user login is not enabled on this server."
            case 429: return "Too many attempts. Wait a moment and try again."
            default: return nil
            }
        }
    }

    var errorDescription: String? {
        if let ownWords { return ownWords }
        switch self {
        case .login(let statusCode): return "Sign-in failed (error \(statusCode))."
        case .createOwner(let statusCode): return "Could not create the owner account (error \(statusCode))."
        case .redeemInvite(let statusCode): return "Could not redeem the invite (error \(statusCode))."
        case .invalidInput, .engineRefused: return nil
        }
    }
}
