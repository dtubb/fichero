#if canImport(AppKit)
import AppKit
import SwiftUI

/// Read-only, selectable text that renders saved annotation highlights and
/// reports the user's selection as a UTF-16 range (#2458).
///
/// SwiftUI `Text` exposes neither the selected range nor per-range backgrounds,
/// so this is an isolated AppKit bridge — the sanctioned reason to drop to
/// `NSViewRepresentable`. Highlights are drawn as background colour over the
/// stored char spans; the selection binding drives the annotation toolbar.
struct AnnotatableTextView: NSViewRepresentable {
    let text: String
    var highlights: [AnnotationHighlight.Span]
    @Binding var selection: Range<Int>?
    /// Reader text font scale (#3681) — this is a Reader surface. A change
    /// re-invokes `updateNSView`, which re-applies the scaled font in place.
    @AppStorage(ViewSettings.FontScale.readerKey)
    private var readerScale = ViewSettings.FontScale.defaultValue

    /// The serif reading font at the semantic `.body` base size × the Reader
    /// scale — scales the semantic base, never a hardcoded size.
    private static func serifBodyFont(scale: Double) -> NSFont {
        let base = NSFont.preferredFont(forTextStyle: .body)
        let size = base.pointSize * scale
        return base.fontDescriptor.withDesign(.serif)
            .flatMap { NSFont(descriptor: $0, size: size) } ?? base
    }

    private var scaledFont: NSFont {
        Self.serifBodyFont(scale: ViewSettings.FontScale.clamped(readerScale))
    }

    func makeCoordinator() -> Coordinator { Coordinator(selection: $selection) }

    /// Build the reader's scroll view + text view, configured so the text
    /// WRAPS to the pane and the pane has exactly one scroll axis (#4385).
    ///
    /// Factored out of `makeNSView` so the wrap contract can be measured
    /// directly. `NSViewRepresentable.Context` cannot be constructed in a test,
    /// so as long as this configuration lived inside `makeNSView` the only
    /// thing a test could check was that the source file contained the right
    /// words — which is not the same as the text actually wrapping. The reader
    /// is where the historian works, and an OCR page that arrives as one
    /// 4000-character line is the normal case on a handwriting corpus, not an
    /// edge case, so the contract is worth measuring rather than asserting.
    ///
    /// The three properties that make it hold, and why each is load-bearing:
    ///
    /// - `hasHorizontalScroller = false` hides the scroller but does NOT stop
    ///   the overflow, so it is the weakest of the three and cannot be the only
    ///   one. The issue is explicit that a hidden scrollbar over a still-wide
    ///   document is not a fix.
    /// - `isHorizontallyResizable = false` is what makes the scroll view size
    ///   the text view to the visible width instead of letting it grow to its
    ///   content. It is also the default for a programmatically created
    ///   `NSTextView`, which is exactly why it is set explicitly here: an
    ///   invariant that survives only because nobody has typed the opposite is
    ///   not an invariant.
    /// - `widthTracksTextView = true` passes that width down to the text
    ///   container, which is what the layout manager actually wraps against.
    @MainActor
    static func makeWrappingTextScrollView() -> (scrollView: NSScrollView, textView: NSTextView) {
        let scrollView = NSScrollView()
        scrollView.hasVerticalScroller = true
        scrollView.hasHorizontalScroller = false
        scrollView.autohidesScrollers = true
        scrollView.drawsBackground = false
        scrollView.borderType = .noBorder
        // No focus ring (Daniel, 2026-09-01: "a blue line still shows at the
        // TOP of the reader pane"). That line is AppKit's focus ring drawn
        // around this scroll view when the transcript takes key focus — it
        // reads as a stray rule under the pane head, not as "this is where
        // typing goes", and the reader is not editable anyway. The ring is
        // suppressed on BOTH views: the scroll view draws it around the
        // clipped content, the text view around itself.
        scrollView.focusRingType = .none

        let textView = NSTextView()
        textView.isEditable = false
        textView.isSelectable = true
        textView.drawsBackground = false
        textView.focusRingType = .none
        // Slimmer side margin (Daniel, 2026-08-10: "can the margin be a bit
        // less so we have more width") — the transcript column keeps its
        // vertical breathing room but gives the text the pane's width.
        textView.textContainerInset = NSSize(width: 4, height: 8)
        textView.isHorizontallyResizable = false
        textView.textContainer?.widthTracksTextView = true
        textView.textContainer?.lineFragmentPadding = 0

        scrollView.documentView = textView
        return (scrollView, textView)
    }

