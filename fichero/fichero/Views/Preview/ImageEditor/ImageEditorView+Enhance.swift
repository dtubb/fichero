import SwiftUI

extension ImageEditorView {
    /// The scope Enhance runs on now (`prep.enhance-default-scope-is-this-image`).
    var enhanceScope: EnhanceScope {
        EnhanceScope.effective(chosen: chosenEnhanceScope, selectionCount: selectedEditableDocs.count,
                               inFolder: activeDocument.parentId != nil)
    }

    /// Enhance, the Edit pane's only one (#6436): a click runs on the scope its words name, the menu picks This Image, the
    /// Selection or This Folder (the Clean up sheet, three pages previewed first).
    var enhanceScopeButton: some View {
        let count = selectedEditableDocs.count
        return Menu {
            ForEach(EnhanceScope.offered(selectionCount: count, inFolder: activeDocument.parentId != nil), id: \.self) { scope in
                Button(scope.menuTitle(selectionCount: count, folderCount: siblingEditableDocs.count)) {
                    chosenEnhanceScope = scope
                    runEnhance(scope)
                }
            }
        } label: {
            Label(enhanceScope.buttonTitle(selectionCount: count), systemImage: ImageEditOperation.glyph(for: "enhance"))
        } primaryAction: {
            runEnhance(enhanceScope)
        }
        .menuStyle(.borderlessButton)
        .fixedSize()
        .help("\(enhanceScope.buttonTitle(selectionCount: count)): the ported cleanup at its defaults (⌘Z takes it back)")
        .accessibilityIdentifier("imageEditAutoEnhance")
    }

    private func runEnhance(_ scope: EnhanceScope) {
        switch scope {
        case .thisImage:
            Task { await model.autoEnhance() }
        case .selection:
            Task { await enhanceSelection() }
        case .folder:
            cleanupBatchStep = CleanupStep.all.first { $0.operation == "enhance" }
        }
    }

    private func enhanceSelection() async {
        guard let actionsService = actionStore?.actionsService else {
            model.errorMessage = "Couldn't enhance the selection: no project is open"
            return
        }
        let pages = selectedEditableDocs.map(\.id)
        do {
            try await EnhanceScope.enhance(
                pages: pages, service: actionsService, steps: windowSteps,
                afterChange: { pages.forEach { storageService.invalidateImageCache(for: $0) } },
                invoke: { request in try await actionsService.invokeAction(name: "image.enhance", params: request).auditId })
        } catch {
            model.errorMessage = "Couldn't enhance the selection: \(error.localizedDescription)"
        }
    }
}
