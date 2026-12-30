/// Where a pane's layer switch starts (#8333, `layers.toggle.image-remembered-on-the-source`): a pane's own
/// choice always stands; a pane that never chose takes its workspace's value, else what it shows.
enum PaneLayerChoice {
    static func start(hasChoice: Bool, current: Bool, workspace: Bool?) -> Bool {
        hasChoice ? current : (workspace ?? current)
    }
}
