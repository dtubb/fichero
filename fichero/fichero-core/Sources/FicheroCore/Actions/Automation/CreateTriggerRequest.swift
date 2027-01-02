import Foundation

public struct CreateTriggerRequest: Codable, Sendable {
    public init(
        name: String,
        workflowId: String,
        config: TriggerConfigRequest,
        inputsTemplate: [String: String],
        useBatch: Bool,
        maxConcurrent: Int
    ) {
        self.name = name
        self.workflowId = workflowId
        self.config = config
        self.inputsTemplate = inputsTemplate
        self.useBatch = useBatch
        self.maxConcurrent = maxConcurrent
    }

    public let name: String
    public let workflowId: String
    public let config: TriggerConfigRequest
    public let inputsTemplate: [String: String]
    public let useBatch: Bool
    public let maxConcurrent: Int

    public enum CodingKeys: String, CodingKey {
        case name
        case workflowId = "workflow_id"
        case config
        case inputsTemplate = "inputs_template"
        case useBatch = "use_batch"
        case maxConcurrent = "max_concurrent"
    }
}
