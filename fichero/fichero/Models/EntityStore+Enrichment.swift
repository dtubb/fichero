import FicheroAPIClient
import Foundation

/// One Wikidata statement offered for import (#3757 follow-on). Parsed from the
/// enrich/preview envelope; the sheet lists these with checkboxes. Marked
/// distinctly (a Wikidata badge) on import so "Wikidata says" never masquerades
/// as "the diary says".
struct WikidataStatementRow: Identifiable, Hashable {
    let statementId: String
    let propertyId: String
    let propertyLabel: String
    let valueLabel: String
    let valueQID: String?
    let valueURL: String?

    var id: String { statementId }

    /// The generated shape enrich/import expects for this statement.
    var importStatement: Components.Schemas.EnrichImportStatement {
        .init(propertyId: propertyId, propertyLabel: propertyLabel, valueLabel: valueLabel,
              valueQid: valueQID, valueUrl: valueURL)
    }
}

/// The reviewed enrichment preview: which QID, and its statements.
struct WikidataEnrichmentPreview: Equatable {
    let qid: String
    let subjectLabel: String
    let endpoint: String
    let statements: [WikidataStatementRow]
}

extension EntityStore {
    /// Fetch a linked entity's Wikidata statements for review (#3757 follow-on).
    /// The store is the only endpoint accessor (observable-data-layer); the sheet
    /// reads the returned preview. Throws so the sheet can surface the failure —
    /// notably a 403 when external authority enrichment is disabled, or a 502 when
    /// the SPARQL endpoint fails (never a silent empty result).
    func fetchWikidataStatements(
        entityId: String, qid: String? = nil
    ) async throws -> WikidataEnrichmentPreview {
        let response = try await entityService.enrichPreview(entityId: entityId, qid: qid)
        return WikidataEnrichmentPreview(
            qid: response.qid,
            subjectLabel: response.subjectLabel,
            endpoint: response.endpoint,
            statements: response.statements.map {
                WikidataStatementRow(
                    statementId: $0.statementId, propertyId: $0.propertyId, propertyLabel: $0.propertyLabel,
                    valueLabel: $0.valueLabel, valueQID: $0.valueQid, valueURL: $0.valueUrl
                )
            }
        )
    }

    /// Import the selected statements as WIKIDATA-SOURCED claims. Returns the
    /// number imported. Best-effort local refresh of the entity's claim count is
    /// left to the next reload / change-stream tick.
    @discardableResult
    func importWikidataStatements(
        entityId: String, qid: String, rows: [WikidataStatementRow]
    ) async throws -> Int {
        let response = try await entityService.enrichImport(
            entityId: entityId, qid: qid, statements: rows.map(\.importStatement)
        )
        return response.imported
    }
}
