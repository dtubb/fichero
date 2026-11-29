import Foundation

/// Split Right ▸ Reader ▸ Lines: the view the pane a split is about to add should show (owner 2026-11-28).
struct PaneSplitView: Equatable {
    let kind: PaneSpec.Kind
    let view: String
}
