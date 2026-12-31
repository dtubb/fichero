import Foundation

/// One category as the engine's tree read has it (`CategoryRow`).
public struct TaxonomyCategoryWire: Decodable {
    public let key: String
    public let label: String
    public let parentKey: String?
    public let retired: Bool
    public let own: Int
    public let beneath: Int
    public let proposed: Int

    public init(key: String, label: String, parentKey: String?, retired: Bool, own: Int, beneath: Int, proposed: Int) {
        self.key = key
        self.label = label
        self.parentKey = parentKey
        self.retired = retired
        self.own = own
        self.beneath = beneath
        self.proposed = proposed
    }

    enum CodingKeys: String, CodingKey {
        case key, label, retired, own, beneath, proposed
        case parentKey = "parent_key"
    }
}
