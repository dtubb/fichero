import Foundation

/// Request to create a new chain
public struct CreateChainRequest: Codable {
    public init(name: String, description: String, steps: [ChainStep], entryStep: String?, initialInputs: [String: AnyCodableValue]) {
        self.name = name
        self.description = description
        self.steps = steps
        self.entryStep = entryStep
        self.initialInputs = initialInputs
    }

    public let name: String
    public let description: String
    public let steps: [ChainStep]
    public let entryStep: String?
    public let initialInputs: [String: AnyCodableValue]

    public enum CodingKeys: String, CodingKey {
        case name, description, steps
        case entryStep = "entry_step"
        case initialInputs = "initial_inputs"
    }
}
