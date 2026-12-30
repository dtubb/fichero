@testable import Fichero
import XCTest

/// #8775 — a set-aside WAL shows one alert at launch, naming the file and the backup.
final class SetAsideWalAlertTests: XCTestCase {
    private let note = "The last session's un-checkpointed changes to app.duckdb could not be read and were set aside "
        + "as app.duckdb.wal.unreplayable-20261230T010203Z. The newest backup is app.duckdb.last-good-1."

    private func defaults() throws -> UserDefaults {
        try XCTUnwrap(UserDefaults(suiteName: "SetAsideWalAlertTests-\(UUID().uuidString)"))
    }

    func testASetAsideWalShowsOneAlertNamingTheFileAndTheBackup() throws {
        let store = try defaults()
        let pending = SetAsideWalAlert.pending(health: note, defaults: store)
        XCTAssertEqual(pending.count, 1)
        XCTAssertNotNil(pending[0].range(of: "app.duckdb"))
        XCTAssertNotNil(pending[0].range(of: "last-good-1"))
        XCTAssertTrue(SetAsideWalAlert.pending(health: nil, defaults: store).isEmpty)
    }

    func testTheAlertIsShownOncePerSetAsideFile() throws {
        let store = try defaults()
        let second = note.replacingOccurrences(of: "20261230T010203Z", with: "20261231T000000Z")
        let both = note + "\n" + second
        XCTAssertEqual(SetAsideWalAlert.pending(health: both, defaults: store).count, 2)
        SetAsideWalAlert.markAlerted(note, defaults: store)
        XCTAssertEqual(SetAsideWalAlert.pending(health: both, defaults: store), [second])
    }
}
