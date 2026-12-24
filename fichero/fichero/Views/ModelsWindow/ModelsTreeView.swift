import SwiftUI

/// The one list of the Models and Providers window as a tree (`models.window.list-is-a-tree`,
/// `models.window.columns-and-verbs-are-activitys`, #6588): a disclosure row per provider or runtime with its models under
/// it, in Activity's kind of table: the header's column menu shows and hides the Where, Size, Memory and Fits columns, the
/// widths are kept, and the context menu acts on every selected row by the Mail rule (`ModelsWindowModel.targets`). Picking
/// a provider's row opens its page. The words are `ModelsProviderTree`'s and the rows'.
struct ModelsTreeView: View {
    let item: ModelsWindowModel.Item
    let rows: [ActivityModelEntry]
    @Binding var selection: Set<ModelsTreeNode.ID>
    @Binding var expansion: ModelsProviderTree.Expansion
    let openProvider: (String) -> Void
    /// A verb pressed on the rows it applies to.
    let press: (String, [ActivityModelEntry]) -> Void
    /// The columns as the person set them, kept across a relaunch like Activity's (`ActivityPanePrefs.columns`).
    @AppStorage("models.pane.columns") private var columnsData = Data()

    var body: some View {
        let nodes = ModelsTreeNode.nodes(rows)
        Table(of: ModelsTreeNode.self, selection: $selection, columnCustomization: columns) {
            TableColumn("Name") { node in
                HStack(spacing: 4) {
                    if let model = node.model {
                        Image(systemName: ModelsWindowModel.mark(for: model))
                            .foregroundStyle(ModelsWindowModel.isBroken(model) ? Color.red : Color.secondary)
                            .accessibilityIdentifier("models.row.mark")
                        if ModelsWindowModel.showsActiveDot(model) {
                            Circle().fill(.green).frame(width: 7, height: 7).accessibilityIdentifier("models.row.active-dot")
                        }
                    }
                    Text(node.name).fontWeight(node.isGroup ? .semibold : .regular)
                }
            }
                .customizationID("name")
                .disabledCustomizationBehavior(.visibility)
            TableColumn("Where", value: \.place).customizationID("where")
            TableColumn("Size", value: \.size).customizationID("size")
            TableColumn("Memory", value: \.memory).customizationID("memory")
            TableColumn("Fits here", value: \.fits).customizationID("fits")
            TableColumn("") { node in
                if let model = node.model, let verb = ModelsWindowModel.button(for: model) {
                    #if os(macOS)
                    Button(verb) { press(verb, [model]) }.buttonStyle(.link).accessibilityIdentifier("models.row.button")
                    #else
                    Button(verb) { press(verb, [model]) }.buttonStyle(.borderless).accessibilityIdentifier("models.row.button")
                    #endif
                }
            }
            .customizationID("button")
            .disabledCustomizationBehavior(.visibility)
        } rows: {
            ForEach(nodes) { group in
                DisclosureTableRow(group, isExpanded: open(group.name)) {
                    ForEach(group.children ?? []) { TableRow($0) }
                }
            }
        }
        .contextMenu(forSelectionType: ModelsTreeNode.ID.self) { ids in
            let picked = ModelsTreeNode.models(ids, in: nodes)
            ForEach(ModelsWindowModel.rowVerbs + ModelsWindowModel.fixVerbs, id: \.self) { verb in
                let targets = ModelsWindowModel.targets(of: verb, in: picked)
                Button(verb) { press(verb, targets) }.disabled(targets.isEmpty)
            }
        }
        .onChange(of: selection) { _, picked in
            if picked.count == 1, let id = picked.first, let group = nodes.first(where: { $0.id == id }) {
                openProvider(group.name)
            }
        }
        .accessibilityIdentifier("models.table")
    }

    /// The kept columns. The table hands them back unchanged while it lays out and while one is dragged: only a real change
    /// is written, the lesson of #7184 in Activity (writing the same columns again woke every view and quit the app).
    private var columns: Binding<TableColumnCustomization<ModelsTreeNode>> {
        Binding(
            get: { (try? JSONDecoder().decode(TableColumnCustomization<ModelsTreeNode>.self, from: columnsData)) ?? .init() },
            set: { value in
                guard let data = try? JSONEncoder().encode(value), data != columnsData else { return }
                columnsData = data
            })
    }

    private func open(_ provider: String) -> Binding<Bool> {
        Binding(get: { expansion.isOpen(provider, in: item) }, set: { expansion.set(provider, open: $0, in: item) })
    }
}

#Preview("The model list as a tree") {
    @Previewable @State var selection: Set<ModelsTreeNode.ID> = []
    @Previewable @State var expansion = ModelsProviderTree.Expansion()
    return ModelsTreeView(
        item: .allModels,
        rows: [ActivityModelEntry(id: "a", name: "Foundation Models", place: .thisMac, provider: "Apple Intelligence"),
               ActivityModelEntry(id: "s", name: "small", place: .thisMac, provider: "MLX", memoryBytes: 1_000_000_000)],
        selection: $selection, expansion: $expansion, openProvider: { _ in }, press: { _, _ in })
        .frame(width: 600, height: 300)
}
