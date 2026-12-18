import SwiftUI

/// The Inspector's Edit… (#5201): the counting reading, edited in place and saved as a correction of it.
/// The Inspector twin of typing in the Reader -- the SAME message (`ReaderTextEdit.Message.edited`,
/// `basedOn` the reading shown) through the SAME runner (`ReaderTextEditRunner`), so the same
/// `representation.create`, the same stale check (another reading counts now: nothing is written) and ⌘Z.
enum InspectorReadingEdit {
    /// How the field lays out, from the segment's resolved direction (the engine's cascade).
    enum Layout: Equatable {
        case horizontal(rightToLeft: Bool)
        case vertical
    }

    static func layout(direction: String?) -> Layout {
        switch direction {
        case _ where SegmentLabel.isVertical(direction): .vertical
        case "rtl": .horizontal(rightToLeft: true)
        default: .horizontal(rightToLeft: false)
        }
    }

    /// How tall the reading field is: the space the Inspector's pane gives it, less what shares the pane with it
    /// (the section above), never under `minimumFieldHeight`. It follows the container, so a
    /// short reading no longer sits in a four-line box with its own scrollbar while the pane below is empty (#6449).
    static let minimumFieldHeight: CGFloat = 120
    static let reservedBesideField: CGFloat = 96

    static func fieldHeight(container: CGFloat) -> CGFloat {
        max(minimumFieldHeight, container - reservedBesideField)
    }

    /// The Reader's own message for a typed line: the new text, correcting the reading shown. A segment
    /// no reading counts for yet (`reading` nil) gets a first reading, correcting nothing.
    static func message(documentId: String, segmentId: String, text: String, editing reading: InspectorText.Reading?)
        -> ReaderTextEdit.Message {
        .edited(pageId: documentId, segmentId: segmentId, text: text, basedOn: reading?.id)
    }

    /// THE save of a person's typed reading of one segment: the Inspector's Edit… and the Reader's Lines
    /// row (#5414) both call it, so both are the Reader's `representation.create` through
    /// `ReaderTextEditRunner` -- the same stale check and ⌘Z. Unchanged words write nothing. Answers why
    /// nothing was written (`ReaderTextEditRunner.staleProblem` when another reading counts now), or nil.
    static func save(
        _ words: String, documentId: String, segmentId: String, editing reading: InspectorText.Reading?,
        runner: ReaderTextEditRunner
    ) async -> String? {
        let text = words.trimmingCharacters(in: .whitespacesAndNewlines)
        guard text != (reading?.content ?? "") else { return nil }
        let answer = await runner.apply(message(documentId: documentId, segmentId: segmentId, text: text, editing: reading))
        return answer?.problem
    }

    /// What the Inspector says when the edit did not land.
    static func note(for problem: String) -> String {
        problem == ReaderTextEditRunner.staleProblem
            ? "Another reading counts now, so yours was not saved. The Text shows what counts; edit it again."
            : "Not saved: \(problem)"
    }
}

/// The field itself, laid out in the segment's direction. No Save or Cancel button: typing autosaves (`typed`, the
/// owner debounces it), focus leaving commits, Escape cancels.
struct InspectorReadingEditor: View {
    @Binding var text: String
    let layout: InspectorReadingEdit.Layout
    /// The words changed: the owner schedules the autosave.
    let typed: () -> Void
    /// Focus left the field: save now and close.
    let commit: () -> Void
    /// Escape: drop what was typed since the last save and close.
    let cancel: () -> Void
    @FocusState private var focused: Bool

    var body: some View {
        field
            .onChange(of: text) { typed() }
    }

    @ViewBuilder
    private var field: some View {
        switch layout {
        case .vertical:
            #if os(macOS)
            VerticalTextEditor(text: $text, onCommit: commit, onCancel: cancel)
                .frame(minWidth: 60, maxWidth: .infinity)
                .containerRelativeFrame(.vertical) { height, _ in InspectorReadingEdit.fieldHeight(container: height) }
                .accessibilityLabel("Reading, top to bottom")
            #else
            horizontalField(rightToLeft: false)
            #endif
        case .horizontal(let rightToLeft):
            horizontalField(rightToLeft: rightToLeft)
        }
    }

