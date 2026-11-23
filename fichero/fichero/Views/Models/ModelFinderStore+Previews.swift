import FicheroAPIClient
import SwiftUI

extension ModelFinderStore {
    /// Two candidates as the engine sends them, for previews: a shipped reader and a found one.
    static let previewList: Components.Schemas.ModelCandidateList? = {
        let json = """
        {"job":"read-a-line","count":2,"items":[
          {"id":"kraken:catmus@1","name":"CATMuS Medieval","source":"shipped",
           "offered_because":"a card that ships with Fichero","pin":{"zenodo":"10.5281/zenodo.1"},
           "jobs":["read-a-line"],"open_licence":true,"size":"0.02 GB","size_gb":0.02,
           "measured":"unmeasured on your pages until a bake-off measures it","in_recipe_rules":true,"rule_rank":1,
           "runs_where":"this_mac","availability":"ships","availability_words":"Available"},
          {"id":"mlx:hf/example/ocr-mlx@main","name":"Example OCR (MLX)","source":"hugging-face",
           "offered_because":"reads handwriting; lists Spanish; an MLX build this Mac runs",
           "pin":{"hf":"example/ocr-mlx","revision":"main"},"jobs":["read-a-line"],"licence":"cc-by-nc-4.0",
           "open_licence":false,"size":"size not stated",
           "measured":"unmeasured on your pages until a bake-off measures it","in_recipe_rules":true,"rule_rank":2,
           "installed":false,"runs_where":"this_mac","availability":"download","availability_words":"Download",
           "download":{"runtime":"mlx","model":"example-ocr","action":"model.download",
                       "params":{"runtime":"mlx","model":"example-ocr"}}}],
         "sources":[{"source":"shipped","state":"read","count":1,"detail":"the cards that ship with Fichero"},
          {"source":"hugging-face","state":"cached","count":1,"detail":"the readers earlier searches found"}]}
        """
        return try? JSONDecoder().decode(Components.Schemas.ModelCandidateList.self, from: Data(json.utf8))
    }()
}

#Preview("Model finder") {
    ScrollView {
        ModelFinderView(
            store: ModelFinderStore(client: FicheroClient(libraryPath: nil), list: ModelFinderStore.previewList),
            query: .init(scripts: ["Latn"], languages: ["es"])
        )
        .padding()
    }
    .frame(width: 420, height: 420)
}

#Preview("Model finder card") {
    if let candidate = ModelFinderStore.previewList?.items.last {
        ModelFinderCard(candidate: candidate, store: ModelFinderStore(client: FicheroClient(libraryPath: nil)))
            .padding()
            .frame(width: 420)
    }
}

#Preview("Project model finder") {
    LibraryPreviewFixtures.environment(
        Form {
            ProjectModelFinder(
                library: LibraryPreviewFixtures.library,
                setup: RecipeSetupStore(client: FicheroClient(libraryPath: nil))
            )
        }
        .formStyle(.grouped)
    )
    .frame(width: 320, height: 200)
}
