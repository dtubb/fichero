import Foundation

public struct TriggerInfo: Codable, Identifiable, Equatable, Hashable, Sendable {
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
