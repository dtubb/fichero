import Foundation

// MARK: - Request Models

public struct ScheduleConfigRequest: Codable {
    public init(
        scheduleType: String,
        cronExpression: String?,
        intervalSeconds: Int?,
        runAt: String?,
        timezone: String,
        startDate: String?,
        endDate: String?,
        maxRuns: Int?
    ) {
        self.scheduleType = scheduleType
        self.cronExpression = cronExpression
        self.intervalSeconds = intervalSeconds
        self.runAt = runAt
        self.timezone = timezone
        self.startDate = startDate
        self.endDate = endDate
        self.maxRuns = maxRuns
    }

    public let scheduleType: String
    public let cronExpression: String?
    public let intervalSeconds: Int?
    public let runAt: String?
    public let timezone: String
    public let startDate: String?
    public let endDate: String?
    public let maxRuns: Int?

    public enum CodingKeys: String, CodingKey {
        case scheduleType = "schedule_type"
        case cronExpression = "cron_expression"
        case intervalSeconds = "interval_seconds"
        case runAt = "run_at"
        case timezone
        case startDate = "start_date"
        case endDate = "end_date"
        case maxRuns = "max_runs"
    }
}

public struct CreateScheduleRequest: Codable {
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

public struct TriggerConfigRequest: Codable {
    public init(
        watchPath: String,
        recursive: Bool,
        events: [String],
        filterMode: String,
        filterPattern: String?,
        filterExtensions: [String],
        excludePatterns: [String],
        debounceSeconds: Double,
        batchDelaySeconds: Double
    ) {
        self.watchPath = watchPath
        self.recursive = recursive
        self.events = events
        self.filterMode = filterMode
        self.filterPattern = filterPattern
        self.filterExtensions = filterExtensions
        self.excludePatterns = excludePatterns
        self.debounceSeconds = debounceSeconds
        self.batchDelaySeconds = batchDelaySeconds
    }

    public let watchPath: String
    public let recursive: Bool
    public let events: [String]
    public let filterMode: String
    public let filterPattern: String?
    public let filterExtensions: [String]
    public let excludePatterns: [String]
    public let debounceSeconds: Double
    public let batchDelaySeconds: Double

    public enum CodingKeys: String, CodingKey {
        case watchPath = "watch_path"
        case recursive
        case events
        case filterMode = "filter_mode"
        case filterPattern = "filter_pattern"
        case filterExtensions = "filter_extensions"
        case excludePatterns = "exclude_patterns"
        case debounceSeconds = "debounce_seconds"
        case batchDelaySeconds = "batch_delay_seconds"
    }
}

public struct CreateTriggerRequest: Codable {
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

// MARK: - Response Models

public struct ScheduleInfo: Codable, Identifiable, Equatable, Hashable {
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

public struct ScheduleRunInfo: Codable, Identifiable {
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

public struct TriggerInfo: Codable, Identifiable, Equatable, Hashable {
    public init(
        triggerId: String,
        name: String,
        workflowId: String,
        watchPath: String,
        recursive: Bool,
        events: [String],
        filterMode: String,
        filterPattern: String?,
        filterExtensions: [String],
        excludePatterns: [String],
        debounceSeconds: Double,
        batchDelaySeconds: Double,
        inputsTemplate: [String: String]?,
        status: String,
        useBatch: Bool,
        maxConcurrent: Int,
        createdAt: String,
        updatedAt: String,
        lastTriggeredAt: String?,
        triggerCount: Int,
        errorMessage: String?
    ) {
        self.triggerId = triggerId
        self.name = name
        self.workflowId = workflowId
        self.watchPath = watchPath
        self.recursive = recursive
        self.events = events
        self.filterMode = filterMode
        self.filterPattern = filterPattern
        self.filterExtensions = filterExtensions
        self.excludePatterns = excludePatterns
        self.debounceSeconds = debounceSeconds
        self.batchDelaySeconds = batchDelaySeconds
        self.inputsTemplate = inputsTemplate
        self.status = status
        self.useBatch = useBatch
        self.maxConcurrent = maxConcurrent
        self.createdAt = createdAt
        self.updatedAt = updatedAt
        self.lastTriggeredAt = lastTriggeredAt
        self.triggerCount = triggerCount
        self.errorMessage = errorMessage
    }

    public let triggerId: String
    public let name: String
    public let workflowId: String
    public let watchPath: String
    public let recursive: Bool
    public let events: [String]
    public let filterMode: String
    public let filterPattern: String?
    public let filterExtensions: [String]
    public let excludePatterns: [String]
    public let debounceSeconds: Double
    public let batchDelaySeconds: Double
    public let inputsTemplate: [String: String]?
    public let status: String
    public let useBatch: Bool
    public let maxConcurrent: Int
    public let createdAt: String
    public let updatedAt: String
    public let lastTriggeredAt: String?
    public let triggerCount: Int
    public let errorMessage: String?

    public var id: String { triggerId }

    public enum CodingKeys: String, CodingKey {
        case triggerId = "trigger_id"
        case name
        case workflowId = "workflow_id"
        case watchPath = "watch_path"
        case recursive
        case events
        case filterMode = "filter_mode"
        case filterPattern = "filter_pattern"
        case filterExtensions = "filter_extensions"
        case excludePatterns = "exclude_patterns"
        case debounceSeconds = "debounce_seconds"
        case batchDelaySeconds = "batch_delay_seconds"
        case inputsTemplate = "inputs_template"
        case status
        case useBatch = "use_batch"
        case maxConcurrent = "max_concurrent"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
        case lastTriggeredAt = "last_triggered_at"
        case triggerCount = "trigger_count"
        case errorMessage = "error_message"
    }

    public var statusIcon: String {
        switch status {
        case "active": return "eye.fill"
        case "paused": return "pause.circle.fill"
        case "error": return "exclamationmark.circle.fill"
        default: return "questionmark.circle"
        }
    }

    public var statusColor: String {
        switch status {
        case "active": return "green"
        case "paused": return "yellow"
        case "error": return "red"
        default: return "primary"
        }
    }

    public var eventsDescription: String {
        if events.contains("any") {
            return "All events"
        }
        return events.joined(separator: ", ")
    }

    public var filterDescription: String {
        switch filterMode {
        case "glob":
            return filterPattern ?? "*.*"
        case "regex":
            return filterPattern ?? ".*"
        case "extension":
            return filterExtensions.isEmpty ? "All files" : filterExtensions.joined(separator: ", ")
        default:
            return filterMode
        }
    }
}

public struct TriggerExecutionInfo: Codable, Identifiable {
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

// MARK: - Errors

public enum AutomationServiceError: LocalizedError {
    case invalidInput(String)
    case validationError(String)
    case unexpectedResponse

    public var errorDescription: String? {
        switch self {
        case .invalidInput(let message):
            return "Invalid input: \(message)"
        case .validationError(let message):
            return "Validation error: \(message)"
        case .unexpectedResponse:
            return "Unexpected response from the automation service."
        }
    }
}
