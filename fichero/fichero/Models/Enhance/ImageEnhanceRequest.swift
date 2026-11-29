import Foundation

/// `image.enhance` with nothing touched: the ported local-contrast cleanup, handwritten (Step 4.3's default).
struct ImageEnhanceRequest: Encodable, Equatable {
    let documentId: String
    var method = EnhanceChoice().method
    var profile = EnhanceChoice().profile

    enum CodingKeys: String, CodingKey { case documentId = "document_id", method, profile }
}
