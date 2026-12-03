import SwiftUI

struct ChatModelPicker: View, Equatable {
    let providers: [LLMProvider]
    @Binding var selectedProvider: String
    @Binding var selectedModel: String

    /// Popover open state. Not part of the value's identity, so it stays out of
    /// the Equatable comparison below — SwiftUI still skips the body unless the
    /// selection or provider list changed (the perf note above the struct).
    @State private var isPresented = false
    #if os(macOS)
    // SwiftUI's own settings action — no AppKit bridge, so this file stays
    // inside the cross-platform rule (check_appkit_imports). The "AI Settings…"
    // footer matches the island's picker (ModelChipToolbarItem.modelPicker).
    @Environment(\.openSettings) private var openSettings
    #endif

    nonisolated static func == (lhs: Self, rhs: Self) -> Bool {
        // Equatable's requirement is nonisolated, but the compared properties
        // are main-actor (View members). SwiftUI diffs on the main actor, so
        // assume it rather than weakening the properties' isolation.
        MainActor.assumeIsolated {
            lhs.selectedProvider == rhs.selectedProvider
                && lhs.selectedModel == rhs.selectedModel
                && lhs.providers == rhs.providers
        }
    }

    /// The pickable list, from the ONE shared builder every model surface reads
    /// (spec RATIFIED 2026-09-15), so chat cannot drift its own list or labels.
    /// The chat toolbar has no Settings-tier defaults on hand (they are not
    /// passed in), so `tierDefaults` is empty — the builder then returns every
    /// configured model, provider-grouped and alphabetical, which is exactly
    /// what chat offered before, only now via the shared code path.
    private var choices: [SharedModelChoice] {
        SharedModelListBuilder.build(providers: providers, tierDefaults: [])
    }

    var body: some View {
        Button {
            isPresented.toggle()
        } label: {
            // Icon only (Daniel, 2026-08-23: the bar "doesn't need to say
            // what the model is") — the choice lives in the popover and the
            // hover help.
            Image(systemName: "cpu")
                .font(.caption)
                .padding(.horizontal, 8)
                .padding(.vertical, 4)
                .background(Color(.controlBackgroundColor))
                .cornerRadius(6)
        }
        .buttonStyle(.plain)
        .disabled(providers.isEmpty)
        // The icon carries no text, so VoiceOver would announce only "button".
        // The label says what it DOES; the value says which model is current,
        // so the chip reads the same way to a screen reader as it looks.
        .accessibilityLabel("Choose model")
        .accessibilityValue(selectedModel.isEmpty ? "No model selected" : selectedModel)
        // #4902: sighted-mouse users get the same "which model" answer
        // VoiceOver's accessibilityValue above already gives — an icon-only
        // control needs a tooltip, not just an accessibility label.
        .help(selectedModel.isEmpty ? "Choose model" : "Model: \(selectedModel)")
        // A POPOVER that PICKS, rendering the SHARED row — the same face the
        // island, Settings and the comparison sheet show — not a bespoke Menu.
        .popover(isPresented: $isPresented, arrowEdge: .bottom) {
            picker
        }
    }

    @ViewBuilder
    private var picker: some View {
        VStack(alignment: .leading, spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    if choices.isEmpty {
                        VStack(spacing: 8) {
                            Text("No models available. Add a provider in AI Settings.")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                                .multilineTextAlignment(.center)
                                .padding(.horizontal, 12)
                        }
                        .frame(maxWidth: .infinity, minHeight: 180)
                    }
                    ForEach(choices) { choice in
                        SharedModelRow(
                            choice: choice,
                            isCurrent: choice.provider == selectedProvider
                                && choice.model == selectedModel
                        ) {
                            // Provider first, then model — the same write order
                            // the old Menu used.
                            selectedProvider = choice.provider
                            selectedModel = choice.model
                            isPresented = false
                        }
                    }
                }
                .padding(.vertical, 6)
            }
            .frame(maxHeight: 320)
            #if os(macOS)
            Divider()
            Button("AI Settings…") {
                isPresented = false
                openSettings()
            }
            .buttonStyle(.plain)
            .font(.caption)
            .foregroundStyle(.tint)
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            #endif
        }
        .frame(minWidth: 230)
    }
}

#Preview {
    ChatModelPicker(
        providers: [
            LLMProvider(id: "anthropic", name: "Anthropic", models: ["claude-sonnet-5-5", "claude-haiku-5-5"],
                        available: true, supportsVision: true)
        ],
        selectedProvider: .constant("anthropic"),
        selectedModel: .constant("claude-sonnet-5-5")
    )
    .padding()
}
