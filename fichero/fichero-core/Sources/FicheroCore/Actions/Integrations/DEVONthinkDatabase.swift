import Foundation

public struct DEVONthinkDatabase: Codable, Identifiable, Sendable {
    public init(name: String, uuid: String?, path: String?) {
        self.name = name
        self.uuid = uuid
        self.path = path
    }

    public let name: String
    public let uuid: String?
    public let path: String?

    public var id: String { uuid ?? name }
}
