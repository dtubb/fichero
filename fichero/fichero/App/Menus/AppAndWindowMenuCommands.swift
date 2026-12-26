import SwiftUI

/// The app menu items and the Window-menu singleton items the main scene adds, as one `Commands` element so the scene's
/// `body` stays small (#8515). Moved from `FicheroApp.body`'s `.commands` block unchanged.
struct AppAndWindowMenuCommands: Commands {
    let libraryManager: LibraryManager
    let appState: AppState
    @Environment(\.openWindow) private var openWindow

    @CommandsBuilder
    var body: some Commands {
        #if os(macOS)
        // Replace the default About item with one that opens the custom
        // About window (#2557).
        // The app menu in Apple's order (Daniel, 2026-10-11, reviewed against iTerm): About and Check for Updates,
        // then Settings… with Set Up Fichero… beside it, Services and Hide, the one-time installers above Quit.
        // Reference windows (Language Coverage, Feature Tiers) live in Help (ViewMenuPaneSections).
        CommandGroup(replacing: .appInfo) {
            AboutWindowMenuButton()
            // Sparkle auto-update is the DMG/Developer-ID channel only. The Mac App Store forbids Sparkle's
            // helpers and does its own updates, so the MAS build (APP_STORE, no Sparkle) hides this (#3340).
            #if !APP_STORE
            Button("Check for Updates…") {
                SparkleUpdater.shared.checkForUpdates()
            }
            #endif
        }
        #endif
        CommandGroup(after: .appSettings) {
            // The app's welcome, again: beside Settings, as File › Set Up New Project… is for a project.
            SetUpFicheroButton(libraryManager: libraryManager)
        }
        CommandGroup(before: .appTermination) {
            #if os(macOS)
            // The BBEdit pattern (Daniel, 2026-08-27): install the fichero CLI and MCP launchers from the app.
            // At the bottom, as iTerm keeps its installers: done once, out of the way.
            Button("Install Command-Line & MCP Tools…") {
                openWindow(id: "install-tools")
            }
            #endif
            // Log out of the multi-user session (#2021/#2022). Only shown when a session is active; clears the
            // Keychain token and drops back to the login gate.
            LogOutMenuButton(appState: appState)
            Divider()
        }

        // The Models & Providers window has no commands of its own (a fourth `.newItem` replacement looped scenesDidChange).
        // Its item sits in the singleton-windows section, directly under Activity's automatic item, with its own chord.
        CommandGroup(after: .singleWindowList) {
            ModelsWindowMenuButton()
            RecipesWindowMenuButton()
        }
    }
}
