import Foundation

/// A screen in the compact drill of a research folder.
enum CompactPlanStep: Equatable {
    /// The folder's Items; its first row is Plan.
    case folderItems
    /// One Plan view's list.
    case plan(CompactPlanView)
    /// A Plan row's detail.
    case rowDetail(CompactPlanView)
    /// The Source of a row that stands for a document.
    case source
}
