import SwiftUI

/// What the run sheet was asked to run, and on which project (`segment-actions.run-sheet-from-the-outline`, #7112).
struct RunSheetItem: Identifiable, Equatable {
    let id = UUID()
    let libraryId: UUID
    let scope: RunSheetScope
}
