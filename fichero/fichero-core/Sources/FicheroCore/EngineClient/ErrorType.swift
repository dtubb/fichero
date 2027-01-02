import Foundation

/// Represents different types of errors that can occur in the application
public enum ErrorType: String, Codable, Sendable {
    case network
    case validation
    case permission
    case notFound
    case conflict
    case timeout
    case unknown
    case database
    case fileSystem
    case parsing
    case authentication
    case authorization
    case serviceUnavailable
    case rateLimit
    case invalidInput
    case operationCancelled
}
