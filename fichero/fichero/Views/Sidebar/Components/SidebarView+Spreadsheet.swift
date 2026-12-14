import OSLog
import SwiftUI

private let logger = Logger(subsystem: "app.fichero.fichero", category: "SidebarSpreadsheetImport")

extension SidebarView {
    /// A spreadsheet among `urls` is read first and the offer put to the person (#4210); returns the other urls.
    func offerSpreadsheets(
        in urls: [URL], library: LibraryManager.LibraryReference, parentId: String?, mode: IngestMode
    ) async -> [URL] {
        guard let sheet = urls.first(where: ImportService.isSpreadsheet) else { return urls }
        do {
            let records = try await library.importService.spreadsheetRecords(sheet, parentId: parentId, dryRun: true)
            sidebarState.spreadsheetOffer = SpreadsheetImportOffer(
                url: sheet, parentId: parentId, mode: mode, records: records
            )
        } catch {
            logger.error("Spreadsheet read failed: \(error)")
            sidebarState.dropErrorMessage = "Import failed: \(error.localizedDescription)"
        }
        return urls.filter { $0 != sheet }
    }

    /// The person's answer to the spreadsheet offer: a document per row, one document for the file, or neither.
    func answerSpreadsheetOffer(_ offer: SpreadsheetImportOffer, perRecord: Bool) async {
        sidebarState.spreadsheetOffer = nil
        guard let library = creationLibrary else { return }
        do {
            if perRecord {
                _ = try await library.importService.spreadsheetRecords(
                    offer.url, parentId: offer.parentId, dryRun: false
                )
            } else {
                _ = try await library.importService.importFiles(
                    [offer.url], mode: offer.mode, parentId: offer.parentId
                )
            }
        } catch {
            logger.error("Spreadsheet import failed: \(error)")
            sidebarState.dropErrorMessage = "Import failed: \(error.localizedDescription)"
        }
        await library.documentStore.refreshUnlessLiveDelivery(streamConnected: library.changeStream.isConnected)
    }
}
