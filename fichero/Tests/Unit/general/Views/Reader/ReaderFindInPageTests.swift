@testable import Fichero
import XCTest

/// #4338 — in-reader find: the pure navigation state and the injected
/// find scripts.
@MainActor
final class ReaderFindInPageTests: XCTestCase {

    // MARK: - The bar's field (panes.chrome.one-filter-pattern)

    /// The Reader's find field is the shared Filter field now (2026-11-27); its clear button only empties the text, so
    /// emptying it must end the find the way the old bar's own clear button did, never leave "1 of 14" behind.
    func testClearingTheFieldEndsTheFind() {
        let state = ReaderSearchState()
        ReaderFindBar.type("letter", into: state)
        state.isActive = true
        state.recordMatches(14)
        XCTAssertEqual(state.query, "letter")

        ReaderFindBar.type("", into: state)
        XCTAssertEqual(state.query, "")
        XCTAssertEqual(state.matchCount, 0)
        XCTAssertFalse(state.isActive)
    }

    // MARK: - Wrap-around navigation

    func testWrappedNavigation() {
        XCTAssertEqual(ReaderSearchState.wrapped(2, count: 5), 2)
        XCTAssertEqual(ReaderSearchState.wrapped(6, count: 5), 1, "past the end wraps to the first match")
        XCTAssertEqual(ReaderSearchState.wrapped(0, count: 5), 5, "before the start wraps to the last match")
        XCTAssertEqual(ReaderSearchState.wrapped(1, count: 0), 0, "no matches -> no selection")
    }

    func testRecordMatchesSelectsFirstMatch() {
        let state = ReaderSearchState()
        state.query = "letter"
        state.recordMatches(14)
        XCTAssertEqual(state.matchCount, 14)
        XCTAssertEqual(state.currentIndex, 1)
        XCTAssertEqual(state.statusText, "1 of 14")

        state.next()
        XCTAssertEqual(state.currentIndex, 2)
        state.previous()
        state.previous()
        XCTAssertEqual(state.currentIndex, 14, "previous from the first match wraps to the last")
    }

    func testNoMatchesStatusAndNegativeCountClamped() {
        let state = ReaderSearchState()
        state.query = "zzz"
        state.recordMatches(0)
        XCTAssertEqual(state.statusText, "No matches")
        state.recordMatches(-3)
        XCTAssertEqual(state.matchCount, 0)
        state.next()
        XCTAssertEqual(state.currentIndex, 0, "navigation is inert with no matches")
    }

    func testDismissClearsEverything() {
        let state = ReaderSearchState()
        state.isActive = true
        state.query = "abc"
        state.recordMatches(3)
        state.dismiss()
        XCTAssertEqual(state.query, "")
        XCTAssertEqual(state.matchCount, 0)
        XCTAssertEqual(state.currentIndex, 0)
        XCTAssertFalse(state.isActive)
        XCTAssertEqual(state.statusText, "", "inactive find shows no status")
    }

    // MARK: - Script builders

    func testFindScriptEscapesTheQuery() {
        let script = DocumentKGPaneRoute.findScript(query: "o'brien \\ test", activePageId: "page-7")
        // The query is the first argument; the active page id (#reader-page-id)
        // rides as the second, so the call no longer closes right after the query.
        XCTAssertTrue(script.contains("__ficheroFind('o\\'brien \\\\ test', 'page-7')"), "quotes and backslashes must be escaped, active page id passed second")
        XCTAssertTrue(script.contains("CSS.highlights"), "highlighting uses the CSS Custom Highlight API — no DOM mutation")
    }

    func testFindScriptDefaultsToNoActivePage() {
        // No active page → empty second argument; the partition is then a no-op
        // and the plain find bar behaves exactly as before (#reader-page-id).
        let script = DocumentKGPaneRoute.findScript(query: "x")
        XCTAssertTrue(script.contains("__ficheroFind('x', '')"), "absent active page id emits an empty second argument")
    }

    func testFindSelectScriptClampsNegativeIndex() {
        XCTAssertTrue(DocumentKGPaneRoute.findSelectScript(index: -4).contains("__ficheroFindSelect(0)"))
        XCTAssertTrue(DocumentKGPaneRoute.findSelectScript(index: 3).contains("__ficheroFindSelect(3)"))
    }

    func testFindScriptDefinesFinderIdempotently() {
        let script = DocumentKGPaneRoute.findScript(query: "x")
        XCTAssertTrue(script.contains("if (!window.__ficheroFind)"), "the finder installs once per page")
        XCTAssertTrue(script.contains("return window.__ficheroFind("), "the script returns the match count")
    }
}
