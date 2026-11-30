import SwiftUI

// MARK: - Inspector Button

/// Inspector show/hide command.
/// Reads/writes the focused window's inspector visibility via FocusedValues so
/// the toggle is per-window, not app-wide (#1451). Defaults to "Show" when no
/// window is focused (e.g. the command is evaluated with no key window).
struct InspectorButton: View {
    @FocusedValue(\.showInspector) var showInspector

    private var isVisible: Bool {
        showInspector?.wrappedValue ?? false
    }

    var body: some View {
        Toggle(isOn: Binding(get: { isVisible }, set: { showInspector?.wrappedValue = $0 })) {
            Label("Inspector", systemImage: "sidebar.right")
        }
        .keyboardShortcut("i", modifiers: [.command, .control])
        .help("Show Inspector (⌃⌘I)")
        .disabled(showInspector == nil)
    }
}

// MARK: - Pane Visibility Section

/// View-menu items that mirror the reading-surface pane toggles already present
/// as toolbar buttons (#1215). Each reads the focused window's pane-visibility
/// binding via FocusedValues so the command is per-window (same rationale as
/// `InspectorButton`) and stays in sync with the toolbar. A binding is only
/// published while its window is focused, so each item disables when no
/// reading-capable window is key.
struct PaneVisibilitySection: View {
    @FocusedValue(\.showDocumentGrid) private var showDocumentGrid
    @FocusedValue(\.showDocumentCanvas) private var showDocumentCanvas
    @FocusedValue(\.showReadingPane) private var showReadingPane

    var body: some View {
        Section("Panes") {
            PaneToggleButton(
                binding: showDocumentGrid,
                title: PaneMenuEntry.items.title,
                icon: PaneMenuEntry.items.systemImage,
                shortcut: KeyboardShortcut("g", modifiers: [.command, .shift])
            )
            PaneToggleButton(
                binding: showDocumentCanvas,
                title: PaneMenuEntry.source.title,
                icon: PaneMenuEntry.source.systemImage,
                shortcut: nil
            )
            PaneToggleButton(
                binding: showReadingPane,
                title: PaneMenuEntry.reader.title,
                icon: PaneMenuEntry.reader.systemImage,
                shortcut: nil
            )
            ShowMiniToolbarToggle()
            ShowWithdrawnReadingsToggle()
            FocusOnPaneButton()
        }
    }
}

/// View › Focus on Pane (⌃⌘R, `panes.focus.any-pane-fills-the-screen`): the focused window's one Focus verb, published by
/// `ContentView` (`FocusMode.step` decides: the page reader on a Preview page, else the pane alone, or leave).
struct FocusOnPaneButton: View {
    @FocusedValue(\.focusOnPane) private var focusOnPane

    var body: some View {
        Button {
            focusOnPane?.run()
        } label: {
            Label(focusOnPane?.target == "leave" ? "Leave Focus" : "Focus on Pane", systemImage: "viewfinder")
        }
        .keyboardShortcut("r", modifiers: [.command, .control])
        .disabled(focusOnPane?.isEnabled != true)
    }
}

struct FocusOnPaneKey: FocusedValueKey {
    typealias Value = FocusedLibraryAction
}

extension FocusedValues {
    var focusOnPane: FocusOnPaneKey.Value? {
        get { self[FocusOnPaneKey.self] }
        set { self[FocusOnPaneKey.self] = newValue }
    }
}

/// Reusable Show/Hide pane command. Mirrors `InspectorButton`: toggles the
/// focused window's binding and disables when no window publishes it.
struct PaneToggleButton: View {
    let binding: Binding<Bool>?
    /// The pane's name; the check says whether it shows (#6730).
    let title: String
    let icon: String
    let shortcut: KeyboardShortcut?

    private var isVisible: Bool {
        binding?.wrappedValue ?? false
    }

    var body: some View {
        Toggle(isOn: Binding(get: { isVisible }, set: { binding?.wrappedValue = $0 })) {
            Label(title, systemImage: icon)
        }
        .keyboardShortcut(shortcut)
        .disabled(binding == nil)
    }
}

// MARK: - Workspaces (Daniel, 2026-08-29)

/// View ▸ Workspaces: renders the ONE shared `WorkspacesMenuBody` (#4968) — the same items,
/// wording, order, shortcuts and enabled state as the toolbar's Workspaces menu. This wrapper's
/// only job is fetching the focused window's own verb bundle: a Commands scene has no other way
/// to reach the key window (same mechanism `InspectorButton` uses). Items disable when no window
/// publishes the verbs rather than silently doing nothing.
struct WorkspaceCommandsSection: View {
    @FocusedValue(\.windowLayoutCommands) private var commands

