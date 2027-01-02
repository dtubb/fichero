import Foundation

public struct ExportResult: Codable, Sendable {
    public init(success: Bool, externalId: String?, error: String?) {
        self.success = success
        self.externalId = externalId
        self.error = error
    }

    public let success: Bool
    public let externalId: String?
    public let error: String?

    public enum CodingKeys: String, CodingKey {
        case success
        case externalId = "external_id"
        case error
    }
}
