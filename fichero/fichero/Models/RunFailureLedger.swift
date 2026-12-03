import Foundation

/// Which failed runs the app raises an alert for, and how many alerts they make (`run.fail.one-alert-per-attempt`,
/// `run.fail.alerts-coalesce-by-cause`, #6354). The kind, the words and the actions are the engine's (`failure.classify`);
/// nothing here classifies a failure, it only counts attempts and groups the ones that share a cause.
struct RunFailureLedger {
    /// One alert's worth: the runs it names, in the order they failed, and the failure whose words and actions it shows.
    struct Group: Equatable {
        let jobs: [ActivityJob]
        var ids: [String] { jobs.map(\.id) }
        var lead: ActivityJob { jobs[0] }

        /// The words the alert opens with: the engine's own for one run, "<n> runs stopped: <words>" for several.
        var words: String {
            let words = lead.failure?.words ?? ""
            return jobs.count > 1 ? "\(jobs.count) runs stopped: \(words)" : words
        }
    }

    /// The kinds whose cause is the provider's or the person's account, not the run: several of them in a minute are one problem.
    static let coalescingKinds: Set<String> = ["no-credit", "key-refused", "rate-limited", "network"]
    static let coalesceWindow: TimeInterval = 60
    /// A failure older than this at launch is not alerted (it stays in Activity).
    static let freshWindow: TimeInterval = 60 * 60

    private let defaults: UserDefaults
    private static let seenDefaultsKey = "activity.runFailure.seenAttempts"

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
    }

    /// The attempts already alerted, by `id@failed_at`; kept across launches.
    var seen: Set<String> { Set(defaults.stringArray(forKey: Self.seenDefaultsKey) ?? []) }

    static func key(_ job: ActivityJob) -> String {
        ActivityErrorWindow.seenKey(job.id, failedAt: job.failedAt)
    }

    /// The failed runs in `jobs` that carry a `failure`, were not alerted before and did not fail more than an hour before `now`.
    func fresh(_ jobs: [ActivityJob], now: Date = Date()) -> [ActivityJob] {
        let seen = seen
        return jobs.filter { job in
            guard job.state.isFailed, job.failure != nil, !seen.contains(Self.key(job)) else { return false }
            guard let failedAt = job.failedAt else { return true }
            return now.timeIntervalSince(failedAt) <= Self.freshWindow
        }
    }

    /// The alerts for `jobs` (already `fresh`): runs of one coalescing kind and provider that failed within a minute of the
    /// group's first are one alert; every other run is its own.
    static func groups(_ jobs: [ActivityJob]) -> [Group] {
        var groups: [[ActivityJob]] = []
        for job in jobs.sorted(by: { ($0.failedAt ?? .distantPast) < ($1.failedAt ?? .distantPast) }) {
            if let index = groups.firstIndex(where: { canJoin(job, $0[0]) }) {
                groups[index].append(job)
            } else {
                groups.append([job])
            }
        }
        return groups.map(Group.init)
    }

    private static func canJoin(_ job: ActivityJob, _ first: ActivityJob) -> Bool {
        guard let kind = job.failure?.kind, coalescingKinds.contains(kind),
              kind == first.failure?.kind, job.failure?.provider == first.failure?.provider else { return false }
        guard let at = job.failedAt, let firstAt = first.failedAt else { return false }
        return at.timeIntervalSince(firstAt) <= coalesceWindow
    }

    /// The alert was dismissed or acted on: its runs' attempts are seen, so a relaunch or a later poll does not raise it again.
    /// A retry that fails again has a new `failed_at`, so it is a new key and alerts again.
    func markSeen(_ group: Group) {
        let kept = seen.union(group.jobs.map(Self.key))
        defaults.set(Array(kept), forKey: Self.seenDefaultsKey)
    }
}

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

extension ActivityJob {
    /// A failed row's line: the failure's `words` first and its `fix` under them; the row's `reason` for a row with no `failure`
    /// (an engine from before it); nil when it has neither (`run.fail.activity-says-the-kind`).
    var failureLine: String? {
        if let failure {
            return FailureAlertPrompt.message(why: failure.words, fix: failure.fix)
        }
        guard let reason, !reason.isEmpty else { return nil }
        return reason
    }
}
