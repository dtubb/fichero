import Foundation

/// One folder of the picker's tree.
struct MoveCopyFolderNode: Equatable, Identifiable {
    let id: String
    let name: String
    var children: [MoveCopyFolderNode] = []
}
