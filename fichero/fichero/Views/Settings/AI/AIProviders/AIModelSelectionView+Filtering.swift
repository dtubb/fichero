import SwiftUI

extension AIModelSelectionView {
    var filteredModels: [ModelInfo] {
        var result = models

        // Apply search filter
        if !searchText.isEmpty {
            result = result.filter {
                $0.modelId.localizedCaseInsensitiveContains(searchText) ||
                    $0.fullName.localizedCaseInsensitiveContains(searchText)
            }
        }

        // Apply capability filters
        if filters.visionOnly { result = result.filter { $0.supportsVision } }
        if filters.reasoningOnly { result = result.filter { $0.supportsReasoning } }
        if filters.toolsOnly { result = result.filter { $0.supportsFunctionCalling } }
        if filters.audioOnly { result = result.filter { $0.supportsAudioInput || $0.supportsAudioOutput } }
        if filters.pdfOnly { result = result.filter { $0.supportsPdfInput } }
        if filters.webSearchOnly { result = result.filter { $0.supportsWebSearch } }
        if filters.batchApiOnly { result = result.filter { $0.supportsBatchApi } }

        // Apply mode filters
        if filters.embeddingsOnly { result = result.filter { $0.mode == "embedding" } }
        if filters.imageGenOnly { result = result.filter { $0.mode == "image_generation" } }
        if filters.speechOnly { result = result.filter { $0.mode == "audio_speech" } }

        // Apply sorting
        switch sortOrder {
        case .recommended:
            result.sort { model1, model2 in
                if model1.isRecommended != model2.isRecommended {
                    return model1.isRecommended
                }
                let comparison = model1.modelId.localizedCaseInsensitiveCompare(model2.modelId)
                return comparison == .orderedAscending
            }
        case .name:
            result.sort { $0.modelId.localizedCaseInsensitiveCompare($1.modelId) == .orderedAscending }
        case .cheapest:
            result.sort {
                let cost0 = $0.inputCostPerMillion + $0.outputCostPerMillion
                let cost1 = $1.inputCostPerMillion + $1.outputCostPerMillion
                return cost0 < cost1
            }
        case .context:
            result.sort { ($0.maxInputTokens ?? 0) > ($1.maxInputTokens ?? 0) }
        }

        return result
    }

    /// Count of active filters
    var activeFilterCount: Int {
        var count = 0
        if filters.visionOnly { count += 1 }
        if filters.reasoningOnly { count += 1 }
        if filters.toolsOnly { count += 1 }
        if filters.audioOnly { count += 1 }
        if filters.pdfOnly { count += 1 }
        if filters.webSearchOnly { count += 1 }
        if filters.batchApiOnly { count += 1 }
        if filters.embeddingsOnly { count += 1 }
        if filters.imageGenOnly { count += 1 }
        if filters.speechOnly { count += 1 }
        return count
    }

    var hasActiveFilters: Bool { activeFilterCount > 0 }
}
