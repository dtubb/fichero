import Foundation
import OpenAPIRuntime

/// Permissive decoder for the engine's structured denial body. The engine emits
/// a top-level machine `code` (e.g. `"stale_bootstrap_token"`, auth.py) alongside
/// a `detail` that is either a plain string or a nested object — so we accept
/// `{"detail": "msg", "code": "x"}`, `{"detail": {"reason", "message"}}`, and a
/// bare top-level `{"reason", "message"}`. Returns `nil` when nothing usable is
/// present (the caller then falls back to a generic message).
public struct DenialBody: Equatable {
    public init(code: String?, reason: String?, message: String?) {
        self.code = code
        self.reason = reason
        self.message = message
    }

    /// Top-level machine code, the primary discriminator (e.g. stale token).
    public let code: String?
    public let reason: String?
    public let message: String?

    public static func decode(_ data: Data) -> DenialBody? {
        guard let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            return nil
        }
        // Capture `code` first — the string-`detail` early-return used to drop it.
        let code = object["code"] as? String
        let detailString = object["detail"] as? String
        let scope = (object["detail"] as? [String: Any]) ?? object
        // reason prefers an explicit field, else the top-level code (so a 403's
        // machine reason still reaches `.forbidden(reason:)`).
        let reason = (scope["reason"] as? String) ?? code
        let message = detailString ?? (scope["message"] as? String) ?? (scope["detail"] as? String)
        guard code != nil || reason != nil || message != nil else { return nil }
        return DenialBody(code: code, reason: reason, message: message)
    }
}
