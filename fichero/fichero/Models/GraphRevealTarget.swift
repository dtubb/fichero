import Foundation

/// Where "Show in Graph" goes. The graph is a Reader lens (`ReaderLens.graph`), so a window with a
/// reading pane shows it there; a window with none shows the library's Entities table, the only
/// entity view left without a reading pane.
enum GraphRevealTarget: Equatable {
    case readerGraph(leaf: UUID)
    case entitiesTable

    static func target(readingLeaves: [UUID]) -> GraphRevealTarget {
        guard let leaf = readingLeaves.first else { return .entitiesTable }
        return .readerGraph(leaf: leaf)
    }
}
