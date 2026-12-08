import Darwin
import Foundation
import os
import OSLog

nonisolated private let logger = Logger(subsystem: "app.fichero.fichero", category: "LaunchProfile")

/// The launch timeline (#3946), emitted twice for two different readers:
///
/// **A log line, for `log stream`** — every milestone carries elapsed-since-
/// process-start, so one command answers "where did the launch time go", and a
/// phase duration is just the gap between two lines. (#4690: the dev-tree
/// `import fichero_server.api.main` measures ~2.5s cold / ~1.5s warm; the
/// BUNDLED engine's cold start is not yet measured — this timeline plus
/// `_api_stamp()` on the engine side exist to answer that, not to confirm a
/// number recalled from an earlier comment.)
///
///     log stream --info --predicate 'subsystem == "app.fichero.fichero"'
///
/// **A signpost, for Instruments** — because a log line cannot be a trace.
/// Signposts nest, carry real intervals, and Instruments renders them natively:
/// the `.pointsOfInterest` category lands on the Points of Interest track in
/// EVERY template (Time Profiler included) with no configuration, so a launch
/// shows up as labelled bars above the sampled stacks rather than as text you
/// have to correlate by hand.
///
/// **The epoch is the kernel's process-start time**, not our first line of Swift.
/// That distinction is the entire first interval: "app start → AppState.init" is
/// dyld + static init + everything before our code, and measuring it from our own
/// first line would report it as ~0ms and hide it.
enum LaunchProfile {
    /// `.pointsOfInterest` is what makes these show up without configuring an
    /// os_signpost instrument by hand.
    nonisolated static let signposter = OSSignposter(
        subsystem: "app.fichero.fichero",
        category: .pointsOfInterest
    )

    /// Process start, from `KERN_PROC_PID`. Falls back to first touch — which
    /// makes the first interval read ~0 instead of absurd — and says so loudly,
    /// because a profile that quietly measures the wrong thing is worse than none.
    nonisolated static let epoch: Date = {
        if let start = processStartDate() { return start }
        logger.warning("⏱ launch epoch unavailable — times are from first touch, NOT process start")
        return Date()
    }()

    /// Milliseconds since the process started.
    nonisolated static var elapsedMs: Double { Date().timeIntervalSince(epoch) * 1000 }

    /// Record a launch milestone: one line on the absolute timeline, one signpost
    /// event for Instruments.
    ///
    /// Milestones are absolute rather than durations because the question is
    /// "where did the time go", which needs one ordered timeline, not a scatter of
    /// independent stopwatches. The signpost carries no elapsed value — Instruments
    /// timestamps it, which is the whole point of using signposts over log lines.
    ///
    /// `name` is a `StaticString` so it can be the signpost's real name (varying
    /// data goes in `detail`); a dynamic name would collapse every milestone into
    /// one indistinguishable lane in Instruments.
    nonisolated static func milestone(_ name: StaticString, detail: String = "") {
        let label = detail.isEmpty ? name.description : "\(name.description) (\(detail))"
        logger.info("⏱ \(label, privacy: .public) @ \(elapsedMs, format: .fixed(precision: 1))ms")
        signposter.emitEvent(name, id: .exclusive, "\(detail, privacy: .public)")
        emitToStderrIfProfiling(label)
        if let line = summaries.withLock({ $0.record(name.description, at: elapsedMs) }) {
            logger.info("⏱ \(line, privacy: .public)")
            emitToStderrIfProfiling(line)
        }
    }

    /// The milestone times of this launch; yields the summary line once, when the last step is logged.
    nonisolated private static let summaries = OSAllocatedUnfairLock(initialState: LaunchSummary())

    /// Also print the milestone to stderr when `FICHERO_LAUNCH_PROFILE_STDOUT=1`.
    /// (#4690, corrected 2026-09-17: this used to blame TCC — a shell lacking
    /// permission to read another process's unified log. That isn't it: a real
    /// `log show` query the same night surfaced this subsystem's `.error` and
    /// `.notice` lines fine, only the `.info`-level milestones were missing.
    /// The actual mechanism is retention — info/debug messages are not
    /// persisted to the on-disk log store by default; they're only visible
    /// live, via `log stream` while attached, or if a persistence profile is
    /// installed. `log show --info`/`--debug` only replay what a live session
    /// already captured, so querying after the fact with no `log stream`
    /// running returns nothing for these, TCC or not.) That makes the launch
    /// timeline capturable by `nohup app 2>timeline.log` for CI/headless
    /// startup measurement, or for any retrospective read after the fact. Off
    /// by default; zero cost in normal runs.
    nonisolated private static let profileToStderr =
        ProcessInfo.processInfo.environment["FICHERO_LAUNCH_PROFILE_STDOUT"] == "1"
    nonisolated private static func emitToStderrIfProfiling(_ label: String) {
        guard profileToStderr else { return }
        FileHandle.standardError.write(
            Data("⏱ \(label) @ \(String(format: "%.1f", elapsedMs))ms\n".utf8)
        )
    }

    /// Open a signpost interval for a launch phase. The caller holds the returned
    /// state and closes it with `endPhase` — usually via `defer`, so a phase that
    /// throws still renders as a bar that ends where it failed.
    static func beginPhase(_ name: StaticString) -> OSSignpostIntervalState {
        signposter.beginInterval(name, id: signposter.makeSignpostID())
    }

