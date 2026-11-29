@testable import Fichero
import XCTest

/// `engine.launch.no-engine-call-before-ready`: what a library open or the launch alert would send the engine waits
/// for the readiness probe, then runs once.
@MainActor
final class NoEngineCallBeforeReadyTests: XCTestCase {
    func testOpensWaitForTheEngineThenRunOnce() {
        let manager = LibraryManager.shared
        var ran = 0
        manager.openedBeforeReady = [{ ran += 1 }, { ran += 1 }]
        XCTAssertEqual(ran, 0, "nothing runs while the engine is not ready")
        manager.runOpensWaitingForTheEngine()
        XCTAssertEqual(ran, 2)
        manager.runOpensWaitingForTheEngine()
        XCTAssertEqual(ran, 2, "a second ready does not repeat them")
    }

    func testTheLaunchAlertChecksAgainWhenTheEngineIsReady() {
        let ids = [UUID()]
        XCTAssertNotEqual(StoppedAtQuitAlert.checkKey(libraryIds: ids, engineReady: false),
                          StoppedAtQuitAlert.checkKey(libraryIds: ids, engineReady: true))
    }
}
