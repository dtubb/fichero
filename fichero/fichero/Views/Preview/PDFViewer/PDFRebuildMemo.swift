#if canImport(AppKit)
import Foundation
import PDFKit

/// Remembers what a page's annotations were last built from, so a rebuild with the same inputs on the same page
/// is skipped. A pinch posts a scale change per frame and SwiftUI re-applies on each body pass; stripping and
/// re-adding hundreds of `PDFAnnotation`s each time was the judder (#8285).
struct PDFRebuildMemo<Key: Equatable> {
    private var key: Key?
    private weak var page: PDFPage?

    /// True when `key` or `page` differs from the last call (and records them): the caller must rebuild.
    mutating func isStale(_ key: Key, on page: PDFPage) -> Bool {
        if self.page === page, self.key == key { return false }
        self.key = key
        self.page = page
        return true
    }
}
#endif
