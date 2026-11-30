#if os(macOS)
import AppKit
import SwiftUI

extension View {
    /// ⌘C, ⌘X and ⌘V on the Preview, through the responder chain.
    func segmentClipboardCommands(_ pane: ZoomableImagePreview) -> some View {
        onCopyCommand { pane.copyProviders() }
            .onCutCommand { pane.cutProviders() }
            .onPasteCommand(of: [.plainText]) { _ in if pane.pasteboardHoldsSegments { pane.pasteSegments() } }
    }
}

/// Duplicate, Copy, Cut and Paste of segments on the shown page (`source.editor.duplicate-anything`,
/// `source.editor.copy-cut-paste-segments`, #7111): the rules are `SegmentClipboard`'s, each verb is one audited
/// segment action through `runSegmentEdit`, so each is one ⌘Z.
extension ZoomableImagePreview {
    /// The page's segments, for the copy rules.
    private func pageSegments(_ documentId: String) -> [Segment] { segmentEditStore?.segments(documentId: documentId) ?? [] }

    /// The copies, selected once the page has been read again: the roots the engine made.
    private func selectCopies(_ answer: ActionInvokeResult, documentId: String) -> @MainActor () -> Void {
        let roots = answer.resultListStrings["root_ids"] ?? []
        return { @MainActor in
            guard let store = segmentEditStore, !roots.isEmpty else { return }
            InspectorPath.select(segmentIds: roots, into: regionSelection, documentId: documentId, store: store)
        }
    }

    /// DUPLICATE (⌘D): the selection, just after the originals, with their children and text; the copies are selected.
    func duplicateSelectedSegments() {
        guard let documentId else { return }
        let planned = SegmentClipboard.duplicate(selectedSegments(documentId), among: pageSegments(documentId))
        runDuplicate(planned, documentId: documentId, name: "Duplicate")
    }

    /// The selection's clip; nil when nothing saved is selected.
    private func selectionClip() -> SegmentClipboard.Clip? {
        guard let documentId else { return nil }
        return SegmentClipboard.clip(of: selectedSegments(documentId), among: pageSegments(documentId), documentId: documentId)
    }

    /// COPY from the menu: the selection's clip on the pasteboard, as JSON and as the transcription. Nothing is sent.
    @discardableResult
    func copySelectedSegments() -> Bool {
        guard let clip = selectionClip() else { return false }
        SegmentClipboard.write(clip)
        return true
    }

    /// COPY (⌘C) as the responder chain asks for it: the same two things as providers, so the system writes them.
    func copyProviders() -> [NSItemProvider] {
        guard let clip = selectionClip(), let data = try? JSONEncoder().encode(clip) else { return [] }
        let provider = NSItemProvider(object: SegmentClipboard.plainText(clip) as NSString)
        provider.registerDataRepresentation(forTypeIdentifier: SegmentClipboard.pasteboardType, visibility: .all) { done in
            done(data, nil)
            return nil
        }
        return [provider]
    }

    /// CUT (⌘X) as the responder chain asks for it: the copy's providers, then the delete.
    func cutProviders() -> [NSItemProvider] {
        let providers = copyProviders()
        if !providers.isEmpty { deleteSelectedRegions() }
        return providers
    }

    /// CUT (⌘X): copy, then delete the selection (one ⌘Z for the delete; the pasteboard keeps the copy).
    func cutSelectedSegments() {
        guard copySelectedSegments() else {
            windowState?.segmentNotice = "Select saved segments to cut"
            return
        }
        deleteSelectedRegions()
    }

    /// PASTE (⌘V): the pasteboard's segments onto the shown page, under the selected segment when it holds them.
    func pasteSegments() {
        guard let documentId, let clip = SegmentClipboard.read() else { return }
        let call = SegmentClipboard.paste(clip, onto: documentId, selection: selectedSegments(documentId))
        runDuplicate(.success(call), documentId: documentId, name: "Paste")
    }

    /// Whether the pasteboard holds copied segments.
    var pasteboardHoldsSegments: Bool {
        NSPasteboard.general.types?.contains(NSPasteboard.PasteboardType(SegmentClipboard.pasteboardType)) == true
    }

    /// Runs the call; `answered` comes after the page is read again, so the copies are there to select.
    private func runDuplicate(_ planned: Result<SegmentEdit.Call, SegmentEdit.Refusal>, documentId: String, name: String) {
        runSegmentEdit(planned, documentId: documentId, name: name) { answer in
            selectCopies(answer, documentId: documentId)()
        }
    }
}
#endif
