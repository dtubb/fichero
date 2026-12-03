import FicheroAPIClient
import SwiftUI

/// Font ▸: the library's transcription font family (#5438), Automatic or one of the bundled families, with a check on
/// the one in use. It is under Pane Options in the pane menu (owner 2026-11-28). Nothing where the environment holds
/// no font store.
struct TranscriptionFontMenu: View {
    @Environment(TranscriptionFontStore.self) private var fontStore: TranscriptionFontStore?
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?

    var body: some View {
        if let fontStore {
            Menu("Font") {
                Button("Automatic") { Task { await fontStore.choose(nil, steps: windowSteps) } }
                ForEach(BundledFonts.shared.familyNames, id: \.self) { name in
                    Button {
                        Task { await fontStore.choose(name, steps: windowSteps) }
                    } label: {
                        if fontStore.family == name { Label(name, systemImage: "checkmark") } else { Text(name) }
                    }
                }
            }
            .accessibilityIdentifier("transcriptionFontMenu")
        }
    }
}

#Preview("Font menu, in Pane Options") {
    Menu("Pane Options") { TranscriptionFontMenu() }
        .environment(TranscriptionFontStore(client: FicheroClient(libraryPath: nil)))
        .padding()
        .frame(width: 240)
}
