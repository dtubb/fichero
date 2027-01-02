import Foundation

public struct TriggerConfigRequest: Codable, Sendable {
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
