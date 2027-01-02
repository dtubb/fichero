import Foundation

public struct TriggerExecutionInfo: Codable, Identifiable, Sendable {
    public init(
        executionId: String,
        triggerId: String,
        triggeredAt: String,
        filePaths: [String],
        batchId: String?,
        status: String,
        error: String?,
        completedAt: String?
    ) {
        self.executionId = executionId
        self.triggerId = triggerId
        self.triggeredAt = triggeredAt
        self.filePaths = filePaths
        self.batchId = batchId
        self.status = status
        self.error = error
        self.completedAt = completedAt
    }

    public let executionId: String
    public let triggerId: String
    public let triggeredAt: String
    public let filePaths: [String]
    public let batchId: String?
    public let status: String
    public let error: String?
    public let completedAt: String?

    public var id: String { executionId }

    public enum CodingKeys: String, CodingKey {
        case executionId = "execution_id"
        case triggerId = "trigger_id"
        case triggeredAt = "triggered_at"
        case filePaths = "file_paths"
        case batchId = "batch_id"
        case status
        case error
        case completedAt = "completed_at"
    }
}