    func makeNSView(context: Context) -> NSScrollView {
        let (scrollView, textView) = Self.makeWrappingTextScrollView()
        textView.delegate = context.coordinator
        context.coordinator.textView = textView
        context.coordinator.apply(text: text, highlights: highlights, font: scaledFont)
        return scrollView
    }

    func updateNSView(_ nsView: NSScrollView, context: Context) {
        context.coordinator.apply(text: text, highlights: highlights, font: scaledFont)
    }

    final class Coordinator: NSObject, NSTextViewDelegate {
        private let selection: Binding<Range<Int>?>
        weak var textView: NSTextView?
        private var lastText: String?
        private var lastHighlights: [AnnotationHighlight.Span] = []
        private var lastFontPointSize: CGFloat = 0

        init(selection: Binding<Range<Int>?>) { self.selection = selection }

        /// Sync content + highlight backgrounds. Cheap-guards on unchanged text,
        /// font size, and highlights so typing/scrolling doesn't rebuild
        /// attributes — but a Reader font-scale change (font size) does (#3681).
        /// `@MainActor`: touches main-actor `NSTextView.textStorage`/`.string`;
        /// every caller (`makeNSView`/`updateNSView`) already runs on the main
        /// actor, so this only makes the existing isolation explicit (#3977).
        @MainActor
        func apply(text: String, highlights: [AnnotationHighlight.Span], font: NSFont) {
            guard let textView, let storage = textView.textStorage else { return }
            let textChanged = lastText != text
            if textChanged {
                textView.string = text
                lastText = text
            }
            let fontChanged = font.pointSize != lastFontPointSize
            guard textChanged || fontChanged || highlights != lastHighlights else { return }
            lastFontPointSize = font.pointSize

            let full = NSRange(location: 0, length: (text as NSString).length)
            storage.beginEditing()
            storage.addAttribute(.font, value: font, range: full)
            storage.addAttribute(.foregroundColor, value: NSColor.labelColor, range: full)
            storage.removeAttribute(.backgroundColor, range: full)
            storage.removeAttribute(.underlineStyle, range: full)
            storage.removeAttribute(.underlineColor, range: full)
            for span in highlights {
                let nsRange = NSRange(location: span.range.lowerBound, length: span.range.count)
                guard NSMaxRange(nsRange) <= full.length else { continue }
                storage.addAttribute(.backgroundColor, value: Self.wash(for: span), range: nsRange)
                if span.isLost {
                    // The engine could not re-find these words after an edit: drawn where they were, marked.
                    let dashed = NSUnderlineStyle.patternDash.union(.single)
                    storage.addAttribute(.underlineStyle, value: dashed.rawValue, range: nsRange)
                    storage.addAttribute(.underlineColor, value: NSColor.systemRed, range: nsRange)
                }
            }
            storage.endEditing()
            lastHighlights = highlights
        }

        /// The person's colour at wash strength; the default yellow when none was chosen.
        private static func wash(for span: AnnotationHighlight.Span) -> NSColor {
            guard let rgb = AnnotationHighlight.rgb(hex: span.colorHex) else {
                return NSColor.systemYellow.withAlphaComponent(0.35)
            }
            return NSColor(srgbRed: rgb.red, green: rgb.green, blue: rgb.blue, alpha: 0.35)
        }

        func textViewDidChangeSelection(_ notification: Notification) {
            guard let textView else { return }
            let range = textView.selectedRange()
            if range.length > 0 {
                selection.wrappedValue = range.location..<(range.location + range.length)
            } else if selection.wrappedValue != nil {
                selection.wrappedValue = nil
            }
        }
    }
}
#else
import SwiftUI
import UIKit

/// iOS fallback: render-only selectable text. Highlight overlay + selection
/// capture are macOS-only for slice 1 (the Mac is the annotation surface); the
/// remote iOS client can still read and add page-scoped notes.
struct AnnotatableTextView: View {
    let text: String
    var highlights: [AnnotationHighlight.Span]
    @Binding var selection: Range<Int>?
    /// Reader text font scale (#3681). Scales the semantic `.body` base (which
    /// already tracks Dynamic Type) — never a hardcoded size.
    @AppStorage(ViewSettings.FontScale.readerKey)
    private var readerScale = ViewSettings.FontScale.defaultValue

    private var scaledSize: CGFloat {
        UIFont.preferredFont(forTextStyle: .body).pointSize
            * ViewSettings.FontScale.clamped(readerScale)
    }

    var body: some View {
        ScrollView {
            Text(text)
                .font(.system(size: scaledSize, design: .serif))
                .frame(maxWidth: .infinity, alignment: .leading)
                .textSelection(.enabled)
                .padding(8)
        }
    }
}
#endif
