import SwiftUI

extension ProviderDetailView {
    var body: some View {
        ScrollView {
            Form {
                Section("Provider") {
                    LabeledContent("Name") {
                        Text(provider.name)
                    }
                    LabeledContent("Type") {
                        Text(provider.providerType)
                    }
                    LabeledContent("Status") {
                        HStack {
                            Circle()
                                .fill(isLocalProvider || provider.hasApiKey ? Color.green : Color.orange)
                                .frame(width: 8, height: 8)
                            Text(statusText)
                        }
                    }
                }

                // No-prompt local runtimes (spaCy/Kraken/Whisper) have no
                // connection to test — firing the connect action at spaCy
                // crashed the app (Daniel). Readiness is the Status row above
                // plus the On-Device Models section below; no button here.
                if !isNoPromptRuntime {
                Section("Connection") {
                    HStack {
                        Button(action: testConnection) {
                            HStack(spacing: 6) {
                                if isTesting {
                                    ProgressView()
                                        .scaleEffect(0.7)
                                } else {
                                    Image(systemName: "network")
                                }
                                Text("Test Connection")
                            }
                        }
                        .disabled(isTesting)

                        Spacer()

                        if let result = testResult {
                            // #4816: three states, not two — see `KeyTestOutcome`.
                            let outcome = KeyTestOutcome.from(result)
                            HStack(spacing: 4) {
                                Image(systemName: outcome.systemImage)
                                    .foregroundColor(outcome.tint)
                                if let latency = result.latencyMs {
                                    Text(String(format: "%.0fms", latency))
                                        .font(.caption)
                                        .foregroundColor(.secondary)
                                }
                            }
                        } else if let error = testError {
                            HStack(spacing: 4) {
                                Image(systemName: "exclamationmark.triangle.fill")
                                    .foregroundColor(.orange)
                                Text("Error")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                            .help(error)
                        }
                    }

                    if let result = testResult {
                        Text(result.message)
                            .font(.caption)
                            .foregroundColor(result.success ? .secondary : .red)

                        if let model = result.modelTested {
                            Text("Model: \(model)")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                }
                }

                // On-device models live INSIDE the provider row (Daniel,
                // 2026-09-05). All four local runtimes (MLX/spaCy/Kraken/Whisper)
                // now come from ONE spine — /api/local-inference/catalog, keyed by
                // provider_type — so a single LocalRuntimeModelsView filtered to
                // this provider renders them with real percent-progress installs.
                // MLX (omlx) additionally shows the runtime provisioning +
                // managed-service blocks; the no-prompt runtimes just show their
                // installable models.
                if showsRuntimeBlock {
                    LocalRuntimeModelsView(
                        store: appState.localInferenceStore,
                        providerType: provider.providerType,
                        showRuntime: true,
                        showServices: true,
                        modelsTitle: "On-Device Models",
                        hidesEmptyCatalog: false
                    )
                } else if isNoPromptRuntime {
                    LocalRuntimeModelsView(
                        store: appState.localInferenceStore,
                        providerType: provider.providerType,
                        showRuntime: false,
                        showServices: false,
                        modelsTitle: "On-Device Models",
                        hidesEmptyCatalog: false
                    )
                }

                if !isLocalProvider {
                    Section("API Key") {
                        if provider.hasApiKey {
                            HStack {
                                Image(systemName: "key.fill")
                                    .foregroundColor(.green)
                                Text("API key saved in Keychain")
                                    .foregroundColor(.secondary)
                                Spacer()
                            }

                            // #934 — SecureField in a macOS Form treats
                            // its label parameter as a leading-label,
                            // which rendered the masked dots floating to
                            // the LEFT of the input box (the user: \"is not
                            // showing the key properly, it's to the left
                            // of the text box\"). Use an empty label +
                            // `prompt:` so the dots appear INSIDE the
                            // field as placeholder text — the intent.
                            SecureField(
                                "", text: $apiKey,
                                prompt: Text(maskedKeyPlaceholder)
                                    .foregroundStyle(.secondary)
                            )
                            .textFieldStyle(.roundedBorder)
                            .labelsHidden()

                            Text("Enter a new key to replace the saved one")
                                .font(.caption)
                                .foregroundColor(.secondary)

                            HStack {
                                Button("Replace Key") {
                                    saveAPIKey()
                                }
                                .disabled(apiKey.isEmpty || isSaving)

                                Button("Remove Key", role: .destructive) {
                                    removeAPIKey()
                                }
                            }

                            if let keyError {
                                HStack(spacing: 4) {
                                    Image(systemName: "exclamationmark.triangle.fill")
                                        .foregroundColor(.orange)
                                    Text(keyError)
                                        .font(.caption)
                                        .foregroundColor(.secondary)
                                }
                            }
                        } else {
                            Text("No API key configured")
                                .foregroundColor(.orange)

                            // Same labels-on-left issue as the saved-key
                            // branch; same fix. (#934)
                            SecureField(
                                "", text: $apiKey,
                                prompt: Text("Enter your API key")
                                    .foregroundStyle(.secondary)
                            )
                            .textFieldStyle(.roundedBorder)
                            .labelsHidden()

                            Button("Save Key") {
                                saveAPIKey()
                            }
                            .disabled(apiKey.isEmpty || isSaving)

                            if let keyError {
                                HStack(spacing: 4) {
                                    Image(systemName: "exclamationmark.triangle.fill")
                                        .foregroundColor(.orange)
                                    Text(keyError)
                                        .font(.caption)
                                        .foregroundColor(.secondary)
                                }
                            }
                        }

                        Text("Keys are stored securely in macOS Keychain")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }

                if usesReferenceModels {
                Section {
                    if isLoadingModels {
                        ProgressView("Loading models...")
                    } else if let modelsLoadError {
                        VStack(alignment: .leading, spacing: 8) {
                            HStack(spacing: 6) {
                                Image(systemName: "exclamationmark.triangle.fill")
                                    .foregroundColor(.orange)
                                Text("Couldn't load models")
                            }
                            Text(modelsLoadError)
                                .font(.caption)
                                .foregroundColor(.secondary)
                            Button("Retry") {
                                Task { await loadModels() }
                            }
                        }
                    } else if userModels.isEmpty {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("No models configured")
                                .foregroundColor(.secondary)
                            Button {
                                showModelBrowser = true
                            } label: {
                                Label("Add Models…", systemImage: "plus.circle")
                            }
                        }
                    } else {
                        ForEach(userModels) { model in
                            HStack {
                                VStack(alignment: .leading, spacing: 2) {
                                    HStack {
                                        Text(model.name)
                                            .font(.body)
                                        if model.isDefault {
                                            Text("Default")
                                                .font(.caption2)
                                                .padding(.horizontal, 4)
                                                .padding(.vertical, 1)
                                                .background(Color.accentColor.opacity(0.2))
                                                .cornerRadius(3)
                                        }
                                    }
                                    Text(model.modelId)
                                        .font(.caption)
                                        .foregroundColor(.secondary)
                                }

                                Spacer()

                                HStack(spacing: 4) {
                                    ForEach(model.capabilities, id: \.self) { cap in
                                        capabilityBadge(cap)
                                    }
                                }

                                Button {
                                    deleteModel(model)
                                } label: {
                                    Image(systemName: "minus.circle")
                                        .foregroundColor(.red)
                                }
                                .buttonStyle(.plain)
                                // Names its row: every model in this list has the
                                // same icon, so a bare "Remove" is announced
                                // identically for all of them.
                                .accessibilityLabel("Remove model \(model.name)")
                            }
                            .padding(.vertical, 2)
                        }

                        Button {
                            showModelBrowser = true
                        } label: {
                            Label("Add Models…", systemImage: "plus.circle")
                        }
                    }
                } header: {
                    HStack {
                        Text("Models")
                        Spacer()
                        Button {
                            showModelBrowser = true
                        } label: {
                            Image(systemName: "plus")
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel("Add Models")
                        .help("Add Models")
                    }
                }
                }
            }
            .padding()
        }
        .task(id: provider.id) {
            // Only providers with a reference-model list fetch it. Managed-local
            // runtimes have a synthetic "local-<type>" id with no models endpoint
            // and no reference list to fill, so skip the call entirely.
            if usesReferenceModels {
                await loadModels()
            }
            // Every on-device runtime row (MLX + no-prompt) reads the shared
            // local-inference catalog; load it once here. The store guards
            // against concurrent loads.
            if showsRuntimeBlock || isNoPromptRuntime {
                await appState.localInferenceStore.load()
            }
        }
        .sheet(isPresented: $showModelBrowser) {
            AIProviderAddModelsSheet(
                provider: provider,
                onAdd: loadModels
            )
        }
    }
}
