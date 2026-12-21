import Foundation

/// What the start sheet says, worded from one answer of `GET /api/training/start-sheet`
/// (`compute.tune.start-sheet`, #5440): the recipe, the base model, the set's size, and each place a run could go with
/// the time and cost of this project's newest finished training there. A place it never trained at reads
/// `notMeasured`, never a figure. Pure.
struct TrainingStartSheetFacts: Equatable {
    struct Place: Equatable, Identifiable {
        let id: String
        let name: String
        let time: String
        let cost: String
        let allowed: Bool
        /// Why pages may not go there, in the engine's words; nil when allowed.
        let refusal: String?
    }

    static let notMeasured = "Not measured yet"

    let recipe: String
    let baseModel: String
    let setSize: String
    let places: [Place]

    /// From the engine's answer as the generated client decoded it, read by its wire names.
    init?<Answer: Encodable>(answer: Answer) {
        guard let data = try? JSONEncoder().encode(answer),
              let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        self.init(json: json)
    }

    init?(json: [String: Any]) {
        guard let recipe = json["recipe"] as? String, let baseModel = json["base_model"] as? String,
              let places = json["places"] as? [[String: Any]] else { return nil }
        self.recipe = recipe
        self.baseModel = baseModel
        setSize = ModelCycleFacts.setSize(json["set"] as? [String: Any])
        self.places = places.compactMap { place in
            guard let id = place["place"] as? String, let name = place["label"] as? String else { return nil }
            return Place(
                id: id, name: name,
                time: (place["minutes"] as? Double).map(Self.time) ?? Self.notMeasured,
                cost: (place["cost_usd"] as? Double).map { $0.formatted(.currency(code: "USD")) } ?? Self.notMeasured,
                allowed: place["allowed"] as? Bool ?? false,
                refusal: place["refusal"] as? String
            )
        }
    }

    /// Minutes as hours and minutes, in the person's language.
    static func time(minutes: Double) -> String {
        Duration.seconds(minutes * 60).formatted(.units(allowed: [.hours, .minutes], width: .wide))
    }
}

extension TrainingStartSheetFacts {
    /// A training run started from the start sheet, worded from one answer of `GET /api/training/jobs/{id}`
    /// (`compute.tune.start`, #5941, #6588, #7819): its state, the phase it is in and the engine's reason, and, once it
    /// is done, the id of the model it landed. The run's score on the held-out pages is the model's own, read from its
    /// card (`heldOutScore`), never worked out here. Pure.
    struct Run: Equatable {
        let jobId: String
        let state: String
        let phase: String?
        let reason: String?
        /// The landed model: a Kraken reader's `reader_id`, a vision model's `model_id`.
        let modelId: String?

        /// The engine's states for a run that will not change again.
        var isFinished: Bool { ["done", "failed", "cancelled"].contains(state) }
        var isDone: Bool { state == "done" }

        /// The line the sheet shows under the run: the engine's own words when it has some, else the state.
        var words: String { reason ?? phase ?? state }

        init(jobId: String, state: String, phase: String? = nil, reason: String? = nil, modelId: String? = nil) {
            self.jobId = jobId
            self.state = state
            self.phase = phase
            self.reason = reason
            self.modelId = modelId
        }

        /// From the engine's answer as the generated client decoded it, read by its wire names.
        init?<Answer: Encodable>(answer: Answer) {
            guard let data = try? JSONEncoder().encode(answer),
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
            self.init(json: json)
        }

        init?(json: [String: Any]) {
            guard let jobId = json["job_id"] as? String, let state = json["state"] as? String else { return nil }
            self.init(jobId: jobId, state: state, phase: json["phase"] as? String, reason: json["reason"] as? String,
                      modelId: (json["reader_id"] as? String) ?? (json["model_id"] as? String))
        }

        /// The engine's action that starts a run of this recipe at this place, or nil when no action does (the cluster has
        /// none yet, and a vision model does not train on this Mac): the sheet offers no button then.
        static func startAction(recipe: String, place: String) -> String? {
            switch (recipe, place) {
            case ("kraken-reader", "this-mac"): return "training.start_here"
            case ("kraken-reader", "huggingface"): return "training.start"
            case ("vision-lora", "huggingface"): return "training.start_vision_lora"
            default: return nil
            }
        }

        /// Pages go to Hugging Face only after the person's yes on the sheet.
        static func sendsPagesAway(place: String) -> Bool { place == "huggingface" }

        /// Start, watch, stop and score are shown on the dev tier only.
        static func isShown(on tier: FeatureTier) -> Bool { tier == .dev }

        /// The model's score on the held-out pages, worded: the error rate under each normalisation policy and the number
        /// of pages it was measured on; "Not measured yet" until the engine's evaluation lands on its card.
        static func heldOutScore(cer: [String: Double?]?, pages: Int?) -> String {
            guard let cer, let pages else { return TrainingStartSheetFacts.notMeasured }
            let figures = cer.keys.sorted().compactMap { policy in
                (cer[policy] ?? nil).map { String(localized: "\(policy) \(ModelNodeFacts.percent($0))") }
            }
            guard !figures.isEmpty else { return TrainingStartSheetFacts.notMeasured }
            let list = figures.formatted(.list(type: .and, width: .narrow))
            return pages == 1
                ? String(localized: "Error on 1 held-out page: \(list)")
                : String(localized: "Error on \(pages) held-out pages: \(list)")
        }
    }
}

typealias TrainingRunFacts = TrainingStartSheetFacts.Run
