#if os(macOS)
import Charts
import FicheroAPIClient
import FicheroCore
import SwiftUI

/// The step's Teach view in the editor (`recipes-window.teach.view-holds-the-long-parts`, #7714): its ground truth, its
/// measure and the trend of its kept evaluations with a mark at each switch.
struct RecipesTeachView: View {
    let library: LibraryManager.LibraryReference
    let stepName: String
    @State private var facts: TeachViewFacts?
    @State private var offers: [TeachTableFacts.Offer] = []
    @State private var showErrors = false
    @State private var switchNote: String?
    @State private var canSwitchBack = false
    @State private var note: String? = "Reading the step's evaluations…"

    var body: some View {
        List {
            Group {
                if let facts {
                    Text(facts.truthLine).accessibilityIdentifier("recipes-window.teach.view.truth")
                    if let others = facts.othersLine { Text(others).foregroundStyle(.secondary) }
                    Text(facts.measureLine).accessibilityIdentifier("recipes-window.teach.view.measure")
                    ForEach(Array(facts.lines.enumerated()), id: \.offset) { _, line in
                        if let why = line.newBecause { Text("A new line: \(why)").foregroundStyle(.secondary) }
                        Chart(Array(line.points.enumerated()), id: \.offset) { index, point in
                            LineMark(x: .value("Evaluation", index + 1), y: .value("Error per step", point.errorPerStep))
                            PointMark(x: .value("Evaluation", index + 1), y: .value("Error per step", point.errorPerStep))
                                .accessibilityLabel(point.help)
                        }
                        .frame(height: 160)
                        .accessibilityIdentifier("recipes-window.teach.view.trend")
                    }
                    table(TeachTableFacts(facts: facts, offers: offers))
                    ForEach(Array(facts.switches.enumerated()), id: \.offset) { _, mark in
                        Text("Switched \(mark.date): \(mark.from) to \(mark.replacement), by \(mark.madeBy)").foregroundStyle(.secondary)
                    }
                } else if let note {
                    Text(note).foregroundStyle(.secondary)
                }
            }
        }
        .task(id: stepName) { await load() }
        .accessibilityIdentifier("recipes-window.teach.view")
    }

    @ViewBuilder
    private func table(_ table: TeachTableFacts) -> some View {
        Section {
            Text(table.headline).font(.headline).accessibilityIdentifier("recipes-window.teach.view.headline")
            ForEach(table.rows, id: \.model) { row in
                HStack(alignment: .firstTextBaseline) {
                    VStack(alignment: .leading) {
                        Text(row.isCurrent ? "\(row.model) (current)" : row.model).bold()
                        Text(row.score)
                        if !row.difference.isEmpty { Text(row.difference).foregroundStyle(.secondary) }
                        Text(row.verdict).foregroundStyle(.secondary)
                    }
                    Spacer()
                    if !row.isCurrent {
                        Button("Use This") { Task { await use(row) } }
                            .disabled(!row.canUse)
                            .help(row.verdict)
                            .accessibilityIdentifier("recipes-window.teach.view.use-this")
                    }
                }
                .accessibilityElement(children: .combine)
                .accessibilityIdentifier("recipes-window.teach.view.row")
            }
            if let switchNote { Text(switchNote).foregroundStyle(.secondary) }
            if canSwitchBack {
                Button("Switch Back") { Task { await switchBack() } }
                    .help("Return the step to the model it read with before its last switch")
                    .accessibilityIdentifier("recipes-window.teach.view.switch-back")
            }
            DisclosureGroup("Show Errors", isExpanded: $showErrors) {
                if table.worst.isEmpty {
                    Text(TeachTableFacts.noWorstSentence).foregroundStyle(.secondary)
                }
                ForEach(Array(table.worst.enumerated()), id: \.offset) { _, line in
                    let marked = line.marked
                    VStack(alignment: .leading) {
                        Text("Corrected: \(marked.truth)")
                        Text("Read: \(marked.reading)")
                    }
                    .accessibilityElement(children: .combine)
                }
            }
            .accessibilityIdentifier("recipes-window.teach.view.show-errors")
        }
    }

