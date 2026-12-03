import FicheroAPIClient
import SwiftUI

// Locate Originals (#5672): linked originals that moved, said plainly where they show (the Items pane, the
// Inspector), and found again from one sheet: File › Locate Originals…, an item's menu, or the notice's button.

extension FocusedValues {
    /// The key window's project's originals, for File › Locate Originals….
    @Entry var originals: OriginalsStore?
}

/// File › Locate Originals…: opens the sheet for the key window's project.
struct FocusedLocateOriginalsButton: View {
    @FocusedValue(\.originals) private var store

    var body: some View {
        Button("Locate Originals…") { store?.begin() }
            .disabled(store == nil)
    }
}

/// The Items pane's count of missing originals, a status line below the rows: the engine's sentence for the project,
/// and the last relink's. It asks the person for nothing (the ask is the window's alert, `LocateOriginalsPresenter`,
/// #7077) and the engine for nothing: the answer is the one read at open and after a relink, whatever folder is
/// shown (#6828).
struct MissingOriginalsCountLine: View {
    let store: OriginalsStore

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            if let summary = store.summarySentence {
                Text(summary).accessibilityIdentifier("library.relinkSummary")
            }
            // The count only: the missing-originals ask is an alert (#7077), never a strip above the rows.
            if let missing = store.projectMissing, missing.pages > 0 {
                Text(missing.sentence).lineLimit(1).accessibilityIdentifier("library.missingOriginals")
            }
        }
        .font(.caption)
        .foregroundStyle(.secondary)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 12)
    }
}

/// The Inspector's line for a page whose original is missing.
struct MissingOriginalNote: View {
    let store: OriginalsStore
    let documentId: String

    var body: some View {
        if store.isMissing(documentId) {
            VStack(alignment: .leading, spacing: 4) {
                Label("The original is not where the project says.", systemImage: "exclamationmark.triangle.fill")
                    .foregroundStyle(.orange)
                Button("Locate Originals…") { store.begin() }
                    .controlSize(.small)
            }
            .font(.callout)
        }
    }
}

/// The sheet: what is missing, the folder they are in now, the plan in words, then Relink.
struct LocateOriginalsSheet: View {
    let store: OriginalsStore
    let actionsService: ActionsService
    @Environment(WindowSteps.self) private var steps: WindowSteps?
    @State private var choosingFolder = false

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Locate Originals").font(.headline)
            if let missing = store.missing {
                Text(missing.sentence).font(.callout)
                if !missing.folders.isEmpty {
                    Text("They were in: " + missing.folders.prefix(5).joined(separator: ", "))
                        .font(.caption).foregroundStyle(.secondary).lineLimit(3)
                }
            } else {
                Text("All originals were found.").font(.callout)
            }
            HStack {
                Button("Choose the folder they're in now…") { choosingFolder = true }
                if let root = store.newRoot { Text(root.path).font(.caption).foregroundStyle(.secondary).lineLimit(1) }
            }
            if store.isWorking { ProgressView().controlSize(.small) }
            if let plan = store.plan {
                ForEach(OriginalsStore.lines(of: plan), id: \.self) { line in Text(line).font(.callout) }
                ForEach(plan.ambiguous.prefix(5), id: \.id) { entry in
                    Text("\(entry.name): \(entry.why ?? "more than one file matches")")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
            if let refusal = store.refusal {
                Label(refusal, systemImage: "exclamationmark.triangle").foregroundStyle(.orange)
            }
            HStack {
                Spacer()
                Button("Cancel") {
                    store.cancel()
                    store.isChoosing = false
                }
                .keyboardShortcut(.cancelAction)
                Button("Relink") {
                    Task {
                        if await store.relink(actionsService: actionsService, steps: steps) { store.isChoosing = false }
                    }
                }
                .buttonStyle(.borderedProminent)
                .disabled(store.plan?.matched.isEmpty ?? true || store.isWorking)
            }
        }
        .padding()
        .frame(minWidth: 480)
        .fileImporter(isPresented: $choosingFolder, allowedContentTypes: [.folder]) { result in
            guard case .success(let folder) = result else { return }
            Task { await store.choose(folder, folderId: store.folderId) }
        }
        .task { await store.loadMissing(folderId: store.folderId) }
    }
}

/// Locate Originals on the Items pane: the count below the rows, the alert that asks once an open (Locate… /
/// Not Now), the sheet, and File › Locate Originals… pointed at this project.
struct LocateOriginalsPresenter: ViewModifier {
    let store: OriginalsStore?
    let actionsService: ActionsService?
    @Environment(WindowSteps.self) private var steps: WindowSteps?

    func body(content: Content) -> some View {
        content
            .safeAreaInset(edge: .bottom, spacing: 0) {
                if let store { MissingOriginalsCountLine(store: store) }
            }
            // A notice that asks the person to act is an alert on the window, never a strip in it (#7077).
            .alert(
                "Originals are missing",
                isPresented: Binding(get: { store?.isOffering ?? false }, set: { if !$0 { store?.declineOffer() } })
            ) {
                Button("Locate…") { store?.locateFromOffer() }
                Button("Not Now", role: .cancel) {}
            } message: {
                Text(store?.projectMissing?.sentence ?? "")
            }
            .focusedSceneValue(\.originals, store)
            // At open, the folder this project's originals were last relinked to, with no panel (#5535). Once for
            // each open project (its store), which is also the one read the count below the rows shows (#6828).
            .task(id: store.map(ObjectIdentifier.init)) {
                guard let store, let actionsService else { return }
                await store.loadMissing()
                await store.relinkFromRememberedRoot(actionsService: actionsService, steps: steps)
                store.offerOnce()
            }
            .sheet(isPresented: Binding(get: { store?.isChoosing ?? false }, set: { store?.isChoosing = $0 })) {
                if let store, let actionsService {
                    LocateOriginalsSheet(store: store, actionsService: actionsService)
                }
            }
    }
}

#Preview("The Items pane's count of missing originals") {
    MissingOriginalsCountLine(store: OriginalsStore(client: FicheroClient(libraryPath: nil)))
        .frame(width: 520)
}
