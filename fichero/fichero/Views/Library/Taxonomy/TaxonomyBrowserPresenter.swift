import SwiftUI

/// Opens the taxonomy browser as a sheet when the Categories… menu command posts `.showTaxonomyBrowser`.
struct TaxonomyBrowserPresenter: ViewModifier {
    let library: LibraryManager.LibraryReference?
    @State private var isPresented = false

    func body(content: Content) -> some View {
        content
            .onReceive(NotificationCenter.default.publisher(for: .showTaxonomyBrowser)) { _ in isPresented = true }
            .sheet(isPresented: $isPresented) {
                TaxonomyBrowserView()
                    .modifier(SheetLibraryEnvironment(library: library))
            }
    }
}
