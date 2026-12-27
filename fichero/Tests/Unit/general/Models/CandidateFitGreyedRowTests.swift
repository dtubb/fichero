@testable import Fichero
import FicheroAPIClient
import FicheroCore
import Foundation
import SwiftUI
import Testing

/// #5641: each MLX candidate says whether it fits this Mac ("fits", "tight", "won't fit") with the engine's reason,
/// and names a smaller build of the same model when it won't. What breaks without these: a model that won't fit is
/// offered (or hidden), the reason is lost, or Use <name> instead points at a card the list does not hold.
@MainActor
@Suite("A candidate's greyed row (#5641)")
struct CandidateFitGreyedRowTests {
    private static func candidate(_ id: String, _ name: String, fit: String? = nil, chosen: Bool = false) -> String {
        """
        {"id":"\(id)","name":"\(name)","source":"hugging-face","offered_because":"","pin":{},"jobs":["read-a-line"],
         "open_licence":true,"size":"4 GB","measured":"","in_recipe_rules":true,"runs_where":"this_mac",
         "availability":"download","availability_words":"Download (4 GB)","chosen":\(chosen)\(fit.map { ",\"fit\":\($0)" } ?? "")}
        """
    }

    private static func list(_ items: String...) throws -> [Components.Schemas.ModelCandidate] {
        try JSONDecoder().decode([Components.Schemas.ModelCandidate].self, from: Data("[\(items.joined(separator: ","))]".utf8))
    }

    private static let big = candidate(
        "mlx:hf/mlx-community/Qwen2.5-VL-7B-Instruct-8bit@main", "Qwen2.5-VL 7B (8-bit)",
        fit: #"{"word":"won't fit","reason":"needs 11.2 GB with an 8,192-token context; this Mac has 8 GB","#
            + #""smaller":"Qwen2.5-VL 3B (4-bit)"}"#
    )
    private static let small = candidate(
        "mlx:hf/mlx-community/Qwen2.5-VL-3B-Instruct-4bit@main", "Qwen2.5-VL 3B (4-bit)",
        fit: #"{"word":"fits","reason":"needs 3.1 GB of this Mac's 8 GB"}"#
    )

    @Test("a model that won't fit is greyed, not hidden: it cannot be ticked or used, and stays in the list")
    func greyedRow() throws {
        let candidates = try Self.list(Self.big, Self.small)
        #expect(!StageCandidateChooser.canTick(candidates[0], chosen: [], in: candidates))
        #expect(StageCandidateChooser.canTick(candidates[1], chosen: [], in: candidates))
        // Ticked before the fit was known: it can still be unticked.
        #expect(StageCandidateChooser.canTick(candidates[0], chosen: [candidates[0].id], in: candidates))
        #expect(ModelFinderCard.wontFit(candidates[0], in: candidates))
        #expect(!ModelFinderCard.wontFit(candidates[1], in: candidates))
        #expect(CandidateFitLabel.tint(.wontFit) == .secondary)
        #expect(CandidateFitLabel.tint(.tight) == .orange)
    }
}
