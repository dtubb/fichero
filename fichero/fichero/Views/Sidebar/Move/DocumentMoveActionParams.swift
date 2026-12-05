import Foundation

/// The one parameter shape of `document.move`: the sidebar drop, the Library cell drop and the
/// Move to Folder menu all send this.
struct DocumentMoveActionParams: Encodable {
    let docId: String
    let parentId: String?

    enum CodingKeys: String, CodingKey {
        case docId = "doc_id"
        case parentId = "parent_id"
    }
}
