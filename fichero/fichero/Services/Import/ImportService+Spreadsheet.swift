import FicheroAPIClient
import Foundation

/// What `POST /api/ingest/xlsx` (the engine's `import.xlsx`) answered for one spreadsheet: the rows it read, as sentences
/// the person can check before a record per row is made (#4210).
struct SpreadsheetRecords: Equatable {
    let count: Int
    let documentIds: [String]
    let errors: [String]
    /// The first rows, one line each: `column: value, column: value`.
    let sample: [String]

    static let sampleRows = 5

    /// Reads the engine's JSON answer (`records`, `document_ids`, `count`, `errors`).
    init(responseData: Data) throws {
        guard let object = try JSONSerialization.jsonObject(with: responseData) as? [String: Any] else {
            throw ImportServiceError.serverError("The spreadsheet answer was not an object.")
        }
        let records = object["records"] as? [[String: Any]] ?? []
        count = object["count"] as? Int ?? records.count
        documentIds = object["document_ids"] as? [String] ?? []
        errors = object["errors"] as? [String] ?? []
        sample = records.prefix(Self.sampleRows).map { record in
            record.keys.sorted().filter { !$0.hasPrefix("_") }
                .map { "\($0): \(record[$0] ?? "")" }.joined(separator: ", ")
        }
    }

    /// The question put to the person before the records are made.
    func offerMessage(fileName: String) -> String {
        let sentence = AttributedString(
            localized: "\(fileName) has ^[\(count) record](inflect: true), one document each.",
            comment: "Spreadsheet import offer: the file name and how many rows it has, one document each"
        )
        return String(sentence.characters) + "\n\n" + sample.joined(separator: "\n")
    }
}

extension ImportService {
    static let spreadsheetExtensions: Set<String> = ["xlsx", "xls", "ods"]

    static func isSpreadsheet(_ url: URL) -> Bool {
        spreadsheetExtensions.contains(url.pathExtension.lowercased())
    }

    /// `POST /api/ingest/xlsx`: with `dryRun` the rows are read and nothing is written; without it one document is
    /// made per row under `parentId`.
    func spreadsheetRecords(_ url: URL, parentId: String?, dryRun: Bool) async throws -> SpreadsheetRecords {
        try? await FolderAccessManager.shared.grantAccessForImport(url)
        let response = try await client.api.ingestXlsxApiIngestXlsxPost(
            body: .json(.init(path: url.path, parentId: parentId, dryRun: dryRun))
        )
        switch response {
        case .ok(let okResponse):
            return try SpreadsheetRecords(responseData: JSONEncoder().encode(try okResponse.body.json))
        case .forbidden(let error):
            throw ImportServiceError.engineRefused((try? error.body.json)?.detail.sentence ?? String(
                localized: "The engine refused that file.",
                comment: "Spreadsheet import: the engine refused the file and sent no sentence"
            ))
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ImportServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ImportServiceError.refused(statusCode, payload)
        }
    }
}
