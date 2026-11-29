import Foundation

/// One answer to "read which reading": sent as `input_reading` (nil sends nothing, which the engine reads as current).
struct RunInputReadingChoice: Equatable, Identifiable {
    let value: String?
    let title: String
    var id: String { value ?? "current" }

    /// A level the engine knows, with how many of the selection have it when that is known.
    struct Level: Equatable {
        let id: String
        let title: String
        var have: Int?
        var total: Int?
    }

    /// Current first, then each level; a level with counts says "N of M" so a choice that leaves segments out says so.
    static func list(levels: [Level]) -> [RunInputReadingChoice] {
        [.init(value: nil, title: "Current reading")] + levels.map {
            if let have = $0.have, let total = $0.total {
                .init(value: $0.id, title: "\($0.title) (\(have) of \(total))")
            } else {
                .init(value: $0.id, title: $0.title)
            }
        }
    }
}
