import SwiftUI

extension RecipeSetupStore {
    /// Runs `start`; when it is refused, shows the refusal alert (`RunRefusalAlert`) and returns false; when it
    /// starts, selects the run in Activity and opens that window (#5576), then returns true.
    @MainActor
    func startAndShow(libraryId: UUID, openWindow: OpenWindowAction, start: () async -> Bool) async -> Bool {
        guard await start() else {
            RunRefusalAlert.show(RunRefusalAlert.words(startError: errorMessage, planRefusals: []))
            return false
        }
        #if os(macOS)
        if let selection = FirstRunWindow.startedRunSelection(jobId: startedRunJobId, projectId: libraryId) {
            ActivityWindowSelectionState.shared.select(selection)
            openWindow(id: ActivityWindowSelectionState.monitorWindowID)
        }
        #endif
        return true
    }
}
