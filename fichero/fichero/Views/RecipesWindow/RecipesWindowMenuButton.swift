#if os(macOS)
import SwiftUI

/// Window › Recipes: a button in the singleton-windows section beside Models & Providers.
struct RecipesWindowMenuButton: View {
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Button(RecipesWindowModel.windowTitle) { openWindow(id: RecipesWindowModel.windowID) }
            .keyboardShortcut("8", modifiers: [.option, .command])
    }
}

#Preview("The Window menu's Recipes button") {
    RecipesWindowMenuButton()
}
#endif
