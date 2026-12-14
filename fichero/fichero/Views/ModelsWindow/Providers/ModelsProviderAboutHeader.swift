import SwiftUI

/// What a provider or runtime is, who makes it and a link to its own page, under its name (`models.providers.about-and-link`,
/// #6588): the catalog's words, drawn as they come. Draws nothing for an entry the catalog says nothing about.
struct ModelsProviderAboutHeader: View {
    let row: ModelsProviderRules.Row

    var body: some View {
        if let about = row.about {
            VStack(alignment: .leading, spacing: 6) {
                Text(about).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                HStack {
                    if let maker = row.madeBy { Text("Made by \(maker)").font(.caption).foregroundStyle(.secondary) }
                    Spacer()
                    if let page = row.homepage.flatMap(URL.init(string:)) {
                        Link("Visit Website", destination: page).font(.caption)
                    }
                }
            }
            .accessibilityIdentifier("models.provider.about")
        }
    }
}

#Preview("What a runtime is") {
    var line = ModelsProviderRules.CatalogLine(type: "kraken", name: "Kraken", summary: "", isLocal: true, isBuiltin: false,
                                               hasKey: false)
    line.about = "An open-source engine for reading historical handwriting and print."
    line.madeBy = "Benjamin Kiessling and contributors"
    line.homepage = "https://kraken.re"
    return Form { ModelsProviderAboutHeader(row: ModelsProviderRules.rows(catalog: [line], added: [])[0]) }
        .formStyle(.grouped)
        .frame(width: 480, height: 160)
}
