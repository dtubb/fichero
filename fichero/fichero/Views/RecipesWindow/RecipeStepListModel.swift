import Foundation

/// A recipe's steps in run order, apart from any view (`recipes-window.recipe.steps-in-order`): one row each with its
/// on or off, name, ingredients, model and place, and score, and under a step the sentence of any problem the recipe check
/// found. The sentences are the engine's: `AssembledRecipe.problems` (the recipe check, `unmet_inputs`) and each step's
/// own `problem`; the app works out no order or ingredient rule of its own.
enum RecipeStepListModel {
    struct Row: Identifiable, Equatable, Sendable {
        var id: String
        /// The step's place in run order; nil for a step switched off, which has none.
        var number: Int?
        var isOn: Bool
        var title: String
        var ingredients: String
        var modelAndPlace: String
        var score: String
        /// The sentences shown under the step: a missing ingredient or a refused order, then the step's own problem.
        var sentences: [String] = []
        /// Whether the switch can be turned off: false while a later step needs what this one gives.
        var canSwitchOff: Bool
    }

    /// What a step of the recipe gives the list.
    struct StepInput: Equatable, Sendable {
        var id: String
        var job: String
        var title: String
        var place: String?
        var problem: String?
        var canSwitchOff: Bool
    }

    /// What a step with no score says. Scores come from teaching (Stage 5); until a step has one it says so.
    static let notScored = "Not scored"

    /// The rows: the recipe's steps in run order, then the steps switched off (`removedJobs`, in the order given).
    /// `title` names a job for a row that has no step; `jobs` gives a job's `takes` for its ingredients.
    static func rows(steps: [StepInput],
                     removedJobs: [String], takes: (String) -> [String], title: (String) -> String,
                     problems: [String]) -> [Row] {
        var shown = steps.enumerated().map { index, step in
            var sentences = problems.compactMap { sentence(of: $0, forStep: index + 1) }
            if let own = step.problem { sentences.append(own) }
            return Row(id: step.id, number: index + 1, isOn: true, title: step.title,
                       ingredients: ingredients(takes(step.job)), modelAndPlace: step.place ?? "The project's choice",
                       score: notScored, sentences: sentences, canSwitchOff: step.canSwitchOff)
        }
        let present = Set(steps.map(\.job))
        shown += removedJobs.filter { !present.contains($0) }.map {
            Row(id: "off:\($0)", number: nil, isOn: false, title: title($0), ingredients: ingredients(takes($0)),
                modelAndPlace: "Switched off", score: notScored, canSwitchOff: true)
        }
        return shown
    }

    /// The check's problems that belong to no step ("The cloud spending cap is…", an unknown purpose): shown above the list.
    static func recipeSentences(_ problems: [String]) -> [String] {
        problems.filter { stepNumber(in: $0) == nil }
    }

    /// "Page image, then line readings or page reading": the kinds a step takes, in words. "Nothing" when it takes none.
    static func ingredients(_ takes: [String]) -> String {
        guard !takes.isEmpty else { return "None" }
        return takes.map { kind in
            let words = kind.split(separator: "|").map { $0.replacingOccurrences(of: "_", with: " ") }.joined(separator: " or ")
            return words.prefix(1).uppercased() + words.dropFirst()
        }.joined(separator: ", ")
    }

    /// "step 6 (Translate) needs a reading, which no earlier step gives" as "Step 6 needs a reading, which no earlier step gives."
    /// when it names `number`; nil for any other step's problem.
    static func sentence(of problem: String, forStep number: Int) -> String? {
        guard stepNumber(in: problem) == number else { return nil }
        let rest = problem.replacingOccurrences(of: #"^step \d+( \([^)]*\))?"#, with: "", options: .regularExpression)
        let sentence = "Step \(number)" + rest
        return sentence.hasSuffix(".") ? sentence : sentence + "."
    }

    private static func stepNumber(in problem: String) -> Int? {
        guard let match = problem.range(of: #"^step \d+"#, options: .regularExpression) else { return nil }
        return Int(problem[match].dropFirst(5))
    }
}
