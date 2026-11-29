import SwiftUI

/// The one presenter every entry point calls; the library window shows the sheet for its own project.
@MainActor
@Observable
final class RunSheetPresenter {
    static let shared = RunSheetPresenter()
    var item: RunSheetItem?

    /// Open the sheet; false when the entry has nothing to run on.
    @discardableResult
    func present(_ entry: RunSheetEntry, libraryId: UUID) -> Bool {
        guard let scope = entry.scope else { return false }
        item = RunSheetItem(libraryId: libraryId, scope: scope)
        return true
    }
}
