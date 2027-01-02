import Foundation

public struct AppIntegration: Codable, Identifiable, Hashable, Sendable {
    public init(name: String, bundleId: String, status: String, version: String?, path: String?, error: String?) {
        self.name = name
        self.bundleId = bundleId
        self.status = status
        self.version = version
        self.path = path
        self.error = error
    }

    public let name: String
    public let bundleId: String
    public let status: String
    public let version: String?
    public let path: String?
    public let error: String?

    public var id: String { name }

    public var isAvailable: Bool {
        status == "available"
    }

    public enum CodingKeys: String, CodingKey {
        case name
        case bundleId = "bundle_id"
        case status
        case version
        case path
        case error
    }

    public func hash(into hasher: inout Hasher) {
        hasher.combine(name)
    }

    public static func == (lhs: AppIntegration, rhs: AppIntegration) -> Bool {
        lhs.name == rhs.name
    }
}
