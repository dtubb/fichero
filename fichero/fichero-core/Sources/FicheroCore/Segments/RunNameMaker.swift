/// A maker's stored kind in words (`runs.name.no-raw-ids`, #9546): a view never shows `external_import` or `human`.
/// The kinds are the engine's closed `ProvenanceKind`; one the app does not know reads as unknown, never raw.
public enum RunNameMaker {
    public static func words(kind: String) -> String {
        switch kind {
        case "human": "Person"
        case "agent": "Agent"
        case "workflow": "Recipe step"
        case "external_import": "Import"
        default: "Unknown maker"
        }
    }
}
