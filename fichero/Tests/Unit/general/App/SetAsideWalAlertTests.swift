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
        let d = try defaults()
        let pending = SetAsideWalAlert.pending(health: note, defaults: d)
        XCTAssertEqual(pending.count, 1)
        XCTAssertNotNil(pending[0].range(of: "app.duckdb"))
        XCTAssertNotNil(pending[0].range(of: "last-good-1"))
        XCTAssertTrue(SetAsideWalAlert.pending(health: nil, defaults: d).isEmpty)
    }

    func testTheAlertIsShownOncePerSetAsideFile() throws {
        let d = try defaults()
        let second = note.replacingOccurrences(of: "20261230T010203Z", with: "20261231T000000Z")
        let both = note + "\n" + second
        XCTAssertEqual(SetAsideWalAlert.pending(health: both, defaults: d).count, 2)
        SetAsideWalAlert.markAlerted(note, defaults: d)
        XCTAssertEqual(SetAsideWalAlert.pending(health: both, defaults: d), [second])
    }
}
