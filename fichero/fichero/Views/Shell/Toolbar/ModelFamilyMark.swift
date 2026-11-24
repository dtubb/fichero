import SwiftUI

/// A model family as a compact mark: Apple's own glyph where one exists, a
/// coloured monogram everywhere else. The COLOUR carries the family (Claude
/// rust, Gemini blue, OpenAI green...), so the mark stays legible even when
/// two families share an initial.
struct ModelFamilyMark: View {
    let model: String
    let provider: String
    /// Edge of the square the mark occupies. The toolbar chip wants a
    /// standard toolbar glyph (`ToolbarMetrics.glyphSide`); the workflow
    /// sentence's lozenges are 10pt type, where even that would set the line
    /// height on its own — so the mark scales rather than the sentence
    /// growing around it. The default is the toolbar's.
    var side: CGFloat = ToolbarMetrics.glyphSide

    /// The bundled provider logos Settings already ships
    /// (Resources/Assets.xcassets/Providers/*) — matched on the MODEL first,
    /// because through OpenRouter the model's family is what the user thinks
    /// of as "the model", and the router is plumbing.
    private var logoAsset: String? {
        let haystack = "\(provider)/\(model)".lowercased()
        let table: [(needle: String, asset: String)] = [
            ("claude", "Providers/Anthropic"), ("anthropic", "Providers/Anthropic"),
            ("gemini", "Providers/GoogleAI"), ("google", "Providers/GoogleAI"),
            ("gpt", "Providers/OpenAI"), ("openai", "Providers/OpenAI"),
            ("mistral", "Providers/MistralAI"),
            ("qwen", "Providers/DashScope"),
            ("deepseek", "Providers/DeepSeek"),
            ("grok", "Providers/xAI"),
            ("groq", "Providers/Groq"),
            ("ollama", "Providers/Ollama"),
            ("lmstudio", "Providers/LMStudio"), ("lm-studio", "Providers/LMStudio"),
            ("openrouter", "Providers/OpenRouter")
        ]
        return table.first { haystack.contains($0.needle) }?.asset
    }

    /// True when the call is ROUTED: the provider is a router (OpenRouter)
    /// while the model belongs to another family — the case Daniel wants
    /// visible at a glance ("we're showing google — could we indicate
    /// OpenRouter + Google", 2026-08-29). Shown as a small router badge on
    /// the family logo's corner.
    private var isRouted: Bool {
        provider.lowercased().contains("openrouter")
            && !model.lowercased().contains("openrouter")
    }

    var body: some View {
        let haystack = "\(provider)/\(model)".lowercased()
        if haystack.contains("apple") {
            Image(systemName: "apple.logo")
                .font(.system(size: side * 0.6))
                .frame(width: side, height: side)
        } else if let logoAsset {
            Image(logoAsset)
                .resizable()
                .aspectRatio(contentMode: .fit)
                // 0.62, not 0.9 (Daniel, 2026-09-03: "still giant"). The
                // frame was already toolbar-sized; the INK wasn't — a logo
                // asset fills its square edge-to-edge while an SF symbol
                // inks ~60% of its frame, so at equal frames the logo read
                // half-again bigger than its neighbours. Match the symbol
                // ink ratio; the full `side` square stays the hit target.
                .frame(width: side * 0.62, height: side * 0.62)
                .frame(width: side, height: side)
                .overlay(alignment: .bottomTrailing) {
                    if isRouted {
                        Image("Providers/OpenRouter")
                            .resizable()
                            .aspectRatio(contentMode: .fit)
                            .frame(width: side * 0.45, height: side * 0.45)
                            .padding(1)
                            .background(.background, in: Circle())
                            .offset(x: side * 0.15, y: side * 0.15)
                    }
                }
        } else {
            // A family with no bundled logo still gets a mark: its initial in
            // a quiet circle. This is what lets logo-first survive providers
            // that ship no logo.
            Text(model.isEmpty ? "?" : String(model.prefix(1)).uppercased())
                .font(.system(size: side * 0.55, weight: .bold, design: .rounded))
                .foregroundStyle(.secondary)
                .frame(width: side, height: side)
                .background(.quaternary.opacity(0.5), in: Circle())
        }
    }
}
