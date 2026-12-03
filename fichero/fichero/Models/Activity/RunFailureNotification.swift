import Foundation

/// The user notification for a failure alert when the app is not active (`run.fail.alert-reaches-a-background-app`): the same
/// words as the alert, nothing else worked out here. Pure content; the caller hands it to `UNUserNotificationCenter`.
struct RunFailureNotification: Equatable {
    let title: String
    let body: String
    /// One per attempt: the first run's `id@failed_at`, so a second post for the same attempt replaces the first.
    let identifier: String

    init(_ group: RunFailureLedger.Group) {
        let lead = group.lead
        title = group.jobs.count > 1 ? "Fichero stopped \(group.jobs.count) runs" : "\(lead.name) stopped"
        body = FailureAlertPrompt.message(why: group.words, fix: lead.failure?.fix)
        identifier = RunFailureLedger.key(lead)
    }
}
