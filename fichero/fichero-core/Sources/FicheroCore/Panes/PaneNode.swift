import CryptoKit
import Foundation

/// A node in a window's pane composition: either a LEAF (one kind+scope) or a
/// SPLIT of child nodes along an axis. `indirect` because a split holds nodes.
/// Nesting is what expresses ASYMMETRIC layouts, e.g. "2 over 1":
///   .split(.vertical, [.split(.horizontal, [a, b]), c])
public indirect enum PaneNode: Codable, Sendable, Hashable, Identifiable {
    case leaf(id: UUID, kind: PaneKind, scope: PaneScope, config: PaneConfig)
    case split(id: UUID, axis: SplitAxis, children: [PaneNode])

    public var id: UUID {
        switch self {
        case let .leaf(id, _, _, _): return id
        case let .split(id, _, _): return id
        }
    }

    /// A fresh leaf pane of `kind`, following the current selection, with no presentation
    /// override (`config` all-nil) unless one is given.
    public static func leaf(_ kind: PaneKind, scope: PaneScope = .current, config: PaneConfig = .none) -> PaneNode {
        .leaf(id: UUID(), kind: kind, scope: scope, config: config)
    }

    /// A split of `children` along `axis`.
    public static func split(_ axis: SplitAxis, _ children: [PaneNode]) -> PaneNode {
        .split(id: UUID(), axis: axis, children: children)
    }

    /// A leaf whose id is DETERMINISTIC, derived from `name` (SF6 review finding) — for BUILT-IN
    /// workspace definitions ONLY. `BuiltInWorkspaceLayout.panes` used the plain `.leaf(_:)` above,
    /// which mints a FRESH random id on every single access; `WorkspaceSplitStack`/`PaneSpec` key
    /// their per-instance storage (a dragged divider's width, a pane's own split state) off a
    /// leaf's id, so re-deriving the SAME built-in composition (navigating Read → Browse → Read,
    /// or simply relaunching) silently lost every drag and orphaned two `@SceneStorage` keys per
    /// apply. Give `name` a value unique within one `BuiltInWorkspaceLayout` case (e.g.
    /// `"\(rawValue).library"`) — the SAME name always yields the SAME id, in this process or the
    /// next; a DIFFERENT name (a different pane, a different built-in) yields a different one.
    /// Runtime mutations (`toggling`, `splittingLeaf`'s duplicate, `settingVisible`'s appended
    /// leaf) must keep using the plain `.leaf(_:)` above — a stable id there would make two
    /// toggled-on panes of the same kind collide instead of coexisting.
    public static func stableLeaf(
        _ kind: PaneKind, named name: String, scope: PaneScope = .current, config: PaneConfig = .none
    ) -> PaneNode {
        .leaf(id: UUID(stableName: name), kind: kind, scope: scope, config: config)
    }

    /// The `stableLeaf` twin for a split node — see `stableLeaf` for why and when.
    public static func stableSplit(_ axis: SplitAxis, named name: String, _ children: [PaneNode]) -> PaneNode {
        .split(id: UUID(stableName: name), axis: axis, children: children)
    }

    /// Every kind this node (recursively) contains.
    public var kinds: Set<PaneKind> {
        switch self {
        case let .leaf(_, kind, _, _): return [kind]
        case let .split(_, _, children): return children.reduce(into: []) { $0.formUnion($1.kinds) }
        }
    }

    /// The leaf count (how many rendered panes this node flattens to).
    public var leafCount: Int {
        switch self {
        case .leaf: return 1
        case let .split(_, _, children): return children.reduce(0) { $0 + $1.leafCount }
        }
    }

    /// This node with the leaf `id` removed, or nil if it empties (spec panes.close.this-pane-only).
    /// A split left with ONE child collapses to that child (no orphan split); one that empties
    /// returns nil. Every OTHER pane keeps its identity — the fix for "closing a pane closes the
    /// whole row": removing one leaf leaves its siblings untouched.
    public func removingLeaf(_ target: UUID) -> PaneNode? {
        switch self {
        case let .leaf(id, _, _, _):
            return id == target ? nil : self
        case let .split(id, axis, children):
            let kept = children.compactMap { $0.removingLeaf(target) }
            if kept.isEmpty { return nil }
            if kept.count == 1 { return kept[0] }
            return .split(id: id, axis: axis, children: kept)
        }
    }

    /// The leaf with `id` anywhere under this node, or nil.
    public func leafNode(withID id: UUID) -> PaneNode? {
        switch self {
        case let .leaf(leafID, _, _, _): return leafID == id ? self : nil
        case let .split(_, _, children): return children.lazy.compactMap { $0.leafNode(withID: id) }.first
        }
    }

    /// The first leaf in reading order (this node itself when it is one).
    public var firstLeaf: PaneNode? {
        switch self {
        case .leaf: return self
        case let .split(_, _, children): return children.first?.firstLeaf
        }
    }

    /// This node with the leaf `id` replaced by a split of [that leaf, a fresh duplicate] along
    /// `axis` (spec panes.split.focused-only). Every OTHER pane is untouched — the fix for
    /// "splitting one pane splits them all". A no-op if `id` isn't a leaf in this node.
    /// `adding` another kind makes the second half a fresh pane of that kind, on the same scope with no config of its
    /// own (the pane menu's Split Right ▸ / Split Below ▸, `panes.head.one-menu-button`); nil or the leaf's own kind
    /// duplicates it.
    public func splittingLeaf(_ target: UUID, axis: SplitAxis, adding newKind: PaneKind? = nil) -> PaneNode {
        switch self {
        case let .leaf(id, kind, scope, config):
            guard id == target else { return self }
            // The split takes the leaf's PLACE, size included: its share in the parent moves to the first
            // half's `split*` fields, and both halves open as even peers with no sizing of their own (a
            // copied preference left the split with nothing to flex, and a width share reused as a height
            // share is the wrong axis; #5011).
            var first = config
            first.splitExtent = config.paneExtent ?? config.splitExtent
            first.splitFraction = config.paneFraction ?? config.splitFraction
            first.paneExtent = nil
            first.paneFraction = nil
            var second = config
            second.paneExtent = nil
            second.paneFraction = nil
            second.splitExtent = nil
            second.splitFraction = nil
            let added: PaneNode = if let newKind, newKind != kind {
                .leaf(newKind, scope: scope)
            } else {
                .leaf(kind, scope: scope, config: second)  // the duplicate gets a fresh id
            }
            return .split(axis, [.leaf(id: id, kind: kind, scope: scope, config: first), added])
        case let .split(id, axis: splitAxis, children):
            return .split(id: id, axis: splitAxis, children: children.map {
                $0.splittingLeaf(target, axis: axis, adding: newKind)
            })
        }
    }

    /// This node with the leaf `id`'s KIND changed to `newKind`, preserving its id, scope and config
    /// (spec panes.head.kind-switch — the head's far-left kind menu). Every other pane is untouched.
    public func changingKind(_ target: UUID, to newKind: PaneKind) -> PaneNode {
        switch self {
        case let .leaf(id, _, scope, config):
            return id == target ? .leaf(id: id, kind: newKind, scope: scope, config: config) : self
        case let .split(id, axis, children):
            return .split(id: id, axis: axis, children: children.map { $0.changingKind(target, to: newKind) })
        }
    }

    /// This node with the leaf `id`'s `config.libraryContentKind` changed to `newContentKind`,
    /// preserving everything else (#4884: the pane-head content-kind chip — Documents/Claims/
    /// Entities — writes here, not `LibraryView`'s local `@State`, so the choice is a real,
    /// SAVED per-pane setting rather than a session-only picker). `nil` clears the pane's
    /// explicit choice (goes back to following the window). Every other pane is untouched — the
    /// same "one leaf only" contract `changingKind` above already gives pane-KIND switches.
    public func changingContentKind(_ target: UUID, to newContentKind: String?) -> PaneNode {
        switch self {
        case let .leaf(id, kind, scope, config):
            guard id == target else { return self }
            var updated = config
            updated.libraryContentKind = newContentKind
            return .leaf(id: id, kind: kind, scope: scope, config: updated)
        case let .split(id, axis, children):
            return .split(id: id, axis: axis, children: children.map { $0.changingContentKind(target, to: newContentKind) })
        }
    }

    /// This node with the leaf `id`'s `config.libraryLayout` changed to `newLayout`, preserving
    /// everything else — the LAYOUT sibling of `changingContentKind` above (#4965, source-model
    /// panes recon slice E, 2026-09-20: the View menu's Icon/List/Table commands write HERE, to
    /// the focused pane's own field, not a window-wide setting). Exact same shape as
    /// `changingContentKind`: `nil` clears the pane's explicit choice (back to following the
    /// window/workspace default); every other pane is untouched.
    public func changingLibraryLayout(_ target: UUID, to newLayout: String?) -> PaneNode {
        switch self {
        case let .leaf(id, kind, scope, config):
            guard id == target else { return self }
            var updated = config
            updated.libraryLayout = newLayout
            return .leaf(id: id, kind: kind, scope: scope, config: updated)
        case let .split(id, axis, children):
            return .split(id: id, axis: axis, children: children.map { $0.changingLibraryLayout(target, to: newLayout) })
        }
    }

    /// This node with the leaf `id`'s `config.previewFolderView` changed to `newView` — the Preview
    /// head's "Show folder as" menu writes HERE, to this pane only (`library.preview.folder-view-
    /// persists-per-pane`). `nil` clears the choice (back to the default). Same one-leaf contract as
    /// `changingLibraryLayout`.
    public func changingPreviewFolderView(_ target: UUID, to newView: String?) -> PaneNode {
        switch self {
        case let .leaf(id, kind, scope, config):
            guard id == target else { return self }
            var updated = config
            updated.previewFolderView = newView
            return .leaf(id: id, kind: kind, scope: scope, config: updated)
        case let .split(id, axis, children):
            return .split(id: id, axis: axis, children: children.map { $0.changingPreviewFolderView(target, to: newView) })
        }
    }
}

/// A window's centre composition: an ordered list of top-level pane nodes
/// (the "columns"), each of which may itself be split. Codable → a saved workspace
/// is exactly a `PaneList`.