    static func endPhase(_ name: StaticString, _ state: OSSignpostIntervalState) {
        signposter.endInterval(name, state)
    }

    // MARK: - The whole-launch interval

    /// The one interval whose ends live in different types — `AppState.init` opens
    /// it, `ContentView`'s first frame closes it — so it cannot be a local `defer`
    /// and needs exactly this much state.
    ///
    /// It starts at the earliest code we own, NOT at process start: a signpost
    /// cannot be emitted retroactively. The pre-main run-up is what the log line's
    /// elapsed value covers, and what Instruments' App Launch template already
    /// measures on its own.
    @MainActor private static var launchState: OSSignpostIntervalState?

    /// Second interval, same start as `launchState`, closed at engine-ready
    /// instead of shell-mount (#4690 measurement trap: `endLaunch` fires when
    /// `ContentView`'s first frame appears, which is BEFORE the engine answers —
    /// our own launch metric was excluding the expensive half). This one closes
    /// at `markReady()` so "launch" duration actually covers the engine cold
    /// start, not just SwiftUI shell-mount.
    @MainActor private static var launchToEngineReadyState: OSSignpostIntervalState?

    @MainActor static func beginLaunch() {
        guard launchState == nil else { return }
        launchState = beginPhase("launch")
        launchToEngineReadyState = beginPhase("launch-to-engine-ready")
    }

    /// Idempotent: only the FIRST frame closes the launch. `onAppear` fires again
    /// on later re-appearances, and re-closing would either crash or draw a
    /// nonsense bar across the whole session.
    @MainActor static func endLaunch() {
        guard let state = launchState else { return }
        launchState = nil
        endPhase("launch", state)
    }

    /// Closes the engine-ready interval — call once, right after `markReady()`.
    /// Idempotent for the same reason as `endLaunch`: a heartbeat-recovery re-mark
    /// must not re-close (or double-emit) this interval.
    @MainActor static func endLaunchToEngineReady() {
        guard let state = launchToEngineReadyState else { return }
        launchToEngineReadyState = nil
        endPhase("launch-to-engine-ready", state)
    }

    /// The kernel's start time for this process. Reading our OWN pid is permitted
    /// under the App Sandbox, so this works in every channel.
    nonisolated private static func processStartDate() -> Date? {
        var info = kinfo_proc()
        var size = MemoryLayout<kinfo_proc>.stride
        var mib: [Int32] = [CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid()]
        guard sysctl(&mib, u_int(mib.count), &info, &size, nil, 0) == 0 else { return nil }
        let started = info.kp_proc.p_starttime
        guard started.tv_sec > 0 else { return nil }
        return Date(
            timeIntervalSince1970: TimeInterval(started.tv_sec)
                + TimeInterval(started.tv_usec) / 1_000_000
        )
    }
}

/// One launch's steps against their starting budgets (#7262), release build, warm disk, three projects. Each step is the time
/// from the milestone before it in this list; a milestone logged earlier than the one before it shows as a negative step.
struct LaunchSummary {
    nonisolated static let steps: [(name: String, milestone: String, budgetMs: Double)] = [
        ("first frame", "ContentView first-frame — main content visible", 1500),
        ("engine spawned", "engine spawn returned", 500),
        ("first health", "engine bound (health + identity answered)", 2000),
        ("ready", "markReady", 1000),
    ]
    /// Measured from `markReady`, not from the step before.
    nonisolated static let afterReady: [(name: String, milestone: String, budgetMs: Double)] = [
        ("front project", "front library ready", 1500),
        ("all projects", "all libraries ready", 3000),
    ]
    nonisolated static let lastMilestone = "all libraries ready"

    private var at: [String: Double] = [:]

    /// The summary line when `name` completes the launch; nil before that and on a later repeat of a milestone.
    nonisolated mutating func record(_ name: String, at ms: Double) -> String? {
        guard at[name] == nil else { return nil }
        at[name] = ms
        return name == Self.lastMilestone ? line() : nil
    }

    /// `launch summary: <step> <ms>/<budget> ms [OVER], …`, slowest step first; a step not logged reads `not logged`.
    nonisolated func line() -> String {
        var rows: [(text: String, ms: Double)] = []
        var previous = 0.0
        for step in Self.steps {
            guard let end = at[step.milestone] else {
                rows.append(("\(step.name) not logged/\(Int(step.budgetMs)) ms OVER", .infinity))
                continue
            }
            rows.append(Self.row(step.name, end - previous, step.budgetMs))
            previous = end
        }
        let ready = at["markReady"]
        for step in Self.afterReady {
            guard let end = at[step.milestone], let ready else {
                rows.append(("\(step.name) not logged/\(Int(step.budgetMs)) ms OVER", .infinity))
                continue
            }
            rows.append(Self.row(step.name, end - ready, step.budgetMs))
        }
        return "launch summary: " + rows.sorted { $0.ms > $1.ms }.map(\.text).joined(separator: ", ")
    }

    nonisolated private static func row(_ name: String, _ ms: Double, _ budget: Double) -> (text: String, ms: Double) {
        let over = ms > budget ? " OVER" : ""
        return ("\(name) \(Int(ms.rounded()))/\(Int(budget)) ms\(over)", ms)
    }
}
