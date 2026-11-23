import SwiftUI

/// The chat surface's top-level tabs on the shared chrome (#3532 phase 1):
/// Conversation (messages), Sources (scoped documents), Knowledge (entities /
/// claims surfaced from the conversation). Compare + research/agent folds are
/// later slices. `chat = agent = workspace` (#3540).
enum ChatSurfaceTab: String, CaseIterable, Identifiable, SurfaceTab {
    case conversation
    case sources
    case plan
    case knowledge
    case compare

    var id: String { rawValue }
    var title: String {
        switch self {
        case .conversation: return "Conversation"
        case .sources: return "Sources"
        case .plan: return "Plan"
        case .knowledge: return "Knowledge"
        case .compare: return "Compare"
        }
    }
    var icon: String {
        switch self {
        case .conversation: return "bubble.left.and.bubble.right"
        case .sources: return "doc.on.doc"
        case .plan: return "checklist"
        case .knowledge: return "point.3.connected.trianglepath.dotted"
        case .compare: return "rectangle.split.2x1"
        }
    }
    var help: String {
        switch self {
        case .conversation: return "Conversation — the chat messages"
        case .sources: return "Sources — documents scoped into this conversation"
        case .plan: return "Plan — the workspace's tasks, checklists, sources and notes"
        case .knowledge: return "Knowledge — entities and claims surfaced from this conversation"
        case .compare: return "Compare — run the same prompt across multiple agents/models side by side"
        }
    }
}
