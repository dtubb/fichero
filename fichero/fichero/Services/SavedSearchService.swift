import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime
import OSLog

private let logger = Logger(subsystem: "app.fichero.fichero", category: "SavedSearchService")

/// SavedSearchService using the generated OpenAPI client.
/// This replaces the manual APIClient with type-safe generated calls.
@MainActor
@Observable
class SavedSearchService {
    private let client: FicheroClient

    init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    // MARK: - Published State

    /// All saved searches loaded from backend
    var savedSearches: [SavedSearch] = []

    // MARK: - API Methods

    /// Save a search.
    func saveSearch(
        query: String,
        isSmartSearch: Bool = true,
        filters: [String: String]? = nil,
        searchType: String = "hybrid",
        sortBy: String = "relevance",
        sortDirection: String = "desc"
    ) async throws -> SavedSearchAPI {
        let request = Components.Schemas.SavedSearchCreate(
            query: query,
            isSmartSearch: isSmartSearch,
            filters: try filters.map { .init(additionalProperties: try Self.objectContainer($0)) },
            searchType: searchType,
            sortBy: sortBy,
            sortDirection: sortDirection
        )

        let response = try await client.api.saveSearchApiSearchSavedPost(.init(
            body: .json(request)
        ))

        switch response {
        case .ok(let okResponse):
            return convertToSavedSearchAPI(try okResponse.body.json)
        default:
            throw SavedSearchServiceError.unexpectedResponse
        }
    }

    /// List all saved searches.
    func listSavedSearches() async throws -> [SavedSearchAPI] {
        let response = try await client.api.listSavedSearchesApiSearchSavedGet(.init())

        switch response {
        case .ok(let okResponse):
            let searches = try okResponse.body.json
            return searches.items.map { convertToSavedSearchAPI($0) }
        default:
            throw SavedSearchServiceError.unexpectedResponse
        }
    }

    /// Delete a saved search.
    func deleteSavedSearch(_ id: String) async throws {
        let response = try await client.api.deleteSavedSearchApiSearchSavedSearchIdDelete(.init(
            path: .init(searchId: id),
        ))

        switch response {
        case .ok:
            // Update local array to trigger UI refresh
            savedSearches.removeAll { $0.id == id }
            return
        default:
            throw SavedSearchServiceError.unexpectedResponse
        }
    }

    /// Duplicate a saved search.
    func duplicateSavedSearch(_ id: String) async throws -> SavedSearchAPI {
        let response = try await client.api.duplicateSavedSearchApiSearchSavedSearchIdDuplicatePost(.init(
            path: .init(searchId: id),
        ))

        switch response {
        case .ok(let okResponse):
            return convertToSavedSearchAPI(try okResponse.body.json)
        default:
            throw SavedSearchServiceError.unexpectedResponse
        }
    }

    /// Rename a saved search.
    func renameSavedSearch(_ id: String, newName: String) async throws -> SavedSearchAPI {
        return try await updateSavedSearch(id, name: newName)
    }

    /// Update a saved search.
    func updateSavedSearch(
        _ id: String,
        query: String? = nil,
        name: String? = nil,
        isSmartSearch: Bool? = nil,
        filters: [String: String]? = nil,
        searchType: String? = nil,
        sortBy: String? = nil,
        sortDirection: String? = nil,
        folderPath: String? = nil
    ) async throws -> SavedSearchAPI {
        // Use typed fields on SavedSearchUpdate. See 31fc4141 for why dumping
        // everything into additionalProperties silently dropped writes.
        var filtersPayload: Components.Schemas.SavedSearchUpdate.FiltersPayload?
        if let filters = filters {
            filtersPayload = .init(additionalProperties: try Self.objectContainer(filters))
        }

        let request = Components.Schemas.SavedSearchUpdate(
            query: query,
            name: name,
            isSmartSearch: isSmartSearch,
            filters: filtersPayload,
            searchType: searchType,
            sortBy: sortBy,
            sortDirection: sortDirection,
            folderPath: folderPath
        )

        let response = try await client.api.updateSavedSearchApiSearchSavedSearchIdPut(.init(
            path: .init(searchId: id),
            body: .json(request)
        ))

        switch response {
        case .ok(let okResponse):
            let result = convertToSavedSearchAPI(try okResponse.body.json)

            // Update local array to trigger UI refresh
            if let index = savedSearches.firstIndex(where: { $0.id == id }) {
                if let newQuery = query {
                    savedSearches[index].query = newQuery
                }
                if let newName = name {
                    savedSearches[index].name = newName
                }
                if let newFolderPath = folderPath {
                    savedSearches[index].folderPath = newFolderPath
                }
            }

            return result
        default:
            throw SavedSearchServiceError.unexpectedResponse
        }
    }

