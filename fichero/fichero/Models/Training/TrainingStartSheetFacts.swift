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
