import Foundation

extension ModelsWindowModel {
    /// What the table shows of an item's rows (`models.window.work-is-a-filter`): all, what is running now, or what failed
    /// today, each with its one sentence when nothing is.
    enum WorkFilter: String, CaseIterable, Sendable {
        case all, runningNow, failedToday

        var title: String {
            switch self {
            case .all: "All"
            case .runningNow: "Running Now"
            case .failedToday: "Failed Today"
            }
        }

        var emptyWords: String? {
            switch self {
            case .all: nil
            case .runningNow: "Nothing is running."
            case .failedToday: "Nothing failed today."
            }
        }

        func rows(_ rows: [ActivityModelEntry]) -> [ActivityModelEntry] {
            switch self {
            case .all: rows
            case .runningNow: ModelsWindowModel.rows(.runningNow, in: rows)
            case .failedToday: ModelsWindowModel.rows(.failedToday, in: rows)
            }
        }
    }
}