    /// ⌘⌥N for the v2 workspace at slot N (1–5), else nil. The pure position lives on
    /// `BuiltInWorkspaceLayout.defaultSlot`; the SwiftUI shortcut is minted here. ⌘⌥7–9 stay free
    /// for user workspaces (spec §"v2 workspace design", the slot→workspace map). Kept HERE
    /// rather than on the shared `WorkspacesMenuBody` (#4968) because `MenuShortcutUniquenessTests`
    /// calls it by this name; `WorkspacesMenuBody` reuses it rather than re-minting it.
    /// #4902: `nonisolated` is load-bearing — MenuShortcutUniquenessTests is a
    /// non-@MainActor Swift Testing suite calling this directly; pure over its
    /// own parameter, no actor-isolated state read.
    nonisolated static func shortcut(for layout: BuiltInWorkspaceLayout) -> KeyboardShortcut? {
        let number = layout.defaultSlot
        guard (1...9).contains(number) else { return nil }
        return KeyboardShortcut(KeyEquivalent(Character(String(number))), modifiers: [.command, .option])
    }

    var body: some View {
        // No inner title: the parent flyout is "View ▸ Workspaces ▸", so a
        // "Workspaces" header here would read as "Workspaces ▸ Workspaces".
        WorkspacesMenuBody(commands: commands)
    }
}

// MARK: - Selection-driven Layout

// Opt-in toggle for selection-driven layout changes. OFF by default so the
// visible pane set is stable — selecting a folder vs a PDF shows the same
// panes. ON restores the legacy behaviour where a folder collapses the
// preview pane. App-wide @AppStorage; the toggle now lives in Settings ▸
// General (#4121) — SelectionDrivenLayoutToggle deleted with the move.

// MARK: - Show Mini Toolbar (#2460)

/// App-wide toggle for reader mini-toolbars. Toggle in a CommandMenu renders as
/// a checkmark item that stays in sync with @AppStorage changes from any window
/// (same rationale as ShowRulerButton). Key must match MiniToolbar.toolbarVisibilityKey.
struct ShowMiniToolbarToggle: View {
    @AppStorage(
        wrappedValue: MiniToolbarPreferences.toolbarVisibilityDefault,
        MiniToolbarPreferences.toolbarVisibilityKey
    )
    private var showMiniToolbar: Bool

    var body: some View {
        Toggle(isOn: $showMiniToolbar) {
            Label("Show Mini Toolbar", systemImage: "rectangle.topthird.inset.filled")
        }
    }
}

// MARK: - Show Withdrawn Readings

/// The Reader's versions tree also lists the readings that were withdrawn, struck through (`ReaderLinesView`); and the
/// Reader's tint of each word by its calibrated band, with its legend (`hands.calib.four-bands-in-the-reader`).
struct ShowWithdrawnReadingsToggle: View {
    @AppStorage("reader.showWithdrawnReadings") private var shows = false
    @AppStorage("reader.showConfidenceBands") private var showsBands = true

    var body: some View {
        Toggle(isOn: $shows) {
            Label("Show Withdrawn Readings", systemImage: "strikethrough")
        }
        Toggle(isOn: $showsBands) {
            Label("Show Word Confidence", systemImage: "highlighter")
        }
    }
}

// MARK: - Go Up

// Walks one level up the folder hierarchy via the focused window's
// navigateToParent action. Lets users ascend when the sidebar is hidden,
// since there's no other way to climb back out of a folder. (#786)
//
// No keyboard shortcut: ⌘` used to be bound here, but ⌘` is the SYSTEM
// shortcut for cycling windows of the frontmost app, and binding it here
// silently stole that (a maintainer-reported regression). The menu item
// itself is the way in now.
struct NavigateToParentButton: View {
    @FocusedValue(\.navigateToParentAction) private var action

    var body: some View {
        Button {
            action?.run()
        } label: {
            Label("Go Up", systemImage: "arrow.up.to.line.compact")
        }
        .disabled(action == nil)
    }
}

/// Go menu (#4121, HIG: Finder's Go/View split): pure navigation commands —
/// Back/Forward (per-window AppNavigation history, #3581) and Go Up —
/// out of the overfull View menu. Composed as ONE Commands element (the app
/// CommandsBuilder is at its arity cap, #3347); the empty `.sidebar`
/// replacement keeps the system sidebar items suppressed as before.
struct GoMenuCommands: Commands {
    @Environment(\.openWindow) private var openWindow

