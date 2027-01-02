import Foundation

public struct ImportResult: Codable, Sendable {
    public init(success: Bool, filePath: String?, error: String?) {
        self.success = success
        self.filePath = filePath
        self.error = error
    }

    public let success: Bool
    public let filePath: String?
    public let error: String?

    public enum CodingKeys: String, CodingKey {
        case success
        case filePath = "file_path"
        case error
    }
}
