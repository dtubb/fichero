import Foundation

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
