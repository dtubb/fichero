import Foundation

/// A single step in a workflow chain
public struct ChainStep: Identifiable, Codable, Equatable, Hashable {
    public let id: String
    public var workflowId: String
    public var name: String
    public var inputMappings: [OutputMapping]
    public var staticInputs: [String: AnyCodableValue]
    public var condition: ChainStepCondition?
    public var continueOnError: Bool
    public var timeoutSeconds: Int
    /// Per-step model routing (workflow-bar chains, 2026-08-30): each step
    /// carries its OWN pin, so a chain can transcribe with the best model and
    /// count entities with something cheap. `nil` = the workflow resolves its
    /// own alias.
    public var providerOverride: String?
    public var modelOverride: String?

    public init(
        id: String = UUID().uuidString,
        workflowId: String,
        name: String = "",
        inputMappings: [OutputMapping] = [],
        staticInputs: [String: AnyCodableValue] = [:],
        condition: ChainStepCondition? = nil,
        continueOnError: Bool = false,
        timeoutSeconds: Int = 300,
        providerOverride: String? = nil,
        modelOverride: String? = nil
    ) {
        self.id = id
        self.workflowId = workflowId
        self.name = name
        self.inputMappings = inputMappings
        self.staticInputs = staticInputs
        self.condition = condition
        self.continueOnError = continueOnError
        self.timeoutSeconds = timeoutSeconds
        self.providerOverride = providerOverride
        self.modelOverride = modelOverride
    }

    public enum CodingKeys: String, CodingKey {
        case id, name, condition
        case workflowId = "workflow_id"
        case inputMappings = "input_mappings"
        case staticInputs = "static_inputs"
        case continueOnError = "continue_on_error"
        case timeoutSeconds = "timeout_seconds"
        case providerOverride = "provider_override"
        case modelOverride = "model_override"
    }
}
