import Foundation

/// Status of a chain step execution
public enum ChainStepStatus: String, Codable {
    case pending
    case running
    case completed
    case skipped
    case failed
    case cancelled
}
