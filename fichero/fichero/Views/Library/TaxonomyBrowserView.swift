import FicheroAPIClient
import FicheroCore
import SwiftUI

extension Notification.Name {
    /// Posted by the "Categories…" menu command; the Library pane opens the browser.
    static let showTaxonomyBrowser = Notification.Name("showTaxonomyBrowser")
}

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

/// The project's categories as a table with counts (`proto.taxonomy.browser-is-a-table-with-counts`, #7936):
/// each category at its depth, with what is accepted in it, what is in it and beneath it, and what is only proposed.
/// The engine computes the counts (`TaxonomyTable`); this shows them.
struct TaxonomyBrowserView: View {
    @Environment(EntityService.self) private var entityService
    @Environment(\.dismiss) private var dismiss
    @State private var tree = "thing_category"
    @State private var rows: [TaxonomyRow] = []
    @State private var loaded = false
    @State private var failure: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Picker("Categories of", selection: $tree) {
                Text("Things").tag("thing_category")
                Text("People").tag("person_category")
            }
            .pickerStyle(.segmented)
            .accessibilityIdentifier("taxonomyTreePicker")

            if let failure {
                Text(failure).foregroundStyle(.secondary)
            } else if !loaded {
                ProgressView("Reading the categories…")
            } else if loaded && rows.isEmpty {
                Text("No categories yet. A starter tree can be copied into the project when you ask.")
                    .foregroundStyle(.secondary)
            }
            Table(rows) {
                TableColumn("Category") { row in
                    HStack(spacing: 4) {
                        Text(row.label)
                        if row.retired {
                            Text("(retired)")
                        }
                    }
                    .padding(.leading, CGFloat(row.depth) * 14)
                    .foregroundStyle(row.retired ? .secondary : .primary)
                    .accessibilityElement(children: .combine)
                }
                TableColumn("In it") { row in Text("\(row.own)") }
                TableColumn("With those beneath") { row in Text("\(row.beneath)") }
                TableColumn("Proposed") { row in Text("\(row.proposed)") }
            }
            .accessibilityIdentifier("taxonomyTable")
            HStack {
                Spacer()
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }
        }
        .padding()
        .frame(minWidth: 520, minHeight: 360)
        .task(id: tree) { await load() }
    }

    private func load() async {
        do {
            rows = try await entityService.taxonomyRows(tree: tree)
            failure = nil
        } catch {
            rows = []
            failure = String(
                localized: "The categories could not be read.",
                comment: "Taxonomy browser: shown when the categories cannot be loaded")
        }
        loaded = true
    }
}

#Preview("Taxonomy browser") {
    TaxonomyBrowserView()
        .environment(EntityService(ficheroClient: FicheroClient(
            baseURL: EngineConfig.host, transportMode: EngineConfig.transportMode
        )))
}
