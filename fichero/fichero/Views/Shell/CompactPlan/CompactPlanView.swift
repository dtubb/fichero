import Foundation

/// The five views of a research folder's Plan, in the order a swipe moves
/// through them on the iPhone (`research.ios.drill-then-swipe`).
enum CompactPlanView: CaseIterable, Equatable {
    case leads, searches, sources, staged, changes
}
