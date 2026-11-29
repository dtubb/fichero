import Foundation

/// Deleting a layout order (`affordances.failure.delete-order-alerts`, #7109): the audited delete, then a re-read of the list.
/// Every way it can fail comes back as the alert to show; nil means it worked and the list is current.
enum OrderDeletion {
    static let title = "The order could not be deleted"

    /// `delete` is nil when the service it needs is missing, which is a failure too. A failed re-read is reported, since the
    /// deleted order would otherwise stay listed.
    @MainActor
    static func run(
        orderName: String,
        delete: (() async throws -> Void)?,
        reload: () async throws -> Void
    ) async -> FailureAlertPrompt? {
        guard let delete else {
            return .failed(title, object: orderName, reason: "Fichero is not connected to this library's segment service.")
        }
        do {
            try await delete()
        } catch {
            return .failed(title, object: orderName, error: error)
        }
        do {
            try await reload()
        } catch {
            return .failed(title, object: orderName,
                           reason: "It was deleted, but the list of orders could not be read again: \(error.localizedDescription)")
        }
        return nil
    }
}
