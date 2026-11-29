import Foundation

/// The request bodies of the owner batch's verbs (#7111), one case of `SegmentEdit.Params` (`.batch`) so the two
/// payload switches do not grow with each verb.
enum SegmentBatchParams: Encodable, Equatable {
    /// Cut into Words / Cut into Characters (`segment.cut_into`).
    case cutInto(SegmentCutIntoRequest)
    /// Rename in place (`segment.rename`).
    case rename(SegmentRenameRequest)
    /// Duplicate (`segment.duplicate`) and Paste (`segment.paste`).
    case duplicate(SegmentDuplicateRequest)
    case paste(SegmentPasteRequest)

    func encode(to encoder: any Encoder) throws {
        switch self {
        case .cutInto(let request): try request.encode(to: encoder)
        case .rename(let request): try request.encode(to: encoder)
        case .duplicate(let request): try request.encode(to: encoder)
        case .paste(let request): try request.encode(to: encoder)
        }
    }
}
