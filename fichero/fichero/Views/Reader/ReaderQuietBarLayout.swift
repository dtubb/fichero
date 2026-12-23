import Foundation

/// What the quiet Reader bar holds (`panes.chrome.one-filter-pattern`, #8334): the one Metadata and the Filter, last at the
/// far right. With segments, the segments bar carries both; without, the trailing slot holds them.
enum ReaderQuietBarLayout {
    enum Item: Equatable {
        /// The segments bar: the page's Metadata button, then the Filter.
        case segmentsBar
        case pin, metadata, filter

        var metadataCount: Int { self == .segmentsBar || self == .metadata ? 1 : 0 }
        var filterCount: Int { self == .segmentsBar || self == .filter ? 1 : 0 }
    }

    /// The items after the spacer in the content, then the trailing slot's, left to right.
    static func items(hasSegments: Bool) -> (content: [Item], trailing: [Item]) {
        hasSegments ? ([.segmentsBar], [.pin]) : ([], [.pin, .metadata, .filter])
    }
}
