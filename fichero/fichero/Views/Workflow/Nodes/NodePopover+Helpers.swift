import SwiftUI

extension NodePopover {
    // MARK: - Helpers

    private var toolUsesLLM: Bool {
        node.usesLLM
    }

    /// All vision category tools that require vision-capable models
    private static let visionTools: Set<String> = [
        "transcribe", "describe", "analyze", "caption", "classify",
        "objects", "handwriting", "table_extract", "colors", "faces",
        "scene", "tags", "layout", "safety", "quality", "style",
        "extract", "diagram", "compare", "similarity"
    ]

    /// Tools that require vision-capable models
    private var toolRequiresVision: Bool {
        Self.visionTools.contains(node.tool)
    }

    /// Tools that support Apple Vision (on-device OCR) - only transcribe currently
    private static let appleVisionTools: Set<String> = ["transcribe"]

    /// Whether this tool supports switching between Apple Vision and LLM
    private var toolSupportsAppleVision: Bool {
        Self.appleVisionTools.contains(node.tool)
    }

    /// Whether to show the provider/model section
    private var shouldShowProviderSection: Bool {
        // Always show for Apple Vision tools (provider selector includes Apple Vision option)
        if toolSupportsAppleVision {
            return true
        }
        // For other vision tools (LLM-only), always show if it's a vision tool
        if toolRequiresVision {
            return true
        }
        // For non-vision tools, show if tool uses LLM
        return toolUsesLLM
    }
}
