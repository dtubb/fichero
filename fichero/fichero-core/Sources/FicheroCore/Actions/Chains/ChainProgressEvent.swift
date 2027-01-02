import Foundation

/// Progress event for chain execution
public struct ChainProgressEvent: Codable {
    public init(eventType: String, stepId: String?, message: String, progress: Double, timestamp: String) {
        self.eventType = eventType
        self.stepId = stepId
        self.message = message
        self.progress = progress
        self.timestamp = timestamp
    }

    public let eventType: String
    public let stepId: String?
    public let message: String
    public let progress: Double
    public let timestamp: String

    public enum CodingKeys: String, CodingKey {
        case eventType = "event_type"
        case stepId = "step_id"
        case message, progress, timestamp
    }
}