    private func horizontalField(rightToLeft: Bool) -> some View {
        TextEditor(text: $text)
            .font(BundledFonts.shared.font(.body))
            .multilineTextAlignment(rightToLeft ? .trailing : .leading)
            .environment(\.layoutDirection, rightToLeft ? .rightToLeft : .leftToRight)
            .scrollContentBackground(.hidden)
            .padding(4)
            .background(Color(platformColor: .textBackgroundColor), in: RoundedRectangle(cornerRadius: 6))
            .overlay(RoundedRectangle(cornerRadius: 6).stroke(.separator))
            .accessibilityLabel("Reading")
            .focused($focused)
            .onChange(of: focused) { _, now in if !now { commit() } }
            #if os(macOS)
            .onExitCommand(perform: cancel)
            #endif
            .containerRelativeFrame(.vertical) { height, _ in InspectorReadingEdit.fieldHeight(container: height) }
    }
}

#if os(macOS)
/// A text editor whose lines run top to bottom (vertical Han, Mongolian): AppKit's vertical layout
/// orientation, which SwiftUI's fields do not offer.
struct VerticalTextEditor: NSViewRepresentable {
    @Binding var text: String
    /// The words' point size; 0 is the body style's own. The Reader's Lines mode zooms it (#5414).
    var pointSize: CGFloat = 0
    /// Focus left the field: the words are committed.
    var onCommit: () -> Void = {}
    /// Escape was pressed in the field.
    var onCancel: () -> Void = {}

    func makeNSView(context: Context) -> NSScrollView {
        let scroll = NSTextView.scrollableTextView()
        guard let view = scroll.documentView as? NSTextView else { return scroll }
        view.delegate = context.coordinator
        view.isRichText = false
        view.font = font
        view.setLayoutOrientation(.vertical)
        view.string = text
        return scroll
    }

    func updateNSView(_ scroll: NSScrollView, context: Context) {
        context.coordinator.parent = self
        guard let view = scroll.documentView as? NSTextView else { return }
        if view.font?.pointSize != font.pointSize { view.font = font }
        if view.string != text { view.string = text }
    }

    /// The engine's bundled faces after the system's, as every reading in the app (#5210).
    private var font: NSFont {
        BundledFonts.ctFont(
            base: BundledFonts.systemDescriptor(.body), size: pointSize, cascade: BundledFonts.shared.cascade
        ) as NSFont
    }

    func makeCoordinator() -> Coordinator { Coordinator(text: $text) }

    final class Coordinator: NSObject, NSTextViewDelegate {
        let text: Binding<String>
        var parent: VerticalTextEditor?
        init(text: Binding<String>) { self.text = text }
        func textDidChange(_ notification: Notification) {
            if let view = notification.object as? NSTextView { text.wrappedValue = view.string }
        }
        func textDidEndEditing(_ notification: Notification) { parent?.onCommit() }
        func textView(_ textView: NSTextView, doCommandBy selector: Selector) -> Bool {
            guard selector == #selector(NSResponder.cancelOperation(_:)) else { return false }
            parent?.onCancel()
            return true
        }
    }
}
#endif

#if DEBUG
#Preview("Edit…: right to left, and top to bottom") {
    @Previewable @State var syriac = "ܒܪܫܝܬ ܐܝܬܘܗܝ ܗܘܐ ܡܠܬܐ"
    @Previewable @State var chinese = "登庸九年"
    VStack(alignment: .leading, spacing: 16) {
        InspectorReadingEditor(text: $syriac, layout: .horizontal(rightToLeft: true), typed: {}, commit: {}, cancel: {})
        InspectorReadingEditor(text: $chinese, layout: .vertical, typed: {}, commit: {}, cancel: {})
    }
    .padding()
    .frame(width: 300)
}
#endif