    /// Move saved search to a different folder.
    func moveToFolder(_ id: String, folderPath: String) async throws -> SavedSearchAPI {
        return try await updateSavedSearch(id, folderPath: folderPath)
    }

    /// Reorder saved searches.
    func reorderSavedSearches(_ searchIds: [String], folderPath: String = "/") async throws {
        // Note: The generated API expects just an array of search IDs as the body
        let response = try await client.api.reorderSavedSearchesApiSearchSavedReorderPost(.init(
            query: .init(folderPath: folderPath),
            body: .json(searchIds)
        ))

        switch response {
        case .ok:
            return
        default:
            throw SavedSearchServiceError.unexpectedResponse
        }
    }

    /// Load saved searches from backend and update property
    func loadSavedSearches() async throws {
        let apiSearches = try await listSavedSearches()
        savedSearches = apiSearches.map(savedSearch(from:))
    }

    /// Convert API responses to local SavedSearch models for sidebar.
    func getSavedSearchesForSidebar() async throws -> [SavedSearch] {
        let apiSearches = try await listSavedSearches()
        return apiSearches.map(savedSearch(from:))
    }

    // MARK: - Type Conversion

    private static func objectContainer(_ filters: [String: String]) throws -> OpenAPIObjectContainer {
        let cast: [String: any Sendable] = filters.reduce(into: [:]) { acc, pair in acc[pair.key] = pair.value }
        return try OpenAPIObjectContainer(unvalidatedValue: cast)
    }

    /// Convert generated type to app type
    private func convertToSavedSearchAPI(_ generated: Components.Schemas.SavedSearchResponse) -> SavedSearchAPI {
        SavedSearchAPI(
            id: generated.id,
            query: generated.query,
            name: generated.name,
            isSmartSearch: generated.isSmartSearch,
            filters: generated.filters.map { payload in
                payload.additionalProperties.value.compactMapValues { $0 as? String }
            },
            searchType: generated.searchType,
            sortBy: generated.sortBy,
            sortDirection: generated.sortDirection,
            folderPath: generated.folderPath,
            sortOrder: generated.sortOrder,
            createdAt: generated.createdAt
        )
    }

    private func savedSearch(from api: SavedSearchAPI) -> SavedSearch {
        SavedSearch(
            id: api.id,
            name: api.name ?? api.query,
            query: api.query,
            // ponytail: backend filter mapping is still stringly; add typed
            // decode when the panel is wired back in.
            filters: SearchFilters(),
            savedFilters: api.filters ?? [:],
            searchType: api.searchType,
            sortBy: api.sortBy,
            sortDirection: api.sortDirection,
            isSmartSearch: api.isSmartSearch,
            folderPath: api.folderPath,
            sortOrder: api.sortOrder
        )
    }
}

// MARK: - Error Types

enum SavedSearchServiceError: Error, LocalizedError {
    case unexpectedResponse
    case invalidData
    case notFound

    var errorDescription: String? {
        switch self {
        case .unexpectedResponse:
            return "Unexpected response from server"
        case .invalidData:
            return "Invalid data received"
        case .notFound:
            return "Saved search not found"
        }
    }
}
