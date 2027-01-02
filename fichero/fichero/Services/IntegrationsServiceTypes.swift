import FicheroAPIClient
import Foundation
import OpenAPIRuntime

// MARK: - Models

public struct AppIntegration: Codable, Identifiable, Hashable {
    public init(name: String, bundleId: String, status: String, version: String?, path: String?, error: String?) {
        self.name = name
        self.bundleId = bundleId
        self.status = status
        self.version = version
        self.path = path
        self.error = error
    }

    public let name: String
    public let bundleId: String
    public let status: String
    public let version: String?
    public let path: String?
    public let error: String?

    public var id: String { name }

    public var isAvailable: Bool {
        status == "available"
    }

    public enum CodingKeys: String, CodingKey {
        case name
        case bundleId = "bundle_id"
        case status
        case version
        case path
        case error
    }

    public func hash(into hasher: inout Hasher) {
        hasher.combine(name)
    }

    public static func == (lhs: AppIntegration, rhs: AppIntegration) -> Bool {
        lhs.name == rhs.name
    }
}

public struct IntegrationItem: Codable, Identifiable {
    public init(
        externalId: String,
        name: String,
        sourceApp: String,
        itemType: String,
        filePath: String?,
        url: String?,
        content: String?,
        metadata: [String: String],
        createdAt: String?,
        modifiedAt: String?
    ) {
        self.externalId = externalId
        self.name = name
        self.sourceApp = sourceApp
        self.itemType = itemType
        self.filePath = filePath
        self.url = url
        self.content = content
        self.metadata = metadata
        self.createdAt = createdAt
        self.modifiedAt = modifiedAt
    }

    public let externalId: String
    public let name: String
    public let sourceApp: String
    public let itemType: String
    public let filePath: String?
    public let url: String?
    public let content: String?
    public let metadata: [String: String]
    public let createdAt: String?
    public let modifiedAt: String?

    public var id: String { externalId }

    public enum CodingKeys: String, CodingKey {
        case externalId = "external_id"
        case name
        case sourceApp = "source_app"
        case itemType = "item_type"
        case filePath = "file_path"
        case url
        case content
        case metadata
        case createdAt = "created_at"
        case modifiedAt = "modified_at"
    }
}

public struct ImportResult: Codable {
    public init(success: Bool, filePath: String?, error: String?) {
        self.success = success
        self.filePath = filePath
        self.error = error
    }

    public let success: Bool
    public let filePath: String?
    public let error: String?

    public enum CodingKeys: String, CodingKey {
        case success
        case filePath = "file_path"
        case error
    }
}

public struct ExportResult: Codable {
    public init(success: Bool, externalId: String?, error: String?) {
        self.success = success
        self.externalId = externalId
        self.error = error
    }

    public let success: Bool
    public let externalId: String?
    public let error: String?

    public enum CodingKeys: String, CodingKey {
        case success
        case externalId = "external_id"
        case error
    }
}

public struct DEVONthinkDatabase: Codable, Identifiable {
    public init(name: String, uuid: String?, path: String?) {
        self.name = name
        self.uuid = uuid
        self.path = path
    }

    public let name: String
    public let uuid: String?
    public let path: String?

    public var id: String { uuid ?? name }
}

public struct BookendsLibrary: Codable, Identifiable {
    public init(name: String, path: String?) {
        self.name = name
        self.path = path
    }

    public let name: String
    public let path: String?

    public var id: String { path ?? name }
}

public struct TinderboxDocument: Codable, Identifiable {
    public init(name: String, path: String?) {
        self.name = name
        self.path = path
    }

    public let name: String
    public let path: String?

    public var id: String { path ?? name }
}

// MARK: - Errors

public enum IntegrationsError: LocalizedError {
    case invalidURL
    case serverError
    case appNotAvailable(String)
    case createFailed
    /// The engine refused with its own words (#3931).
    case engineRefused(String)

    /// The error for an undocumented status: the engine's `detail` when it gave one, else `serverError`.
    public static func refused(_ payload: UndocumentedPayload) async -> IntegrationsError {
        guard let words = await EngineErrorDetail.message(from: payload) else { return .serverError }
        return .engineRefused(words)
    }

    public var errorDescription: String? {
        switch self {
        case .engineRefused(let words):
            return words
        case .invalidURL:
            return "Invalid URL"
        case .serverError:
            return "Server error"
        case .appNotAvailable(let app):
            return "\(app) is not available"
        case .createFailed:
            return "Failed to create item"
        }
    }
}
