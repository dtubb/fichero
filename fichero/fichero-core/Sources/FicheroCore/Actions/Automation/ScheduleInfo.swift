import Foundation

public struct ScheduleInfo: Codable, Identifiable, Equatable, Hashable, Sendable {
    public init(
        scheduleId: String,
        name: String,
        workflowId: String,
        scheduleType: String,
        cronExpression: String?,
        intervalSeconds: Int?,
        runAt: String?,
        timezone: String,
        status: String,
        inputs: [String: String]?,
        useBatch: Bool,
        batchItems: [[String: String]]?,
        maxConcurrent: Int,
        createdAt: String,
        updatedAt: String,
        lastRunAt: String?,
        nextRunAt: String?,
        runCount: Int,
        errorMessage: String?
    ) {
        self.scheduleId = scheduleId
        self.name = name
        self.workflowId = workflowId
        self.scheduleType = scheduleType
        self.cronExpression = cronExpression
        self.intervalSeconds = intervalSeconds
        self.runAt = runAt
        self.timezone = timezone
        self.status = status
        self.inputs = inputs
        self.useBatch = useBatch
        self.batchItems = batchItems
        self.maxConcurrent = maxConcurrent
        self.createdAt = createdAt
        self.updatedAt = updatedAt
        self.lastRunAt = lastRunAt
        self.nextRunAt = nextRunAt
        self.runCount = runCount
        self.errorMessage = errorMessage
    }

    public let scheduleId: String
    public let name: String
    public let workflowId: String
    public let scheduleType: String
    public let cronExpression: String?
    public let intervalSeconds: Int?
    public let runAt: String?
    public let timezone: String
    public let status: String
    public let inputs: [String: String]?
    public let useBatch: Bool
    public let batchItems: [[String: String]]?
    public let maxConcurrent: Int
    public let createdAt: String
    public let updatedAt: String
    public let lastRunAt: String?
    public let nextRunAt: String?
    public let runCount: Int
    public let errorMessage: String?

    public var id: String { scheduleId }

    public enum CodingKeys: String, CodingKey {
        case scheduleId = "schedule_id"
        case name
        case workflowId = "workflow_id"
        case scheduleType = "schedule_type"
        case cronExpression = "cron_expression"
        case intervalSeconds = "interval_seconds"
        case runAt = "run_at"
        case timezone
        case status
        case inputs
        case useBatch = "use_batch"
        case batchItems = "batch_items"
        case maxConcurrent = "max_concurrent"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
        case lastRunAt = "last_run_at"
        case nextRunAt = "next_run_at"
        case runCount = "run_count"
        case errorMessage = "error_message"
    }

    public var statusIcon: String {
        switch status {
        case "active": return "play.circle.fill"
        case "paused": return "pause.circle.fill"
        case "completed": return "checkmark.circle.fill"
        case "error": return "exclamationmark.circle.fill"
        default: return "questionmark.circle"
        }
    }

    public var statusColor: String {
        switch status {
        case "active": return "green"
        case "paused": return "yellow"
        case "completed": return "gray"
        case "error": return "red"
        default: return "primary"
        }
    }

    public var scheduleDescription: String {
        switch scheduleType {
        case "cron":
            return cronExpression ?? "No expression"
        case "interval":
            if let seconds = intervalSeconds {
                if seconds < 60 {
                    return "Every \(seconds) seconds"
                } else if seconds < 3600 {
                    return "Every \(seconds / 60) minutes"
                } else {
                    return "Every \(seconds / 3600) hours"
                }
            }
            return "Unknown interval"
        case "once":
            return runAt ?? "No date set"
        default:
            return scheduleType
        }
    }
}
