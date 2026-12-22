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
                cycleNotes[modelId] = "The engine did not accept this model id."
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
                cycleNotes[modelId] = "The engine did not accept this offer."
            case .undocumented(let code, let payload):
                cycleNotes[modelId] = await EngineErrorDetail.message(from: payload)
                    ?? "Could not take this model (HTTP \(code))."
            }
        } catch {
            cycleNotes[modelId] = "Could not take this model: \(error.localizedDescription)"
        }
    }

    /// Read one recipe step's training answer (`GET /api/training/step-answer`): readiness, or the engine's reason.
    func loadStepAnswer(_ step: String) async {
        do {
            switch try await client.api.trainingStepAnswerApiTrainingStepAnswerGet(query: .init(step: step)) {
            case .ok(let success):
                let answer = try success.body.json
                stepAnswers[step] = answer.refusal ?? answer.readiness
            case .unprocessableContent:
                stepAnswers[step] = "The engine did not accept this step."
            case .undocumented(let code, let payload):
                stepAnswers[step] = await EngineErrorDetail.message(from: payload)
                    ?? "Could not read this step's training answer (HTTP \(code))."
            }
        } catch {
            if error.isCancellationError { return }
            stepAnswers[step] = "Could not read this step's training answer: \(error.localizedDescription)"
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
                startSheetNotes[modelId] = "The engine did not accept this model's recipe or base model."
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

// Teach a model from the start sheet: start, watch, stop, score (`compute.tune.start`, #5941, #6588, #7819). The run is
// the engine's training job, started through the audited action the engine names for the recipe and the place, with
// the pages the model was taught on and kept back (its card's `trained_on` and `held_out`); watched through
// `GET /api/training/jobs/{id}`, whose job also shows in Activity; stopped through `POST .../cancel`; scored with the
// held-out score the engine writes on the landed model's card. The app keeps nothing of its own.

extension TrainedModelsStore {
    /// The start sheet's one read of a model's data: the pages it was taught on and the pages kept back as its test.
    struct TeachingData: Equatable {
        let teacher: String
        let base: String
        let scopeIds: [String]
        let heldOutIds: [String]
    }

    /// The chosen data for teaching this model again: its card's pages, its teacher and its base. Nil, with the
    /// reason, when the card names none.
    func teachingData(_ modelId: String) -> (data: TeachingData?, why: String?) {
        guard let node = models.first(where: { $0.id == modelId }), let base = node.base else {
            return (nil, "This model has no base model to train from.")
        }
        guard let teacher = node.teacher else { return (nil, "This model's card names no teacher.") }
        let card = inspected[modelId]?.card.additionalProperties.value ?? [:]
        let set = card["training_set"] as? [String: Any]
        let scope = set?["trained_on"] as? [String] ?? []
        guard !scope.isEmpty else { return (nil, "This model's card names no pages to teach from.") }
        let held = (card["held_out"] as? [[String: Any]] ?? []).compactMap { $0["document_id"] as? String }
        return (TeachingData(teacher: teacher, base: base, scopeIds: scope, heldOutIds: held), nil)
    }

    /// The action and params a Start at this place posts, or why it cannot: the person's yes for Hugging Face, an
    /// action the engine has, and a card that names its pages.
    private func startRequest(_ modelId: String, place: String, pagesMayLeave: Bool)
        -> (action: String, params: [String: (any Sendable)?])? {
        guard let node = models.first(where: { $0.id == modelId }) else { return nil }
        guard let action = TrainingRunFacts.startAction(recipe: node.kind, place: place) else {
            trainingNotes[modelId] = "Fichero cannot start this training at that place yet."
            return nil
        }
        let away = TrainingRunFacts.sendsPagesAway(place: place)
        guard !away || pagesMayLeave else {
            trainingNotes[modelId] = "The pages go to Hugging Face only after you say yes."
            return nil
        }
        let (taught, why) = teachingData(modelId)
        guard let taught else {
            trainingNotes[modelId] = why
            return nil
        }
        var params: [String: (any Sendable)?] = ["scope_ids": taught.scopeIds, "teacher": taught.teacher]
        if !taught.heldOutIds.isEmpty { params["held_out_ids"] = taught.heldOutIds }
        params[node.kind == "vision-lora" ? "base_repo" : "base"] = taught.base
        if away { params["pages_may_leave"] = true }
        return (action, params)
    }

    /// Start a run at one place of the sheet. The pages go to Hugging Face only when `pagesMayLeave` (the person's yes).
    func startTraining(_ modelId: String, place: String, pagesMayLeave: Bool) async {
        guard trainingRuns[modelId].map({ $0.isFinished }) ?? true else { return }
        await loadModel(modelId)  // the card holds the pages
        guard let (action, params) = startRequest(modelId, place: place, pagesMayLeave: pagesMayLeave) else { return }
        do {
            switch try await RecipeSetupStore.postTrainingStart(client, action: action, params: params) {
            case .started(let jobId):
                guard let jobId else {
                    trainingNotes[modelId] = "The engine started nothing: it named no job."
                    return
                }
                trainingRuns[modelId] = TrainingRunFacts(jobId: jobId, state: "waiting")
                trainingNotes[modelId] = nil
                await refreshTraining(modelId)
            case .refused(let detail):
                let why = detail ?? String(localized: "the engine refused it")
                trainingNotes[modelId] = String(localized: "Could not train: \(why)")
            case .failed(let why):
                trainingNotes[modelId] = String(localized: "Could not train: \(why)")
            }
        } catch {
            if error.isCancellationError { return }
            trainingNotes[modelId] = String(localized: "Could not train: \(error.localizedDescription)")
        }
    }

    /// Read the run's job once; a read that fails keeps the last answer and says why.
    func refreshTraining(_ modelId: String) async {
        guard let run = trainingRuns[modelId] else { return }
        do {
            switch try await client.api.trainingJobStatusApiTrainingJobsJobIdGet(path: .init(jobId: run.jobId)) {
            case .ok(let success):
                if let facts = TrainingRunFacts(answer: try success.body.json) { trainingRuns[modelId] = facts }
                trainingNotes[modelId] = nil
            case .notFound(let refused):
                trainingNotes[modelId] = try refused.body.json.detail.sentence
            case .unprocessableContent:
                trainingNotes[modelId] = "The engine did not accept this run's id."
            case .undocumented(let code, let payload):
                trainingNotes[modelId] = await EngineErrorDetail.message(from: payload)
                    ?? String(localized: "Could not read this run (HTTP \(code)).")
            }
        } catch {
            if error.isCancellationError { return }
            trainingNotes[modelId] = String(localized: "Could not read this run: \(error.localizedDescription)")
        }
    }

    /// Follow the run until it is finished, then, when it is done, until its score lands on the new model's card (the
    /// engine scores it on the held-out pages after landing) or `scoreReads` reads have passed.
    func watchTraining(_ modelId: String, every seconds: Double = 3, scoreReads: Int = 20) async {
        while let run = trainingRuns[modelId], !run.isFinished {
            try? await Task.sleep(for: .seconds(seconds))
            if Task.isCancelled { return }
            await refreshTraining(modelId)
        }
        guard trainingRuns[modelId]?.isDone == true else { return }
        for _ in 0..<scoreReads {
            await loadModels()
            if trainingScore(modelId) != nil || Task.isCancelled { return }
            try? await Task.sleep(for: .seconds(seconds))
        }
    }

    /// Stop the run: the engine cancels its job; the run is read again.
    func stopTraining(_ modelId: String) async {
        guard let run = trainingRuns[modelId], !run.isFinished else { return }
        do {
            switch try await client.api.cancelTrainingJobApiTrainingJobsJobIdCancelPost(path: .init(jobId: run.jobId)) {
            case .ok:
                await refreshTraining(modelId)
            case .notFound(let refused):
                trainingNotes[modelId] = try refused.body.json.detail.sentence
            case .unprocessableContent:
                trainingNotes[modelId] = "The engine did not accept this run's id."
            case .undocumented(let code, let payload):
                trainingNotes[modelId] = await EngineErrorDetail.message(from: payload)
                    ?? String(localized: "Could not stop this run (HTTP \(code)).")
            }
        } catch {
            if error.isCancellationError { return }
            trainingNotes[modelId] = String(localized: "Could not stop this run: \(error.localizedDescription)")
        }
    }

    /// The finished run's score on the held-out pages, as the landed model's card carries it; nil until it lands.
    func trainingScore(_ modelId: String) -> String? {
        guard let landed = trainingRuns[modelId]?.modelId,
              let scores = models.first(where: { $0.id == landed })?.scores,
              let data = try? JSONEncoder().encode(scores),
              let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let cer = json["cer"] as? [String: Any] else { return nil }
        return TrainingRunFacts.heldOutScore(
            cer: cer.mapValues { $0 as? Double }, pages: json["pages"] as? Int)
    }
}
