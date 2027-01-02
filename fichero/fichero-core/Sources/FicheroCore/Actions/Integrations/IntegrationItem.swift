import Foundation

public struct IntegrationItem: Codable, Identifiable, Sendable {
    public init(
        externalId: String,
        name: String,
        sourceApp: String,
        itemType: String,
        filePath: String?,
        url: String?,
        content: String?,
        metadata: [String: String],
        createdAt: String?,
        modifiedAt: String?
    ) {
        self.externalId = externalId
        self.name = name
        self.sourceApp = sourceApp
        self.itemType = itemType
        self.filePath = filePath
        self.url = url
        self.content = content
        self.metadata = metadata
        self.createdAt = createdAt
        self.modifiedAt = modifiedAt
    }

    public let externalId: String
    public let name: String
    public let sourceApp: String
    public let itemType: String
    public let filePath: String?
    public let url: String?
    public let content: String?
    public let metadata: [String: String]
    public let createdAt: String?
    public let modifiedAt: String?

    public var id: String { externalId }

    public enum CodingKeys: String, CodingKey {
        case externalId = "external_id"
        case name
        case sourceApp = "source_app"
        case itemType = "item_type"
        case filePath = "file_path"
        case url
        case content
        case metadata
        case createdAt = "created_at"
        case modifiedAt = "modified_at"
    }
}
