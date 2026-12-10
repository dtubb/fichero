import FicheroAPIClient
import Foundation
import OpenAPIRuntime

// A trained model's cycle and its start sheet (#5941, #5440; `compute.tune.loop-is-one-visible-cycle`,
// `compute.tune.start-sheet`): each one answer of the engine's, read through the generated client and kept worded
// (`ModelCycleFacts`, `TrainingStartSheetFacts`). A read that fails keeps the last answer and says why.

extension TrainedModelsStore {
    /// Read one model's cycle; replaces only that model's entry.
    func loadCycle(_ modelId: String) async {
        do {
            switch try await client.api.trainedModelCycleApiTrainingCycleGet(query: .init(model: modelId)) {
            case .ok(let success):
                cycles[modelId] = ModelCycleFacts(answer: try success.body.json, readAt: Date())
                cycleNotes[modelId] = nil
            case .unprocessableContent:
                cycleNotes[modelId] = "Fichero Server did not accept this model id."
            case .undocumented(let code, let payload):
                cycleNotes[modelId] = await EngineErrorDetail.message(from: payload)
                    ?? "Could not read this model's cycle (HTTP \(code))."
            }
        } catch {
            if error.isCancellationError { return }
            cycleNotes[modelId] = "Could not read this model's cycle: \(error.localizedDescription)"
        }
    }

    /// Take It: the offered model becomes its step's reader and the recipe's version goes up by one (the engine's
    /// `POST /api/training/offers/take`); the cycle is then read again, so the offer is gone from the section.
    func takeOffer(_ modelId: String) async {
        guard let offer = cycles[modelId]?.offer, !takingOffer.contains(modelId) else { return }
        takingOffer.insert(modelId)
        defer { takingOffer.remove(modelId) }
        do {
            switch try await client.api.takeTrainedModelOfferApiTrainingOffersTakePost(
                body: .json(.init(stepId: offer.stepId, model: offer.model))
            ) {
            case .ok:
                await loadCycle(modelId)
            case .unprocessableContent:
                cycleNotes[modelId] = "Fichero Server did not accept this offer."
            case .undocumented(let code, let payload):
                cycleNotes[modelId] = await EngineErrorDetail.message(from: payload)
                    ?? "Could not take this model (HTTP \(code))."
            }
        } catch {
            cycleNotes[modelId] = "Could not take this model: \(error.localizedDescription)"
        }
    }

    /// Read the start sheet for training again from this model: its kind as the recipe, its base model and its
    /// training set's size, as its node lists them. Nothing is started.
    func loadStartSheet(_ modelId: String) async {
        guard let model = models.first(where: { $0.id == modelId }), let base = model.base else {
            startSheetNotes[modelId] = "This model has no base model to train from."
            return
        }
        let set = model.trainingSet?.additionalProperties
        do {
            switch try await client.api.trainingStartSheetApiTrainingStartSheetGet(query: .init(
                recipe: model.kind, baseModel: base, pages: set?.int(forKey: "pages"), lines: set?.int(forKey: "lines")
            )) {
            case .ok(let success):
                startSheets[modelId] = TrainingStartSheetFacts(answer: try success.body.json)
                startSheetNotes[modelId] = nil
            case .unprocessableContent:
                startSheetNotes[modelId] = "Fichero Server did not accept this model's recipe or base model."
            case .undocumented(let code, let payload):
                startSheetNotes[modelId] = await EngineErrorDetail.message(from: payload)
                    ?? "Could not read where this model can train (HTTP \(code))."
            }
        } catch {
            if error.isCancellationError { return }
            startSheetNotes[modelId] = "Could not read where this model can train: \(error.localizedDescription)"
        }
    }
}
