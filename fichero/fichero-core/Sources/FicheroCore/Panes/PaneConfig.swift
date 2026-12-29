import CryptoKit
import Foundation

/// Per-pane PRESENTATION — the difference between "library" and "library showing claims as a
/// table", or "preview" and "preview with word boxes". This is what turns a workspace from a
/// show/hide preset into a real composition (spec §"v2 workspace design"). Stored as stable raw
/// strings (not the app enums) so the pure model stays decoupled and a saved workspace's JSON
/// survives an enum rename — the same lenient-string discipline `WindowLayoutSnapshot` uses; the
/// renderer maps them to `LibraryContentKind` / `LibraryLayout` / `PreviewLens` with a fallback.
/// All-nil = "follow the window default", so an unconfigured pane behaves exactly as before.
public struct PaneConfig: Codable, Sendable, Hashable {
    /// Library pane — what it browses: "documents" | "entities" | "claims" (`LibraryContentKind`).
    public var libraryContentKind: String?
    /// Library pane — how it lays out: a `LibraryLayout` rawValue ("icons"/"list"/"table"/…).
    public var libraryLayout: String?
    /// Preview pane — "preview" | "edit" (`PreviewLens`).
    public var previewLens: String?
    /// Preview pane — the word-box overlay layer. Applied to the pane's image canvas as its default
    /// (`PreviewLayerDefaults`); until 2026-09-27 it was stored and never read.
    public var previewWordBoxes: Bool?
    /// Preview pane — the IMAGE layer on or off (ruled 2026-09-27, Q2: display switches are layers
    /// with good defaults tied to the workspace; overlays without the image is a view wanted).
    public var previewImage: Bool?
    /// Preview pane — how a selected FOLDER is shown: a `PreviewFolderView` rawValue
    /// ("canvas"/"list"/"table"). nil = never chosen, so the pane opens the default (Table,
    /// `library.preview.folder-view-defaults`). Per pane, never per window or per folder.
    public var previewFolderView: String?
    /// Preferred FIXED extent (pt) along the parent split's axis — width in a horizontal split,
    /// height in a vertical one. Set on a film-strip pane (the narrow library-icons strip at the
    /// bottom of Transcribe/Compare, ~72pt) so it stays narrow while the content flexes (CD
    /// 2026-09-16). `nil` = follow the normal sizing (resizable column, or flex if it's the tail).
    /// A HARD pin — wins over `paneFraction` on the same leaf, and (in `WorkspaceSplitStack`)
    /// ignores any stored drag state (#4688).
    ///
    /// #4848: for a `.library` leaf, this names the VISIBLE ICON STRIP height only — NOT the
    /// whole pane's extent. `PaneSpec.childExtents` widens it by the pane's own chrome (its head
    /// bar + bottom mini-toolbar, via `PaneSpec.libraryStripExtent`) before handing it to
    /// `WorkspaceSplitStack`, so the strip's 72pt is headroom for icons, not for icons AND chrome
    /// squeezed into the same 72pt (the bug: no icons showed at all, because the chrome alone
    /// used about that much).
    public var paneExtent: Double?
    /// Preferred PROPORTIONAL extent — a share (0–1) of the parent split's own extent — for a
    /// content pane that should hold its proportion across a 13" laptop and a 32" display instead
    /// of a flat point value (#4688, CD 2026-09-17: "think through % ... for the various default
    /// workspaces"). Seeds a resizable column in `WorkspaceSplitStack`; a drag persists over it the
    /// same way an absolute default used to. Ignored when `paneExtent` is also set.
    public var paneFraction: Double?
    /// The share a SPLIT of this leaf holds in ITS parent, kept on the split's first leaf (`PaneNode.split`
    /// carries no sizing of its own): when a leaf that carried `paneExtent` / `paneFraction` is split, the
    /// preference moves here and both halves open as even peers (#5011, `panes.split.peers-open-even`).
    /// Read by `PaneSpec.childExtents` for a split child; absent in older saved workspaces.
    public var splitExtent: Double?
    public var splitFraction: Double?

    public init(
        libraryContentKind: String? = nil,
        libraryLayout: String? = nil,
        previewLens: String? = nil,
        previewWordBoxes: Bool? = nil,
        previewImage: Bool? = nil,
        previewFolderView: String? = nil,
        paneExtent: Double? = nil,
        paneFraction: Double? = nil,
        splitExtent: Double? = nil,
        splitFraction: Double? = nil
    ) {
        self.libraryContentKind = libraryContentKind
        self.libraryLayout = libraryLayout
        self.previewLens = previewLens
        self.previewWordBoxes = previewWordBoxes
        self.previewImage = previewImage
        self.previewFolderView = previewFolderView
        self.paneExtent = paneExtent
        self.paneFraction = paneFraction
        self.splitExtent = splitExtent
        self.splitFraction = splitFraction
    }

    /// Follow the window default on every axis (an unconfigured pane).
    public static let none = PaneConfig()

    /// Whether this pane overrides any presentation default.
    public var isConfigured: Bool {
        libraryContentKind != nil || libraryLayout != nil || previewLens != nil
            || previewWordBoxes != nil || previewImage != nil || previewFolderView != nil
            || paneExtent != nil || paneFraction != nil
            || splitExtent != nil || splitFraction != nil
    }
}

