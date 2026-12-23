@testable import Fichero
import XCTest

/// A launch window that began before the engine was ready asks again once it is (#7078): the library load it
/// began parked (no engine yet, or a grant gate), and nothing re-asked, so the pane said "Loading documents…"
/// for good while a window opened later read the library at once.
final class LaunchWindowLoadTests: XCTestCase {
    func testAWindowAsksForALoadWhenTheEngineIsReadyAndTheLibraryIsNeitherLoadedNorLoading() {
        XCTAssertTrue(LibraryManager.windowShouldAskForLoad(engineReady: true, loaded: false, loading: false))
    }

    func testAWindowDoesNotAskBeforeTheEngineIsReady() {
        XCTAssertFalse(LibraryManager.windowShouldAskForLoad(engineReady: false, loaded: false, loading: false))
    }

    func testAWindowDoesNotAskForALibraryThatIsLoadedOrLoading() {
        XCTAssertFalse(LibraryManager.windowShouldAskForLoad(engineReady: true, loaded: true, loading: false))
        XCTAssertFalse(LibraryManager.windowShouldAskForLoad(engineReady: true, loaded: false, loading: true))
    }

    func testTheReaskKeepsAGrantGateThatIsStillSet() async {
        // A grant in flight holds the gate; the engine-ready re-ask must not release it (#3986-A, #3773).
        let manager = LibraryManager.shared
        let library = manager.createNewLibrary()
        manager.backendIsReady = true
        manager.setLoadState(.awaitingGrant, for: library.id)
        defer { manager.clearLoadState(.awaitingGrant, for: library.id) }

        await manager.askForLoadOnEngineReady(library, engineReady: true)

        XCTAssertTrue(manager.loadState(for: library.id) == .awaitingGrant, "the re-ask released a gate in flight")
        XCTAssertFalse(manager.loadState(for: library.id) == .loading)
        XCTAssertFalse(manager.isLoaded(library.id))
    }

    func testAClearOnlyUndoesTheStateItExpects() {
        // A grant that lands late must not undo a library that has since loaded (#3989).
        let manager = LibraryManager.shared
        let library = manager.createNewLibrary()
        manager.setLoadState(.loaded, for: library.id)
        defer { manager.setLoadState(.notLoaded, for: library.id) }

        manager.clearLoadState(.awaitingGrant, for: library.id)

        XCTAssertTrue(manager.isLoaded(library.id))
    }

    func testAFailedGrantClearsItsOwnGate() {
        let manager = LibraryManager.shared
        let library = manager.createNewLibrary()
        manager.setLoadState(.awaitingGrant, for: library.id)

        manager.grantDidFail(for: library)

        XCTAssertFalse(manager.loadState(for: library.id) == .awaitingGrant)
    }

    func testTheBackgroundReaskReturnsAtOnceAndKeepsAGateThatIsSet() async {
        // Called without `await`: the caller is not held while the load runs (#7078).
        let manager = LibraryManager.shared
        let library = manager.createNewLibrary()
        manager.backendIsReady = true
        manager.setLoadState(.awaitingGrant, for: library.id)
        defer { manager.clearLoadState(.awaitingGrant, for: library.id) }

        let task = manager.askForLoadOnEngineReadyInBackground(library, engineReady: true)
        await task.value

        XCTAssertTrue(manager.loadState(for: library.id) == .awaitingGrant)
        XCTAssertFalse(manager.loadState(for: library.id) == .loading)
    }

    func testAProjectHasOneLoadStateAndAGrantEndsItInPlace() {
        let manager = LibraryManager.shared
        let library = manager.createNewLibrary()
        XCTAssertEqual(manager.loadState(for: library.id), .notLoaded)

        manager.setLoadState(.awaitingGrant, for: library.id)
        XCTAssertEqual(manager.loadState(for: library.id), .awaitingGrant)
        XCTAssertFalse(manager.isLoaded(library.id))

        manager.setLoadState(.loaded, for: library.id)
        manager.grantDidFail(for: library)  // a late grant failure does not undo a load
        XCTAssertEqual(manager.loadState(for: library.id), .loaded)
        XCTAssertEqual(manager.loadedIds, [library.id])
    }

    func testAFailedStateIsAskedAgain() {
        let manager = LibraryManager.shared
        let library = manager.createNewLibrary()
        manager.setLoadState(.failed("refused"), for: library.id)
        XCTAssertFalse(manager.isLoaded(library.id))
        XCTAssertTrue(LibraryManager.windowShouldAskForLoad(
            engineReady: true, loaded: manager.isLoaded(library.id), loading: manager.loadState(for: library.id) == .loading
        ))
    }

    func testRemovingAProjectClearsItsLoadStateAndRetryCount() {
        let manager = LibraryManager.shared
        let library = manager.createNewLibrary()
        manager.setLoadState(.loaded, for: library.id)
        manager.libraryLoadRetryAttempts[library.id] = 2

        manager.removeOpenLibraries([library.id])

        XCTAssertEqual(manager.loadState(for: library.id), .notLoaded)
        XCTAssertNil(manager.libraryLoadRetryAttempts[library.id])
        XCTAssertFalse(manager.openLibraries.contains { $0.id == library.id })
    }

    /// #8261: a closed project's stores are dropped from the static registries, not kept for the session.
    func testRemovingAProjectDropsItsStoresFromTheRegistries() {
        let manager = LibraryManager.shared
        let library = manager.createNewLibrary()
        let segments = SegmentStore.shared(for: library.segmentService)
        let flagged = FlaggedLineStore.shared(for: library.segmentService)
        let entities = ArtifactEntityStore.shared(for: library.artifactService)
        XCTAssertTrue(segments === SegmentStore.shared(for: library.segmentService))

        manager.removeOpenLibraries([library.id])

        XCTAssertFalse(segments === SegmentStore.shared(for: library.segmentService))
        XCTAssertFalse(flagged === FlaggedLineStore.shared(for: library.segmentService))
        XCTAssertFalse(entities === ArtifactEntityStore.shared(for: library.artifactService))
    }
}
