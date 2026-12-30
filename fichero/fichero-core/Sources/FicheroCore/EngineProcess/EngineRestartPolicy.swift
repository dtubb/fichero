import Darwin
import Foundation

/// When the app may restart a LIVE engine (`engine.restart-waits-for-the-work`, #6176; owner 2026-10-26: "far too aggressive").
/// A missed health ping only means the engine is busy: Kraken, an import or an embed can hold its event loop for many
/// seconds. The app restarts it only after it has not answered for `hungSeconds`, and for `hungWithWorkSeconds` while an
/// import or a job is running; before that it waits and says it is busy. Pure, so the patience is tested without an engine.
public enum EngineRestartPolicy {
    /// The heartbeat pings this often (`AppState.startBackendHeartbeat`).
    public static let pingSeconds = 5
    /// No answer for this long, with nothing running: the engine is hung.
    public static let hungSeconds = 180
    /// No answer for this long while an import or a job is running.
    public static let hungWithWorkSeconds = 600

    /// Jobs running in the engine, from the Activity poll (`ActivityStore`): the heartbeat's patience counts them (#6176).
    @MainActor public static var runningJobs = 0

    /// A paired Mac the app cannot restart anyway: after this many missed pings it only looks for another endpoint or
    /// says it is unreachable, so the wait stays short (about 15 s).
    public static let remoteFailures = 3

    /// How many missed pings in a row before the app acts on the engine: restarts a local one, or gives up on a remote one.
    public static func failuresBeforeRestart(workRunning: Bool, isLocal: Bool = true) -> Int {
        guard isLocal else { return remoteFailures }
        return (workRunning ? hungWithWorkSeconds : hungSeconds) / pingSeconds
    }

    /// The wait after restart `attempt` fails, before the next: doubling from 10 s, capped at 5 minutes.
    public static func backoffSeconds(afterAttempt attempt: Int) -> Int {
        min(10 << min(max(attempt - 1, 0), 5), 300)
    }

    /// Whether `failures` missed pings in a row call for action now.
    public static func shouldRestart(failures: Int, workRunning: Bool, isLocal: Bool = true) -> Bool {
        failures >= failuresBeforeRestart(workRunning: workRunning, isLocal: isLocal)
    }

    /// What the heartbeat does after a missed ping.
    public enum Decision: Equatable {
        /// Busy: say so, keep waiting.
        case wait
        /// The process is gone: restart now, there is nothing to wait for.
        case restartDead
        /// No answer for the whole window and no CPU or disk in it.
        case restartHung
        /// No answer for the whole window, but the process computed or wrote in it: busy, start a new window.
        case stillWorking
    }

    /// CPU or disk over a silent window that means the engine is working, not hung. An idle engine's threads use
    /// well under a second of CPU in 3 minutes. ponytail: fixed floors; learn them from runs if a busy engine trips them.
    public static let workingCPUSeconds = 2.0
    public static let workingDiskBytes: UInt64 = 1_000_000

    /// `windowStart` is the engine's usage at the first missed ping (or the last `.stillWorking`), `now` its usage
    /// now; nil when there is no local process to read (a paired Mac, an engine the app did not spawn).
    public static func decide(
        failures: Int, workRunning: Bool, isLocal: Bool = true,
        windowStart: EngineWorkSample?, now: EngineWorkSample?, processGone: Bool
    ) -> Decision {
        if isLocal, processGone { return .restartDead }
        guard shouldRestart(failures: failures, workRunning: workRunning, isLocal: isLocal) else { return .wait }
        if isLocal, let windowStart, let now,
           now.cpuSeconds - windowStart.cpuSeconds >= workingCPUSeconds
            || now.diskBytes &- windowStart.diskBytes >= workingDiskBytes {
            return .stillWorking
        }
        return .restartHung
    }

    /// The busy line Activity shows while pings are missed (`engine.restart-waits-for-the-work`); nil when answering.
    public static func busySentence(failures: Int) -> String? {
        guard failures > 0 else { return nil }
        return "Fichero Server is busy: no answer for \(failures * pingSeconds) s. It is not restarted while it works."
    }
}


/// The crash-loop guard (`data.recovery.crash-loop-is-seen`, #8043): an engine that dies more than `maxRestarts` times
/// within `window` seconds is stopped and its reason shown. Only unexpected exits are recorded; a restart the person, an
/// update or the menu asked for is `cleanRestart()`, which forgets the count. Pure, so the window is tested without an engine.
public struct EngineCrashLoopGuard: Equatable {
    /// More than this many crashes inside the window stops the restarts.
    public static let maxRestarts = 3
    public static let window: TimeInterval = 600

    private var crashes: [Date] = []

    public init() {}

    /// Records an unexpected exit; true while another automatic restart is still within budget.
    public mutating func recordCrash(now: Date = Date()) -> Bool {
        crashes = crashes.filter { now.timeIntervalSince($0) < Self.window }
        crashes.append(now)
        return crashes.count <= Self.maxRestarts
    }

    /// A restart that was asked for, not a crash: the count starts again.
    public mutating func cleanRestart() { crashes.removeAll() }
}
