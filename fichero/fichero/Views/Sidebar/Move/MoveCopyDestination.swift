import Foundation

/// Where the picker sends the selection: a folder, or a new one made at the project's top first.
enum MoveCopyDestination: Equatable {
    case folder(String)
    case newFolder
}