    var body: some Commands {
        CommandGroup(replacing: .sidebar) {}
        CommandMenu("Go") {
            NavigateBackButton()
            NavigateForwardButton()
            Divider()
            NavigateToParentButton()
        }
        // Help-menu manual link (Daniel, 2026-09-03: "add to help menu link
        // to user manual"). It rides in this composed element because the app
        // CommandsBuilder is at its arity cap (#3347) — a standalone
        // `CommandGroup(after: .help)` in FicheroApp would be the 11th entry.
        CommandGroup(after: .help) {
            Link("Fichero User Manual", destination: URL(string: "https://tubb.ca/apps/fichero/")!)
            // Reference windows moved out of the app menu (Daniel, 2026-10-11): which readers cover which scripts,
            // and the build's feature tiers. Non-release builds only; the tier is a launch constant.
            if FeatureManager.shared.shouldShowTierChrome {
                Divider()
                Button("Language Coverage…") { openWindow(id: "loove-coverage") }
                Button("Feature Tiers…") { openWindow(id: "feature-tier-legend") }
            }
            // Help › Save Logs for Support… (#5656): dev tier only. The tier is
            // a launch constant, so reading it here needs no observation.
            #if os(macOS)
            Divider()
            // Help › Send Logs to the Maintainer… is a release feature: every tier (it asks first).
            SendLogsToMaintainerButton()
            if SupportLogs.isOffered(for: FeatureManager.shared.activeBuildTier) {
                SaveLogsForSupportButton()
            }
            #endif
        }
    }
}

/// Format menu = the system text-formatting commands + Show Ruler (#4121:
/// the ruler is text-formatting chrome, not view state). Composed as ONE
/// Commands element so FicheroApp's CommandsBuilder stays under its arity cap.
struct FormatMenuCommands: Commands {
    var body: some Commands {
        TextFormattingCommands()
        CommandGroup(after: .textFormatting) {
            Divider()
            ShowRulerButton()
        }
    }
}

struct ShowRulerButton: View {
    @AppStorage("editor.rulersVisible") private var rulersVisible: Bool = true

    private var binding: Binding<Bool> {
        Binding(
            get: { rulersVisible },
            set: { newValue in
                rulersVisible = newValue
                #if canImport(AppKit)
                NSApp.sendAction(#selector(NSTextView.toggleRuler(_:)), to: nil, from: nil)
                #endif
            }
        )
    }

    var body: some View {
        Toggle(isOn: binding) {
            Label("Show Ruler", systemImage: "ruler")
        }
    }
}

/// Triggers the focused text view's inline find bar. Targets the first
/// responder via `performFindPanelAction(_:)`, which SwiftUI's `TextEditor`
/// (AppKit-backed on macOS) handles — no app-wide search. (#2453: the editor
/// is now SwiftUI `TextEditor`, not a custom NSTextView representable.)
struct ShowFindBarButton: View {
    var body: some View {
        #if canImport(AppKit)
        Button {
            let item = NSMenuItem()
            item.tag = Int(NSFindPanelAction.showFindPanel.rawValue)
            NSApp.sendAction(
                #selector(NSTextView.performFindPanelAction(_:)),
                to: nil,
                from: item
            )
        } label: {
            Label("Find in Page", systemImage: "magnifyingglass")
        }
        .keyboardShortcut("f", modifiers: [.command, .option])
        #else
        Button {
        } label: {
            Label("Find in Page", systemImage: "magnifyingglass")
        }
        .keyboardShortcut("f", modifiers: [.command, .option])
        .disabled(true)
        #endif
    }
}

// MARK: - Capability bar

/// View ▸ Show/Hide Workflow Bar (2026-08-28) — the Preview convention, where
/// a bar of verbs is opt-in chrome you switch on per window.
///
/// Reads the focused window's binding so it toggles only that window, the same
/// mechanism as Show/Hide Inspector. Disabled when no window publishes one,
/// rather than silently doing nothing.
struct ShowWorkflowBarButton: View {
    @FocusedValue(\.showWorkflowBar) private var showWorkflowBar

    var body: some View {
        Button {
            showWorkflowBar?.wrappedValue.toggle()
        } label: {
            Label(
                showWorkflowBar?.wrappedValue == true
                    ? "Hide Workflow Bar"
                    : "Show Workflow Bar",
                systemImage: "square.grid.2x2"
            )
        }
        .keyboardShortcut("w", modifiers: [.command, .option, .shift])
        .disabled(showWorkflowBar == nil)
    }
}

/// View ▸ Workflow Bar Labels — the names under the glyphs are optional
/// (Daniel, 2026-08-28): on while the vocabulary is unfamiliar, off for a
/// dense icon rail once it is not.
struct ShowWorkflowBarLabelsButton: View {
    @FocusedValue(\.showWorkflowBarLabels) private var showLabels
    @FocusedValue(\.showWorkflowBar) private var showBar

    var body: some View {
        Button {
            showLabels?.wrappedValue.toggle()
        } label: {
            Label(
                showLabels?.wrappedValue == true
                    ? "Hide Workflow Bar Labels"
                    : "Show Workflow Bar Labels",
                systemImage: "textformat.size.smaller"
            )
        }
        // Meaningless while the bar is hidden — disabled rather than silently
        // toggling something the user cannot see.
        .disabled(showLabels == nil || showBar?.wrappedValue != true)
    }
}
