import Foundation

/// Represents the severity level of an error
public enum ErrorSeverity: String, Codable, Sendable {
    case critical
    case high
    case medium
    case low
    case info
}
