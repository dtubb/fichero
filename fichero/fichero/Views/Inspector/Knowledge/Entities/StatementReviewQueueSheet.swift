import FicheroAPIClient
import SwiftUI

/// The statement review queue (#4828, #372; dev tier): the engine's four queues of statements, with
/// Accept, Reject, Shortlist and Edit on each row. A decision is the audited `claim.transition`, one
/// window step, so Edit › Undo takes it back and the row returns.
struct StatementReviewQueueSheet: View {
    let entityService: EntityService
    let actions: ActionsService?

    @Environment(\.dismiss) private var dismiss
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?
    @State private var model: StatementReviewQueueModel?
    @State private var editing: EditingClaim?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("Statements to Check").font(.headline)
                Spacer()
                Button("Close") { dismiss() }
            }
            if let model {
                content(model)
            }
        }
        .padding()
        .frame(minWidth: 560, minHeight: 420)
        .task { await start() }
        .alert("Couldn't decide", isPresented: Binding(
            get: { model?.decisionError != nil }, set: { if !$0 { model?.decisionError = nil } })) {
            Button("OK") { model?.decisionError = nil }
        } message: { Text(model?.decisionError ?? "") }
        .sheet(item: $editing) { wrapped in
            EditClaimSheet(claim: wrapped.claim) { _ in Task { await model?.load() } }
        }
    }

    @ViewBuilder
    private func content(_ model: StatementReviewQueueModel) -> some View {
        @Bindable var bound = model
        Picker("Queue", selection: $bound.queue) {
            ForEach(StatementQueueState.allCases) { Text($0.title).tag($0) }
        }
        .pickerStyle(.segmented)
        .onChange(of: bound.queue) { Task { await model.load() } }
        TextField("Filter by name or words", text: $bound.filter).textFieldStyle(.roundedBorder)
        Text("\(model.visibleItems.count) of \(model.total) shown")
            .font(.caption).foregroundStyle(.secondary)
        if let status = model.statusMessage {
            Text(status).font(.caption).foregroundStyle(.secondary).lineLimit(1)
        }
        if let line = model.emptyLine {
            HStack {
                Text(line).foregroundStyle(.secondary)
                if case .failed = model.phase { Button("Try Again") { Task { await model.load() } } }
            }
            Spacer()
        } else {
            List(model.visibleItems) { row($0, model: model) }
        }
    }

    private func row(_ item: StatementQueueItem, model: StatementReviewQueueModel) -> some View {
        HStack(alignment: .top, spacing: 8) {
            VStack(alignment: .leading, spacing: 2) {
                Text(item.text).lineLimit(3)
                if !item.entityNames.isEmpty {
                    Text(item.entityNames.joined(separator: ", ")).font(.caption).foregroundStyle(.secondary)
                }
            }
            Spacer()
            Button("Accept") { Task { await model.move(item, to: .curated) } }
            Button("Reject") { Task { await model.move(item, to: .rejected) } }
            Button("Shortlist") { Task { await model.move(item, to: .shortlisted) } }
            Button("Edit…") { Task {
                do {
                    editing = EditingClaim(claim: try await entityService.getClaim(item.claimId))
                } catch {
                    model.decisionError = "Couldn't open this statement to edit: \(error.localizedDescription)"
                }
            } }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("kg.statement-queue.row.\(item.claimId)")
    }

    private func start() async {
        let service = entityService
        let steps = windowSteps
        let holder = StatementQueueHolder()
        let built = StatementReviewQueueModel(
            fetch: { state in
                switch state {
                case .unreviewed: try await service.unreviewedClaimsQueue()
                case .shortlisted: try await service.shortlistedClaimsQueue()
                case .curated: try await service.curatedClaimsQueue()
                case .rejected: try await service.rejectedClaimsQueue()
                }
            },
            transition: { [actions, holder] item, state in
                guard let actions else { throw StatementQueueError.noProject }
                try await AuditedAction.run(
                    "claim.transition",
                    params: ClaimTransitionParams(claimId: item.claimId, toState: state.rawValue),
                    actionName: "Move Statement to \(state.title)", actionsService: actions, steps: steps,
                    afterChange: { await holder.model?.load() }
                )
            }
        )
        holder.model = built
        model = built
        await built.load()
    }
}

private struct EditingClaim: Identifiable {
    let claim: Components.Schemas.KnowledgeClaim
    var id: String { claim.id ?? claim.text }
}

/// Lets the model's own transition closure reload the model that owns it.
@MainActor
private final class StatementQueueHolder { var model: StatementReviewQueueModel? }

private enum StatementQueueError: LocalizedError {
    case noProject
    var errorDescription: String? { "No project is open." }
}

#Preview("Statements to Check") {
    let library = LibraryManager.shared.globalLibrary!

    StatementReviewQueueSheet(entityService: library.entityService, actions: library.actionsService)
        .libraryServiceEnvironment(library)
}
