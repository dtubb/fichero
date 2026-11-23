import FicheroAPIClient
import Foundation
import OpenAPIRuntime

extension RecipeSetupStore {
    func rememberOverrides(from recipeJSON: Data) {
        // `"overrides": null` arrives as NSNull, and `data(withJSONObject:)` RAISES an Objective-C
        // exception on a non-collection, which `try?` cannot catch: it ended the process.
        guard let object = try? JSONSerialization.jsonObject(with: recipeJSON) as? [String: Any],
              let overrides = object["overrides"], JSONSerialization.isValidJSONObject(overrides) else {
            return
        }
        savedRecipeOverrides = try? JSONSerialization.data(withJSONObject: overrides)
    }

    /// The recipe as saved: the one on screen, with the engine's overrides kept.
    func recipePayload(_ recipe: Components.Schemas.AssembledRecipe) throws
        -> Components.Schemas.ProjectSetup.RecipePayload {
        var object = (try JSONSerialization.jsonObject(with: JSONEncoder().encode(recipe)) as? [String: Any]) ?? [:]
        if object["overrides"] == nil, let kept = savedRecipeOverrides,
           let overrides = try? JSONSerialization.jsonObject(with: kept) {
            object["overrides"] = overrides
        }
        return try JSONDecoder().decode(Components.Schemas.ProjectSetup.RecipePayload.self,
                                        from: JSONSerialization.data(withJSONObject: object))
    }

    /// The recipe the engine saved after a change it made itself (Use This): each step it
    /// changed replaces the step with its id, in place, so only that row redraws; its overrides
    /// are kept for the next save.
    func adoptEngineRecipe(_ recipeJSON: Data) {
        rememberOverrides(from: recipeJSON)
        let saved: Components.Schemas.AssembledRecipe
        do {
            saved = try JSONDecoder().decode(Components.Schemas.AssembledRecipe.self, from: recipeJSON)
        } catch {
            NSLog("Fichero: reading the recipe the engine saved failed: %@", String(describing: error))
            errorMessage = "Could not read the recipe the engine saved: \(error.inWords)"
            return
        }
        guard let current = recipe else {
            recipe = saved
            return
        }
        for step in saved.steps {
            if let index = current.steps.firstIndex(where: { $0.id == step.id }), current.steps[index] != step {
                recipe?.steps[index] = step
            }
        }
        // A recipe proposed for the project carries its overrides; the engine's newer ones replace
        // them, so the next save does not send back the list from before this change.
        if current.overrides != saved.overrides {
            recipe?.overrides = saved.overrides
        }
    }

    var currentAnswers: RecipeSetupAnswers {
        RecipeSetupAnswers(purposes: purposes, jobs: addedJobs, languages: languages, scripts: scripts,
                           directions: directions, materials: materials, pages: pages,
                           cloudAllowed: cloudAnswered ? cloudAllowed : nil, ingestMode: wayIn.savedName,
                           layers: layers, automatic: automatic, jobAnswers: jobAnswers,
                           jobAnswersByFolder: jobAnswersByFolder, removedJobs: removedJobs,
                           period: period, hands: hands, place: place,
                           hfSpendCapUsd: spendCapUsd, cloudSpendCapUsd: cloudSpendCapUsd,
                           cloudProjectCapUsd: cloudProjectCapUsd, cloudDailyCapUsd: cloudDailyCapUsd,
                           copiesMayStayOnCluster: copiesMayStay, condition: conditions,
                           how: how.isEmpty ? nil : how)
    }

    /// Setup's answers over the saved ones: a field setup asks about takes setup's value; any
    /// other field the engine saved stays as it was (`source.onboard.add-layer`). The old
    /// single `purpose` and `material` give way to the lists.
    func answersToSave() throws -> Data {
        var merged = (savedAnswers.flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [String: Any]) ?? [:]
        merged.removeValue(forKey: "purpose")
        merged.removeValue(forKey: "material")
        let current = try JSONSerialization.jsonObject(with: JSONEncoder().encode(currentAnswers)) as? [String: Any] ?? [:]
        merged.merge(current) { _, new in new }
        return try JSONSerialization.data(withJSONObject: merged)
    }

    func apply(_ saved: RecipeSetupAnswers) {
        applyMaterial(saved)
        applyHowAndPlaces(saved)
        applyCaps(saved)
        if let value = saved.ingestMode {
            // The engine's ingest modes are lowercase; the app's enum is upper.
            // An unknown mode is an error, never a silent fallback to link.
            guard let way = SetupWayIn(savedName: value) else {
                errorMessage = "This project's saved import choice “\(value)” is not one Fichero knows"
                return
            }
            wayIn = way
        }
    }

    /// What the pages are: purposes, jobs, languages, scripts, material, condition.
    func applyMaterial(_ saved: RecipeSetupAnswers) {
        // A project saved before 2026-10-05 holds one purpose and one material: a list of one.
        if let value = saved.purposes ?? saved.purpose.map({ [$0] }) {
            purposes = value.filter { $0 != "not-sure" }
        }
        if let value = saved.jobs { addedJobs = value }
        if let value = saved.removedJobs { removedJobs = value }
        if let value = saved.languages { languages = value }
        layers = saved.layers ?? []
        if let value = saved.scripts { scripts = value }
        if let value = saved.directions { directions = value }
        if let value = saved.materials ?? saved.material.map({ [$0] }), !value.isEmpty { materials = value }
        if let value = saved.pages { pages = value }
        if let value = saved.condition { conditions = value }
    }

    /// How the work runs and where, and what each stage asks.
    func applyHowAndPlaces(_ saved: RecipeSetupAnswers) {
        if let value = saved.how {
            how = value
            howMattersByHand = value.matters != nil
        }
        if let value = saved.cloudAllowed {
            cloudAllowed = value
            cloudAnswered = true
        }
        if let value = saved.automatic { automatic = value }
        if let value = saved.jobAnswers { jobAnswers = value }
        jobAnswersByFolder = saved.jobAnswersByFolder ?? [:]
        if let value = saved.period { period = value }
        if let value = saved.hands { hands = value }
        if let value = saved.place { place = value }
    }

    func applyCaps(_ saved: RecipeSetupAnswers) {
        spendCapUsd = saved.hfSpendCapUsd
        cloudSpendCapUsd = saved.cloudSpendCapUsd
        cloudProjectCapUsd = saved.cloudProjectCapUsd
        cloudDailyCapUsd = saved.cloudDailyCapUsd
        copiesMayStay = saved.copiesMayStayOnCluster
    }
}
