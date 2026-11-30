import Foundation

/// One answer to "read which reading": sent as `input_reading` (nil sends nothing, which the engine reads as current).
struct RunInputReadingChoice: Equatable, Identifiable {
    let value: String?
    let title: String
    var id: String { value ?? "current" }

    /// A level the engine knows.
    struct Level: Equatable {
        let id: String
        let title: String
    }

    /// Current first, then each level.
    static func list(levels: [Level]) -> [RunInputReadingChoice] {
        [.init(value: nil,
               title: String(localized: "Current reading", comment: "Run sheet: read each segment's current reading"))]
            + levels.map { .init(value: $0.id, title: $0.title) }
    }
}
