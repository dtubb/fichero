import Foundation

public struct ScheduleRunInfo: Codable, Identifiable, Sendable {
    public init(
        runId: String,
        scheduleId: String,
        startedAt: String,
        completedAt: String?,
        status: String,
        batchId: String?,
        error: String?
    ) {
        self.runId = runId
        self.scheduleId = scheduleId
        self.startedAt = startedAt
        self.completedAt = completedAt
        self.status = status
        self.batchId = batchId
        self.error = error
    }

    public let runId: String
    public let scheduleId: String
    public let startedAt: String
    public let completedAt: String?
    public let status: String
    public let batchId: String?
    public let error: String?

    public var id: String { runId }

    public enum CodingKeys: String, CodingKey {
        case runId = "run_id"
        case scheduleId = "schedule_id"
        case startedAt = "started_at"
        case completedAt = "completed_at"
        case status
        case batchId = "batch_id"
        case error
    }
}
