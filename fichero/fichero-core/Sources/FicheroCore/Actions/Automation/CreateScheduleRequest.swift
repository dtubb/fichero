import Foundation

public struct CreateScheduleRequest: Codable, Sendable {
    public init(
        name: String,
        workflowId: String,
        config: ScheduleConfigRequest,
        inputs: [String: String],
        useBatch: Bool,
        batchItems: [[String: String]],
        maxConcurrent: Int
    ) {
        self.name = name
        self.workflowId = workflowId
        self.config = config
        self.inputs = inputs
        self.useBatch = useBatch
        self.batchItems = batchItems
        self.maxConcurrent = maxConcurrent
    }

    public let name: String
    public let workflowId: String
    public let config: ScheduleConfigRequest
    public let inputs: [String: String]
    public let useBatch: Bool
    public let batchItems: [[String: String]]
    public let maxConcurrent: Int

    public enum CodingKeys: String, CodingKey {
        case name
        case workflowId = "workflow_id"
        case config
        case inputs
        case useBatch = "use_batch"
        case batchItems = "batch_items"
        case maxConcurrent = "max_concurrent"
    }
}
