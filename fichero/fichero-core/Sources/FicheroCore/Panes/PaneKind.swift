import CryptoKit
import Foundation

/// What a pane shows. (Mirrors the current `PaneSpec.Kind`; kept as its own pure
/// type so the model has no view dependency.)
public enum PaneKind: String, Codable, CaseIterable, Sendable, Hashable {
    case library
    case preview
    case reading
    case inspector
    case chat
    /// The Segments pane (#4942): a page's segments as a list beside the Preview.
    case segments
    /// The Activity pane (#6441, `activity.pane.is-a-pane-kind`): the one table of runs and jobs; its scope's
    /// `libraryId` says whose work it shows (nil: every open project).
    case activity
    /// The Activity graphs as a pane of their own (`activity.window.views-are-panes`, `activity.graphs.own-pane`,
    /// decisions 40-41): the history graphs a main window can show beside its other panes.
    case activityGraphs
    /// The Models and Providers window as a pane (`models.window.is-activitys-shape`, #6588).
    case models
}

