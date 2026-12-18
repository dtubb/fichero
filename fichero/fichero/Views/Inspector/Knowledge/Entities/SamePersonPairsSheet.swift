import SwiftUI

/// The same-person review (#5340, #5545, #7003; dev tier): each name pair the engine proposes, side by side
/// with its method, score and stated reason, decided as Same person, Different or Not sure. Same person is
/// the audited `review.accept` merge and Different the audited `review.reject`, each one window step, so
/// Edit › Undo takes a decision back and the pair returns.
struct SamePersonPairsSheet: View {
    let entityService: EntityService
    let actions: ActionsService?

    @Environment(\.dismiss) private var dismiss
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?
    @State private var model: SamePersonPairsModel?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("Same Person?").font(.headline)
                Spacer()
                Button("Close") { dismiss() }
            }
            if let model { content(model) }
        }
        .padding()
        .frame(minWidth: 560, minHeight: 420)
        .task { await start() }
        .alert("Couldn't decide", isPresented: Binding(
            get: { model?.decisionError != nil }, set: { if !$0 { model?.decisionError = nil } })) {
            Button("OK") { model?.decisionError = nil }
        } message: { Text(model?.decisionError ?? "") }
    }

    @ViewBuilder
    private func content(_ model: SamePersonPairsModel) -> some View {
        @Bindable var bound = model
        Text("\(model.visiblePairs.count) waiting").font(.caption).foregroundStyle(.secondary)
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
            List(model.visiblePairs) { row($0, model: model) }
        }
    }

    private func row(_ pair: SamePersonPair, model: SamePersonPairsModel) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .top) {
                name(pair.survivorName, kind: pair.survivorType, caption: "Stays")
                Spacer()
                Image(systemName: "arrow.left.arrow.right").foregroundStyle(.secondary)
                Spacer()
                name(pair.candidateName, kind: pair.candidateType, caption: "Joins it")
            }
            Text(evidence(pair)).font(.caption).foregroundStyle(.secondary)
            HStack {
                Button("Same person") { Task { await model.decide(pair, .same) } }
                Button("Different") { Task { await model.decide(pair, .different) } }
                Button("Not sure") { model.notSure(pair) }
            }
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("kg.same-person.row.\(pair.id)")
    }

    private func name(_ text: String, kind: String, caption: LocalizedStringKey) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(caption).font(.caption2).foregroundStyle(.secondary)
            Text(text).font(.body.weight(.medium))
            if !kind.isEmpty { Text(kind).font(.caption).foregroundStyle(.secondary) }
        }
    }

    /// The engine's own account: who made the proposal, its score, and the reason it gave.
    private func evidence(_ pair: SamePersonPair) -> String {
        let made = "Proposed by \(pair.method) (score \(pair.score.formatted(.number.precision(.fractionLength(2)))))"
        guard let reason = pair.reason, !reason.isEmpty else { return made }
        return "\(made): \(reason)"
    }

    private func start() async {
        let service = entityService
        let steps = windowSteps
        let holder = SamePersonHolder()
        let built = SamePersonPairsModel(
            fetch: { try await service.kgReviewPairs(limit: 100) },
            decide: { [actions, holder] pair, decision in
                guard let actions else { throw SamePersonError.noProject }
                try await AuditedAction.run(
                    decision == .same ? "review.accept" : "review.reject",
                    params: ReviewPairParams(pairId: pair.id),
                    actionName: decision == .same ? "Merge Same Person" : "Keep Names Apart",
                    actionsService: actions, steps: steps,
                    afterChange: { await holder.model?.load() }
                )
            }
        )
        holder.model = built
        model = built
        await built.load()
    }
}

/// Lets the model's own decide closure reload the model that owns it.
@MainActor
private final class SamePersonHolder { var model: SamePersonPairsModel? }

private enum SamePersonError: LocalizedError {
    case noProject
    var errorDescription: String? { "No project is open." }
}

#Preview("Same Person?") {
    let library = LibraryManager.shared.globalLibrary!

    SamePersonPairsSheet(entityService: library.entityService, actions: library.actionsService)
        .libraryServiceEnvironment(library)
}
