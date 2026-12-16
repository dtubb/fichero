import FicheroAPIClient
import SwiftUI

/// The Inspector's "Suggested" section (`kg.predict.inspector-suggested-section`, #7369, #4759): what the
/// link-suggestion model proposes for the selected entity, dashed and labelled as a suggestion, with
/// Accept, Reject… and Not Now through the audited actions (⌘Z takes a decision back). Dev tier.
struct SuggestedLinksSection: View {
    let entity: Components.Schemas.KnowledgeEntity
    let entityService: EntityService

    @Environment(LibraryManager.self) private var libraryManager: LibraryManager?
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?
    @State private var model: SuggestedLinksModel?
    @State private var names: [String: String] = [:]
    @State private var openRows: Set<String> = []

    private static let rejectReasons = ["Wrong person", "Wrong relation", "Not true"]

    var body: some View {
        if FeatureManager.shared.activeBuildTier == .dev, let entityId = entity.id {
            VStack(alignment: .leading, spacing: 8) {
                Text(model?.header ?? "Suggested").font(.headline)
                    .accessibilityIdentifier("kg.suggested.section")
                if let model {
                    content(model)
                }
            }
            .task(id: entityId) { await start(entityId) }
            .alert(
                "Couldn't decide this suggestion",
                isPresented: Binding(
                    get: { model?.decisionError != nil },
                    set: { if !$0 { model?.decisionError = nil } }
                ),
                actions: { Button("OK") { model?.decisionError = nil } },
                message: { Text(model?.decisionError ?? "") }
            )
        }
    }

    @ViewBuilder
    private func content(_ model: SuggestedLinksModel) -> some View {
        if let line = model.emptyLine {
            HStack {
                if case .loading = model.phase { ProgressView().controlSize(.small) }
                Text(line).foregroundStyle(.secondary)
                if case .failed = model.phase, let id = entity.id {
                    Button("Try Again") { Task { await model.load(entityId: id) } }
                }
            }
        }
        ForEach(model.rows) { link in
            row(link, model: model)
        }
    }

    private func name(_ id: String) -> String { names[id] ?? id }

    private func row(_ link: SuggestedLink, model: SuggestedLinksModel) -> some View {
        DisclosureGroup(isExpanded: Binding(
            get: { openRows.contains(link.id) },
            set: { if $0 { openRows.insert(link.id) } else { openRows.remove(link.id) } }
        )) {
            VStack(alignment: .leading, spacing: 4) {
                Text("Made by the \(SuggestedLinksModel.methodName.lowercased()), ranked \(link.rank) for this name "
                     + "(score \(String(format: "%.2f", link.score))).")
                Text("This is a guess from the statements the project holds, not something a source says. "
                     + "The Fichero Server does not yet give the pages it rests on.")
                    .foregroundStyle(.secondary)
            }
            .font(.caption)
        } label: {
            HStack(spacing: 8) {
                Image(systemName: "circle.dashed").foregroundStyle(.secondary)
                VStack(alignment: .leading, spacing: 2) {
                    Text("may be: \(name(link.subjectId)), \(link.predicate), \(name(link.objectId))")
                    Text("\(SuggestedLinksModel.strengthWord) · \(SuggestedLinksModel.methodName)")
                        .font(.caption).foregroundStyle(.secondary)
                }
                Spacer()
                Button("Accept") { Task { await model.decide(link, as: .accepted) } }
                    .accessibilityIdentifier("kg.suggested.menu.accept")
                Menu("Reject…") {
                    ForEach(Self.rejectReasons, id: \.self) { reason in
                        Button(reason) { Task { await model.decide(link, as: .rejected, note: reason) } }
                    }
                }
                .accessibilityIdentifier("kg.suggested.menu.reject")
                Button("Not Now") { Task { await model.decide(link, as: .deferred) } }
                    .accessibilityIdentifier("kg.suggested.menu.not-now")
            }
        }
        .contextMenu {
            Button("Accept") { Task { await model.decide(link, as: .accepted) } }
            Menu("Reject…") {
                ForEach(Self.rejectReasons, id: \.self) { reason in
                    Button(reason) { Task { await model.decide(link, as: .rejected, note: reason) } }
                }
            }
            Button("Not Now") { Task { await model.decide(link, as: .deferred) } }
        }
        .accessibilityIdentifier("kg.suggested.row.\(link.id)")
    }

    private func start(_ entityId: String) async {
        guard let actions = libraryManager?.library(owningService: entityService)?.actionsService else {
            model = SuggestedLinksModel(
                predictions: { _ in throw SuggestedLinksError.noProject },
                reviews: { throw SuggestedLinksError.noProject },
                decide: { _, _, _ in throw SuggestedLinksError.noProject }
            )
            await model?.load(entityId: entityId)
            return
        }
        let service = entityService
        let steps = windowSteps
        let holder = SuggestedLinksHolder()
        let built = SuggestedLinksModel(
            predictions: { try await service.pyKEENPredictions(entityId: $0) },
            reviews: { try await service.pyKEENReviews() },
            decide: { [holder] link, decision, note in
                var reviewId = link.reviewId
                if reviewId == nil {
                    let created = PredictionReviewCreateParams(
                        id: UUID().uuidString, sourceEntityId: link.subjectId, relation: link.predicate,
                        targetEntityId: link.objectId, score: link.score, rank: link.rank
                    )
                    try await actions.invokeAction(name: "pykeen.create_review", params: created)
                    reviewId = created.id
                }
                try await AuditedAction.run(
                    "pykeen.decide_review",
                    params: PredictionReviewDecideParams(
                        reviewId: reviewId ?? "", state: decision.rawValue, note: note
                    ),
                    actionName: "\(decision.verb) Suggestion", actionsService: actions, steps: steps,
                    afterChange: { await holder.model?.load(entityId: entityId) }
                )
            }
        )
        holder.model = built
        model = built
        await built.load(entityId: entityId)
        for id in Set(built.rows.flatMap { [$0.subjectId, $0.objectId] }) where names[id] == nil {
            names[id] = (try? await entityService.getEntity(id))?.canonicalName
        }
    }
}

/// Lets the model's own decide closure reload the model that owns it.
@MainActor
private final class SuggestedLinksHolder { var model: SuggestedLinksModel? }

private enum SuggestedLinksError: LocalizedError {
    case noProject
    var errorDescription: String? { "No project is open for this entity." }
}

#Preview("Suggested") {
    let library = LibraryManager.shared.globalLibrary!

    SuggestedLinksSection(
        entity: Components.Schemas.KnowledgeEntity(id: "ent-1", canonicalName: "Ana María Restrepo"),
        entityService: library.entityService
    )
    .libraryServiceEnvironment(library)
    .padding()
    .frame(width: 520)
}
