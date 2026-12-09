@testable import Fichero
import Foundation
import XCTest

/// `search.saved.rename-keeps-the-query`, `search.saved.keeps-scope-and-filters` (#6790): a saved search has a name and a
/// query, and runs with the scope and Ask mode it was saved with.
final class SavedSearchRenameKeepsTheQueryTests: XCTestCase {
    func testTheAPIRowDecodesItsNameBesideItsQuery() throws {
        let json = """
        {"id": "s1", "query": "asprilla goals", "name": "Goals", "is_smart_search": true, "filters": null,
         "search_type": "hybrid", "sort_by": "relevance", "sort_direction": "desc", "folder_path": "/",
         "sort_order": 0, "created_at": "2026-11-20T00:00:00"}
        """
        let row = try JSONDecoder().decode(SavedSearchAPI.self, from: Data(json.utf8))
        XCTAssertEqual(row.name, "Goals")
        XCTAssertEqual(row.query, "asprilla goals")
    }

    func testARowSavedWithoutANameDecodesWithNone() throws {
        let json = """
        {"id": "s1", "query": "q", "is_smart_search": true, "filters": null, "search_type": "hybrid",
         "sort_by": "relevance", "sort_direction": "desc", "folder_path": "/", "sort_order": 0,
         "created_at": "2026-11-20T00:00:00"}
        """
        let row = try JSONDecoder().decode(SavedSearchAPI.self, from: Data(json.utf8))
        XCTAssertNil(row.name)
    }

    func testTheScopeAndAskModeRoundTripThroughTheFiltersMap() {
        let saved = SavedSearchRun(scope: .folder, folderId: "f1", ask: false)
        XCTAssertEqual(SavedSearchRun(filters: saved.filters), saved)
    }

    func testASearchSavedBeforeScopeWasKeptRunsAsThisProjectWithAskOn() {
        XCTAssertEqual(SavedSearchRun(filters: [:]), SavedSearchRun(scope: .project, folderId: nil, ask: true))
    }
}
