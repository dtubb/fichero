import Foundation

public struct PortInfo: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let name: String
    public let portType: String  // "input" or "output"
    public let dataType: String
    public let required: Bool
    public let description: String
    public let defaultValue: AnyCodableValue?  // Default value for optional inputs

    public enum CodingKeys: String, CodingKey {
        case id, name, description, required
        case portType = "port_type"
        case dataType = "data_type"
        case defaultValue = "default"
    }

    public init(
        id: String,
        name: String,
        portType: String,
        dataType: String,
        required: Bool = true,
        description: String = "",
        defaultValue: AnyCodableValue? = nil
    ) {
        self.id = id
        self.name = name
        self.portType = portType
        self.dataType = dataType
        self.required = required
        self.description = description
        self.defaultValue = defaultValue
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(String.self, forKey: .id)
        name = try container.decode(String.self, forKey: .name)
        portType = try container.decode(String.self, forKey: .portType)
        dataType = try container.decode(String.self, forKey: .dataType)
        required = try container.decodeIfPresent(Bool.self, forKey: .required) ?? true
        description = try container.decodeIfPresent(String.self, forKey: .description) ?? ""
        defaultValue = try container.decodeIfPresent(AnyCodableValue.self, forKey: .defaultValue)
    }

    /// Whether this is an input port
    public var isInput: Bool { portType == "input" }

    /// Whether this is an output port
    public var isOutput: Bool { portType == "output" }
}
