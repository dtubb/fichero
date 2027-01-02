import FicheroCore
import SwiftUI

/// A line's versions under its disclosure triangle (`source.editor.reader-line-discloses-its-versions`, #6492): each
/// reading says who made it, what it is and when; one made from or correcting another sits under it. Reading only;
/// choosing which counts stays in the Inspector.
struct ReaderLineVersions: View {
    let roots: [ReadingTree]
    /// The reading that counts, checked.
    let countingId: String?
    /// Retracted readings (shown only with "Show Withdrawn Readings"): struck through.
    var withdrawn: Set<String> = []

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            ForEach(Self.flattened(roots)) { row in
                versionRow(row.tree.reading).padding(.leading, CGFloat(row.depth) * 16)
            }
        }
    }

    private func versionRow(_ reading: InspectorText.Reading) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            Image(systemName: reading.id == countingId ? "checkmark" : "circle.fill")
                .font(reading.id == countingId ? .caption : .system(.caption2).weight(.ultraLight))
                .foregroundStyle(reading.id == countingId ? AnyShapeStyle(Color.accentColor) : AnyShapeStyle(.tertiary))
                .accessibilityLabel(reading.id == countingId ? "Counts" : "")
            VStack(alignment: .leading, spacing: 1) {
                Text(reading.content).font(.callout).textSelection(.enabled)
                    .strikethrough(withdrawn.contains(reading.id))
                    .foregroundStyle(withdrawn.contains(reading.id) ? AnyShapeStyle(.secondary) : AnyShapeStyle(.primary))
                Text(Self.caption(reading) + (withdrawn.contains(reading.id) ? " · withdrawn" : ""))
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
    }

    /// "Transcription, modernised · gemini-3-flash via OpenRouter · Jan 3, 2:05 PM".
    static func caption(_ reading: InspectorText.Reading) -> String {
        let what = ([reading.kind] + [reading.level].compactMap { $0 })
            .map { $0.replacingOccurrences(of: "_", with: " ") }
            .joined(separator: ", ")
        let who = reading.whoRead ?? reading.author ?? RunNameMaker.words(kind: reading.maker)
        let when = reading.createdAt.map { RunNameDate.text($0) }
        return ([what.prefix(1).uppercased() + what.dropFirst(), who] + [when].compactMap { $0 }).joined(separator: " · ")
    }

    struct Row: Identifiable {
        let tree: ReadingTree
        let depth: Int
        var id: String { tree.id }
    }

    /// Depth-first, so the rows read top to bottom as the tree does.
    static func flattened(_ roots: [ReadingTree], depth: Int = 0) -> [Row] {
        roots.flatMap { [Row(tree: $0, depth: depth)] + flattened($0.children, depth: depth + 1) }
    }
}

/// The triangle that opens a line's versions. A click opens this line; ⌥-click opens or closes every line.
struct ReaderVersionsTriangle: View {
    @Binding var own: (open: Bool, stamp: Int)?
    let count: Int

    @Environment(WindowState.self) private var windowState: WindowState?
    /// ⌥ held? Tracked via `onModifierKeysChanged`, which is macOS-only: on iOS ⌥-click opens just the one line.
    @State private var optionHeld = false

    var isOpen: Bool { Self.isOpen(own: own, allOpen: windowState?.readerVersionsAllOpen ?? false,
                                   stamp: windowState?.readerVersionsStamp ?? 0) }

    /// A row's own click counts until the next ⌥-click.
    static func isOpen(own: (open: Bool, stamp: Int)?, allOpen: Bool, stamp: Int) -> Bool {
        if let own, own.stamp == stamp { return own.open }
        return allOpen
    }

    var body: some View {
        Button {
            let stamp = windowState?.readerVersionsStamp ?? 0
            if optionHeld, let windowState {
                windowState.readerVersionsAllOpen = !isOpen
                windowState.readerVersionsStamp += 1
            } else {
                withAnimation(.snappy(duration: 0.16)) { own = (!isOpen, stamp) }
            }
        } label: {
            Label("\(count) Versions", systemImage: "chevron.right")
                .labelStyle(.iconOnly)
                .rotationEffect(.degrees(isOpen ? 90 : 0))
                .font(.caption)
                .foregroundStyle(.secondary)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(isOpen ? "Hide this line's versions (⌥-click: every line)" : "Show this line's \(count) versions (⌥-click: every line)")
        .accessibilityLabel(isOpen ? "Hide \(count) versions" : "Show \(count) versions")
        #if os(macOS)
        .onModifierKeysChanged(mask: .option) { _, modifiers in optionHeld = modifiers.contains(.option) }
        #endif
    }
}

#if DEBUG
#Preview("A line's versions: a machine reading, the correction that counts under it, a withdrawn import") {
    let day = 86_400.0
    let machine = InspectorText.Reading(
        id: "r1", kind: "transcription", content: "Tlie qnick brown fox", maker: "workflow", author: nil, guideline: nil,
        pairId: nil, pairRole: nil, level: "diplomatic", producerModel: "google/gemini-3-flash", producerProvider: "openrouter",
        createdAt: Date(timeIntervalSinceNow: -2 * day)
    )
    let correction = InspectorText.Reading(
        id: "r2", kind: "transcription", content: "The quick brown fox", maker: "human", author: "dtubb", guideline: nil,
        pairId: nil, pairRole: nil, correctsId: "r1", level: "diplomatic", createdAt: Date(timeIntervalSinceNow: -day / 24)
    )
    let imported = InspectorText.Reading(
        id: "r0", kind: "transcription", content: "The quick brwn fox", maker: "import", author: nil, guideline: nil,
        pairId: nil, pairRole: nil, createdAt: Date(timeIntervalSinceNow: -5 * day)
    )
    let roots = ReadingTree.build([machine, correction, imported], retracted: ["r0"], showsWithdrawn: true)
    VStack(alignment: .leading, spacing: 8) {
        ReaderVersionsTriangle(own: .constant((open: true, stamp: 0)), count: ReaderLineVersions.flattened(roots).count)
        ReaderLineVersions(roots: roots, countingId: "r2", withdrawn: ["r0"])
    }
    .padding()
    .frame(width: 360)
}
#endif
