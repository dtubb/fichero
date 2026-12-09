import SwiftUI

/// The one list of the Models and Cluster window as a tree (`models.window.list-is-a-tree`, #6588): a disclosure row per
/// provider or runtime with its models under it, in the Name, Where, Size, Memory and Fits columns. A provider row shows the
/// totals; picking it opens that provider's page. The words are `ModelsProviderTree`'s and the rows'.
struct ModelsTreeView: View {
    let item: ModelsWindowModel.Item
    let rows: [ActivityModelEntry]
    @Binding var selection: ActivityModelEntry.ID?
    @Binding var expansion: ModelsProviderTree.Expansion
    let openProvider: (String) -> Void
    let press: (ActivityModelEntry) -> Void

    var body: some View {
        List(selection: $selection) {
            header
            ForEach(ModelsProviderTree.groups(rows)) { group in
                DisclosureGroup(isExpanded: open(group.provider)) {
                    ForEach(group.models) { row in
                        columns(name: row.name, place: row.provider, size: row.sizeWords, memory: row.memoryWords, fits: row.fitsWords)
                            .tag(row.id)
                            .contextMenu {
                                if let button = ModelsWindowModel.button(for: row), ModelsWindowStore.handles(button) {
                                    Button(button) { press(row) }
                                }
                            }
                    }
                } label: {
                    columns(name: group.provider, place: "", size: group.sizeWords, memory: group.memoryWords, fits: "", bold: true)
                        .contentShape(Rectangle())
                        .onTapGesture { openProvider(group.provider) }
                        .accessibilityIdentifier("models.group.\(group.provider)")
                }
            }
        }
        .accessibilityIdentifier("models.table")
    }

    private var header: some View {
        columns(name: "Name", place: "Where", size: "Size", memory: "Memory", fits: "Fits here", bold: true)
            .foregroundStyle(.secondary)
            .selectionDisabled()
    }

    private func columns(name: String, place: String, size: String, memory: String, fits: String, bold: Bool = false) -> some View {
        HStack {
            Text(name).fontWeight(bold ? .semibold : .regular).frame(maxWidth: .infinity, alignment: .leading)
            Text(place).frame(width: 130, alignment: .leading)
            Text(size).frame(width: 80, alignment: .leading)
            Text(memory).frame(width: 80, alignment: .leading)
            Text(fits).frame(width: 110, alignment: .leading)
        }
    }

    private func open(_ provider: String) -> Binding<Bool> {
        Binding(get: { expansion.isOpen(provider, in: item) }, set: { expansion.set(provider, open: $0, in: item) })
    }
}

#Preview("The model list as a tree") {
    @Previewable @State var selection: ActivityModelEntry.ID?
    @Previewable @State var expansion = ModelsProviderTree.Expansion()
    return ModelsTreeView(
        item: .allModels,
        rows: [ActivityModelEntry(id: "a", name: "Foundation Models", place: .thisMac, provider: "Apple Intelligence"),
               ActivityModelEntry(id: "s", name: "small", place: .thisMac, provider: "MLX", memoryBytes: 1_000_000_000)],
        selection: $selection, expansion: $expansion, openProvider: { _ in }, press: { _ in })
        .frame(width: 600, height: 300)
}
