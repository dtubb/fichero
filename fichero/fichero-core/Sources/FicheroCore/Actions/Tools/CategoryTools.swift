import Foundation

public struct CategoryTools: Codable, Identifiable, Sendable {
    public init(category: String, displayName: String, tools: [ToolInfo]) {
        self.category = category
        self.displayName = displayName
        self.tools = tools
    }

    public let category: String
    public let displayName: String
    public let tools: [ToolInfo]

    public var id: String { category }

    public enum CodingKeys: String, CodingKey {
        case category, tools
        case displayName = "display_name"
    }
}
