@testable import Fichero
import Foundation
import Testing

/// `run.fail.one-alert-per-attempt`, `run.fail.alerts-coalesce-by-cause`, `run.fail.alert-reaches-a-background-app` (pure content)
/// and `run.fail.activity-says-the-kind` (#6354).
@Suite("Run failure ledger")
struct RunFailureLedgerTests {
    private let now = Date(timeIntervalSince1970: 1_800_000_000)

    private func ledger() -> RunFailureLedger {
        let name = "RunFailureLedgerTests.\(UUID().uuidString)"
        return RunFailureLedger(defaults: UserDefaults(suiteName: name)!)
    }

    private func failed(_ id: String, kind: String = "no-credit", provider: String? = "OpenRouter",
                        at seconds: TimeInterval = 0, failedAtOffset: TimeInterval = -10) -> ActivityJob {
        var job = ActivityJob(id: id, taskType: "workflow", name: "Read \(id)", state: .failed,
                          failedAt: now.addingTimeInterval(failedAtOffset + seconds))
        job.failure = ActivityJob.Failure(kind: kind, words: "\(provider ?? "It") has no credit left.", fix: "Add credit.",
                                          actions: ["retry"], provider: provider)
        return job
    }

    @Test("the same failure listed by two polls alerts once")
    func sameFailureOnce() {
        let ledger = ledger()
        let job = failed("a")
        let first = ledger.fresh([job], now: now)
        #expect(first.count == 1)
        ledger.markSeen(RunFailureLedger.groups(first)[0])
        #expect(ledger.fresh([job], now: now).isEmpty)
    }

    @Test("a relaunch with the key seen alerts nothing")
    func relaunch() {
        let name = "RunFailureLedgerTests.\(UUID().uuidString)"
        let job = failed("a")
        RunFailureLedger(defaults: UserDefaults(suiteName: name)!).markSeen(RunFailureLedger.groups([job])[0])
        #expect(RunFailureLedger(defaults: UserDefaults(suiteName: name)!).fresh([job], now: now).isEmpty)
    }

    @Test("a retry that fails again has a new failed_at and alerts again")
    func newAttempt() {
        let ledger = ledger()
        ledger.markSeen(RunFailureLedger.groups([failed("a")])[0])
        #expect(ledger.fresh([failed("a", failedAtOffset: -5)], now: now).count == 1)
    }

    @Test("a failure older than an hour is not alerted")
    func old() {
        #expect(ledger().fresh([failed("a", failedAtOffset: -3601)], now: now).isEmpty)
    }

    @Test("a failed row with no failure, or one that is not failed, is not alerted")
    func needsAFailure() {
        var bare = failed("a")
        bare.failure = nil
        let running = ActivityJob(id: "b", taskType: "workflow", name: "B", state: .running)
        #expect(ledger().fresh([bare, running], now: now).isEmpty)
    }

    @Test("three no-credit failures for one provider within a minute are one alert naming three ids")
    func coalesces() {
        let groups = RunFailureLedger.groups([failed("a"), failed("b", at: 20), failed("c", at: 40)])
        #expect(groups.count == 1)
        #expect(groups[0].ids == ["a", "b", "c"])
        #expect(groups[0].words == "3 runs stopped: OpenRouter has no credit left.")
    }

    @Test("another provider, a later minute or a kind that is not a cause is its own alert")
    func doesNotCoalesce() {
        #expect(RunFailureLedger.groups([failed("a"), failed("b", provider: "Anthropic")]).count == 2)
        #expect(RunFailureLedger.groups([failed("a"), failed("b", at: 61)]).count == 2)
        #expect(RunFailureLedger.groups([failed("a", kind: "unexpected"), failed("b", kind: "unexpected")]).count == 2)
    }

    @Test("the notification says the alert's words, once per attempt")
    func notification() {
        let group = RunFailureLedger.groups([failed("a"), failed("b", at: 5)])[0]
        let note = RunFailureNotification(group)
        #expect(note.title == "Fichero stopped 2 runs")
        #expect(note.body == "2 runs stopped: OpenRouter has no credit left.\n\nAdd credit.")
        let single = RunFailureNotification(RunFailureLedger.groups([failed("a")])[0])
        #expect(single.title == "Read a stopped")
        #expect(single.identifier == RunFailureLedger.key(failed("a")))
    }

    @Test("a failed row says the failure's words then its fix, else the reason, else nothing")
    func rowWords() {
        #expect(failed("a").failureLine == "OpenRouter has no credit left.\n\nAdd credit.")
        var old = failed("a")
        old.failure = nil
        #expect(old.failureLine == nil)
        let reasoned = ActivityJob(id: "r", name: "R", state: .failed, reason: "Kraken not installed")
        #expect(reasoned.failureLine == "Kraken not installed")
    }
}
