import Foundation

/// Whether ⌘D, ⌘C, ⌘X and ⌘V are the segments': only while the Preview or the Segments outline holds the focus, so every
/// other pane and every text field keeps its own.
enum SegmentClipboardRoute {
    static func holdsFocus(_ focusedPane: PaneFocus?) -> Bool { focusedPane == .preview || focusedPane == .segments }

    /// Duplicate, Copy and Cut need a selection.
    static func takesSelection(focusedPane: PaneFocus?, selectedSegments: Int) -> Bool {
        holdsFocus(focusedPane) && selectedSegments > 0
    }

    /// Paste needs copied segments on the pasteboard.
    static func takesPaste(focusedPane: PaneFocus?, hasClip: Bool) -> Bool { holdsFocus(focusedPane) && hasClip }
}
