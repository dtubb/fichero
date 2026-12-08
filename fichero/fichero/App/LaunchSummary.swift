import Foundation

/// One launch's steps against their starting budgets (#7262), release build, warm disk, three projects.
struct LaunchSummary {
    struct Step {
        let name: String
        let milestone: String
        let budgetMs: Double
    }

    struct Row {
        let text: String
        let duration: Double
    }

    /// Each step is the time from the milestone before it in this list; a milestone logged earlier than the one before
    /// it shows as a negative step.
    nonisolated static let steps = [
        Step(name: "first frame", milestone: "ContentView first-frame — main content visible", budgetMs: 1500),
        Step(name: "engine spawned", milestone: "engine spawn returned", budgetMs: 500),
        Step(name: "first health", milestone: "engine bound (health + identity answered)", budgetMs: 2000),
        Step(name: "ready", milestone: "markReady", budgetMs: 1000)
    ]
    /// Measured from `markReady`, not from the step before.
    nonisolated static let afterReady = [
        Step(name: "front project", milestone: "front library ready", budgetMs: 1500),
        Step(name: "all projects", milestone: "all libraries ready", budgetMs: 3000)
    ]
    nonisolated static let lastMilestone = "all libraries ready"

    private var times: [String: Double] = [:]

    /// The summary line when `name` completes the launch; nil before that and on a later repeat of a milestone.
    nonisolated mutating func record(_ name: String, atMs elapsed: Double) -> String? {
        guard times[name] == nil else { return nil }
        times[name] = elapsed
        return name == Self.lastMilestone ? line() : nil
    }

    /// `launch summary: <step> <ms>/<budget> ms [OVER], …`, slowest step first; a step not logged reads `not logged`.
    nonisolated func line() -> String {
        var rows: [Row] = []
        var previous = 0.0
        for step in Self.steps {
            guard let end = times[step.milestone] else {
                rows.append(Self.missing(step))
                continue
            }
            rows.append(Self.row(step, end - previous))
            previous = end
        }
        let ready = times["markReady"]
        for step in Self.afterReady {
            guard let end = times[step.milestone], let ready else {
                rows.append(Self.missing(step))
                continue
            }
            rows.append(Self.row(step, end - ready))
        }
        return "launch summary: " + rows.sorted { $0.duration > $1.duration }.map(\.text).joined(separator: ", ")
    }

    nonisolated private static func missing(_ step: Step) -> Row {
        Row(text: "\(step.name) not logged/\(Int(step.budgetMs)) ms OVER", duration: .infinity)
    }

    nonisolated private static func row(_ step: Step, _ duration: Double) -> Row {
        let over = duration > step.budgetMs ? " OVER" : ""
        return Row(text: "\(step.name) \(Int(duration.rounded()))/\(Int(step.budgetMs)) ms\(over)", duration: duration)
    }
}