    /// Use This: take the offered model (`POST /api/training/offers/take`, the one audited switch); Switch Back undoes it.
    private func use(_ row: TeachTableFacts.Row) async {
        guard let offer = row.offer else { return }
        let api = library.trainedModelsStore.client.api
        do {
            guard case .ok = try await api.takeTrainedModelOfferApiTrainingOffersTakePost(
                body: .json(.init(stepId: offer.stepId, model: offer.model))) else {
                switchNote = "The engine did not take this model."
                return
            }
            switchNote = "\(offer.model) is the step's model now. Switch Back restores the earlier one."
            await load()
        } catch {
            switchNote = "Could not switch: \(error.localizedDescription)"
        }
    }

    /// Switch Back (`POST /api/training/steps/{step_id}/switch-back`): the step reads with the model it replaced.
    private func switchBack() async {
        guard let facts else { return }
        let api = library.trainedModelsStore.client.api
        do {
            guard case .ok = try await api.stepSwitchBackApiTrainingStepsStepIdSwitchBackPost(path: .init(stepId: facts.stepId)) else {
                switchNote = "The engine did not switch the step back."
                return
            }
            switchNote = "The step reads with the model it had before."
            await load()
        } catch {
            switchNote = "Could not switch back: \(error.localizedDescription)"
        }
    }

    /// Whether the engine's switch history (`GET /api/training/steps/{step_id}/switches`) holds a switch to undo.
    private func readCanSwitchBack(_ stepId: String) async -> Bool {
        let api = library.trainedModelsStore.client.api
        guard case .ok(let history) = try? await api.stepSwitchesApiTrainingStepsStepIdSwitchesGet(path: .init(stepId: stepId)),
              let json = try? history.body.json else { return false }
        return json.canSwitchBack
    }

    /// The offers the engine holds for this step's candidates: one read of each model's cycle.
    private func readOffers(_ facts: TeachViewFacts) async -> [TeachTableFacts.Offer] {
        let api = library.trainedModelsStore.client.api
        var found: [TeachTableFacts.Offer] = []
        for model in Set(facts.lines.last?.points.map(\.model) ?? []) {
            guard case .ok(let cycle) = try? await api.trainedModelCycleApiTrainingCycleGet(query: .init(model: model)),
                  let json = try? cycle.body.json,
                  let offer = ModelCycleFacts(answer: json, readAt: Date())?.offer, offer.stepId == facts.stepId else { continue }
            found.append(.init(stepId: offer.stepId, model: offer.model, words: offer.words))
        }
        return found
    }

    /// The package's facts read the engine's JSON as a dictionary; the generated types encode back to it.
    private static func object<T: Encodable>(_ value: T) throws -> [String: Any] {
        let data = try JSONEncoder().encode(value)
        guard let object = try JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            throw CocoaError(.coderReadCorrupt)
        }
        return object
    }

    private func load() async {
        let api = library.trainedModelsStore.client.api
        do {
            guard case .ok(let tree) = try await api.trainingTreeApiTrainingTreeGet() else {
                note = "Could not read the project's training tree."
                return
            }
            let treeJSON = try Self.object(try tree.body.json)
            guard let probe = TeachViewFacts(tree: treeJSON, trend: nil, stepName: stepName) else {
                note = "This step is not in the project's training tree."
                return
            }
            guard case .ok(let trend) = try await api.stepTrendApiTrainingStepsStepIdTrendGet(path: .init(stepId: probe.stepId)) else {
                facts = probe
                note = "Could not read this step's trend."
                return
            }
            let trendJSON = try Self.object(try trend.body.json)
            let full = TeachViewFacts(tree: treeJSON, trend: trendJSON, stepName: stepName) ?? probe
            offers = await readOffers(full)
            canSwitchBack = await readCanSwitchBack(full.stepId)
            facts = full
            note = nil
        } catch {
            if error.isCancellationError { return }
            note = "Could not read the step's evaluations: \(error.localizedDescription)"
        }
    }
}

#Preview("The Teach view with no engine") {
    RecipesTeachView(library: LibraryPreviewFixtures.library, stepName: "Read Each Line")
        .frame(width: 520, height: 420)
}
#endif
