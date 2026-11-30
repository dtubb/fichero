import Foundation

extension ActivityStore {
    /// Read the engine's per-item states (`GET /api/activity/item-states`, #7119) into the library's document store,
    /// the one source of every working indicator. Called when the job tree changes and when the project opens.
    func refreshItemStates() async {
        guard let store = library?.documentStore else { return }
        do {
            store.applyEngineItemStates(try await activityService.itemStates())
        } catch {
            log.error("ActivityStore: item states read failed \(error.localizedDescription, privacy: .public)")
        }
    }
}
