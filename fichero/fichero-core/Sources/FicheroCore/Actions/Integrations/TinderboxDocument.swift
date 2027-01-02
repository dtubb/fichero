import Foundation

public struct TinderboxDocument: Codable, Identifiable, Sendable {
    public init(name: String, path: String?) {
        self.name = name
        self.path = path
    }

    public let name: String
    public let path: String?

    public var id: String { path ?? name }
}
