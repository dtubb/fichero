import OSLog
import SwiftUI

private let logger = Logger(subsystem: "app.fichero.fichero", category: "AIModelSelectionView")

/// Selection mode for model browser
enum ModelSelectionMode {
    case immediate   // Clicking adds immediately (Add Provider flow)
    case select      // Clicking selects, parent handles adding (Add Model sheet)
}

struct AIModelSelectionView: View {
    let providerType: String
    let providerId: String
    var selectionMode: ModelSelectionMode = .immediate
    @Binding var selectedModel: ModelInfo?
    let onModelAdded: () -> Void

    // Convenience init for immediate mode (no external selection binding needed)
    init(providerType: String, providerId: String, onModelAdded: @escaping () -> Void) {
        self.providerType = providerType
        self.providerId = providerId
        self.selectionMode = .immediate
        self._selectedModel = .constant(nil)
        self.onModelAdded = onModelAdded
    }

    // Full init for select mode
    init(
        providerType: String,
        providerId: String,
        selectionMode: ModelSelectionMode,
        selectedModel: Binding<ModelInfo?>,
        onModelAdded: @escaping () -> Void
    ) {
        self.providerType = providerType
        self.providerId = providerId
        self.selectionMode = selectionMode
        self._selectedModel = selectedModel
        self.onModelAdded = onModelAdded
    }

    @State var models: [ModelInfo] = []
    @State private var isLoading = true
    @State private var loadError: String?
    @State private var addError: String?
    @State private var addedModelIds: Set<String> = []
    @State var searchText = ""
    @State var sortOrder: ModelSortOrder = .recommended
    @State var filters = ModelFilters()

    @Environment(ProviderAPIService.self) var providerService

    var body: some View {
        VStack(spacing: 0) {
            // Search bar + Sort/Filter controls
            HStack(spacing: 12) {
                // Search
                HStack {
                    Image(systemName: "magnifyingglass")
                        .foregroundColor(.secondary)
                    TextField("Search models...", text: $searchText)
                        .textFieldStyle(.plain)
                }
                .padding(8)
                .background(Color(platformColor: .controlBackgroundColor))
                .cornerRadius(6)

                // Sort picker
                Menu {
                    ForEach(ModelSortOrder.allCases, id: \.self) { order in
                        Button {
                            sortOrder = order
                        } label: {
                            HStack {
                                Text(order.rawValue)
                                if sortOrder == order {
                                    Image(systemName: "checkmark")
                                }
                            }
                        }
                    }
                } label: {
                    HStack(spacing: 4) {
                        Image(systemName: "arrow.up.arrow.down")
                        Text(sortOrder.rawValue)
                            .font(.caption)
                    }
                    .padding(.horizontal, 8)
                    .padding(.vertical, 6)
                    .background(Color(platformColor: .controlBackgroundColor))
                    .cornerRadius(6)
                }
                .menuStyle(.borderlessButton)

                // Filter menu
                Menu {
                    Section("Capabilities") {
                        Toggle("Vision", isOn: $filters.visionOnly)
                        Toggle("Reasoning", isOn: $filters.reasoningOnly)
                        Toggle("Tools/Functions", isOn: $filters.toolsOnly)
                        Toggle("Audio", isOn: $filters.audioOnly)
                        Toggle("PDF Input", isOn: $filters.pdfOnly)
                        Toggle("Web Search", isOn: $filters.webSearchOnly)
                        Toggle("Batch API", isOn: $filters.batchApiOnly)
                    }

                    Section("Mode") {
                        Toggle("Embeddings", isOn: $filters.embeddingsOnly)
                        Toggle("Image Generation", isOn: $filters.imageGenOnly)
                        Toggle("Text to Speech", isOn: $filters.speechOnly)
                    }

                    if hasActiveFilters {
                        Divider()
                        Button("Clear Filters") {
                            filters = ModelFilters()
                        }
                    }
                } label: {
                    HStack(spacing: 4) {
                        let iconName = hasActiveFilters
                            ? "line.3.horizontal.decrease.circle.fill"
                            : "line.3.horizontal.decrease.circle"
                        Image(systemName: iconName)
                        if hasActiveFilters {
                            Text("Filter (\(activeFilterCount))")
                                .font(.caption)
                        } else {
                            Text("Filter")
                                .font(.caption)
                        }
                    }
                    .padding(.horizontal, 8)
                    .padding(.vertical, 6)
                    .background(
                        hasActiveFilters
                            ? Color.accentColor.opacity(0.1)
                            : Color(platformColor: .controlBackgroundColor)
                    )
                    .cornerRadius(6)
                }
                .menuStyle(.borderlessButton)
            }
            .padding()

            // Model list
            if isLoading {
                ProgressView()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else if let loadError {
                ModelLoadErrorView(message: loadError) {
                    Task { await loadModels() }
                }
            } else if filteredModels.isEmpty {
                VStack(spacing: 12) {
                    Image(systemName: "cpu")
                        .font(.system(size: 40))
                        .foregroundColor(.secondary)
                    Text("No models found")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                List {
                    ForEach(filteredModels) { model in
                        ModelInfoRow(
                            model: model,
                            isSelected: selectedModel?.modelId == model.modelId,
                            isAdded: addedModelIds.contains(model.modelId)
                        ) {
                            handleModelTap(model)
                        }
                        .listRowInsets(EdgeInsets(top: 4, leading: 16, bottom: 4, trailing: 16))
                        .listRowSeparator(.hidden)
                    }
                }
                .listStyle(.plain)
            }
        }
        // An immediate-mode add that fails must be SEEN, not just logged
        // (Ann, 2026-08-24: "we added a model and it wasn't saved").
        .safeAreaInset(edge: .bottom) {
            if let addError {
                Text(addError)
                    .font(.callout)
                    .foregroundStyle(.red)
                    .lineLimit(2)
                    .padding(.horizontal, 20)
                    .padding(.vertical, 6)
            }
        }
        .task {
            guard !Task.isCancelled else { return }
            await loadModels()
        }
    }

    private func handleModelTap(_ model: ModelInfo) {
        switch selectionMode {
        case .immediate:
            // Add immediately
            addModel(model)
        case .select:
            // Just select, parent will handle adding
            selectedModel = model
        }
    }

    private func loadModels() async {
        isLoading = true
        loadError = nil
        defer { isLoading = false }

        do {
            models = try await providerService.listAvailableModels(providerType: providerType)
        } catch {
            logger.error("Load models failed: \(String(describing: error))")
            loadError = error.localizedDescription
        }
    }

    private func addModel(_ model: ModelInfo) {
        addError = nil
        Task {
            do {
                _ = try await providerService.addModel(
                    providerId: providerId,
                    modelId: model.modelId,
                    name: model.fullName,
                    isDefault: false
                )
                addedModelIds.insert(model.modelId)
                onModelAdded()
            } catch {
                logger.error("Add model failed: \(String(describing: error))")
                addError = "Couldn't add \(model.modelId): \(error.localizedDescription)"
            }
        }
    }
}

/// Error state shown when fetching available models fails, with a retry action.
struct ModelLoadErrorView: View {
    let message: String
    let retry: () -> Void

    var body: some View {
        VStack(spacing: 12) {
            Image(systemName: "exclamationmark.triangle")
                .font(.system(size: 40))
                .foregroundColor(.orange)
            Text("Couldn't load models")
                .foregroundColor(.secondary)
            Text(message)
                .font(.caption)
                .foregroundColor(.secondary)
                .multilineTextAlignment(.center)
                .padding(.horizontal)
            Button("Retry", action: retry)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

/// Apple Mail style radio row - icon + name with radio button
