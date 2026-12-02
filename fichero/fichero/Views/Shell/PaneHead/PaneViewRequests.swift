import Foundation

/// The pane menu's asks, held on the window until taken: a view for a pane (Pane ▸ <kind> ▸ <view>), by pane leaf, which
/// that pane shows through its own chooser; and the view for the pane a split is about to add (Split Right ▸ …).
struct PaneViewRequests: Equatable {
    var byLeaf: [UUID: String] = [:]
    var split: PaneSplitView?
}
