import Foundation

/// A workflow chain connects multiple workflows together
public struct WorkflowChain: Identifiable, Codable, Equatable, Hashable {
    public let id: String
    public var name: String
    public var description: String
    public var steps: [ChainStep]
    public var entryStep: String?
    public var initialInputs: [String: AnyCodableValue]
    public var createdAt: Date
    public var updatedAt: Date
    public var folderPath: String
    public var sortOrder: Int

    public init(
        id: String = UUID().uuidString,
        name: String,
        description: String = "",
        steps: [ChainStep] = [],
        entryStep: String? = nil,
        initialInputs: [String: AnyCodableValue] = [:],
        createdAt: Date = Date(),
        updatedAt: Date = Date(),
        folderPath: String = "/",
        sortOrder: Int = 0
    ) {
        self.id = id
        self.name = name
        self.description = description
        self.steps = steps
        self.entryStep = entryStep
        self.initialInputs = initialInputs
        self.createdAt = createdAt
        self.updatedAt = updatedAt
        self.folderPath = folderPath
        self.sortOrder = sortOrder
    }

    public enum CodingKeys: String, CodingKey {
        case id, name, description, steps
        case entryStep = "entry_step"
        case initialInputs = "initial_inputs"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
        case folderPath = "folder_path"
        case sortOrder = "sort_order"
    }
}
