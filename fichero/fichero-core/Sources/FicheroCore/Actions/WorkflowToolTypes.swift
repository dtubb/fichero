import Foundation

// MARK: - Supporting Types

public struct CategoryTools: Codable, Identifiable {
    public init(category: String, displayName: String, tools: [ToolInfo]) {
        self.category = category
        self.displayName = displayName
        self.tools = tools
    }

    public let category: String
    public let displayName: String
    public let tools: [ToolInfo]

    public var id: String { category }

    public enum CodingKeys: String, CodingKey {
        case category, tools
        case displayName = "display_name"
    }
}

public struct ToolInfo: Codable, Identifiable {
    public let name: String
    public let displayName: String
    public let description: String
    public let category: String
    public let icon: String
    public let color: String
    public let inputPorts: [PortInfo]
    public let outputPorts: [PortInfo]
    public let configSchema: [String: AnyCodableValue]
    public let configDefaults: [String: AnyCodableValue]  // Default config values for new nodes
    public let defaultOutputSchema: [String: AnyCodableValue]?  // Default structured output schema
    public let defaultPrompt: String?  // Default prompt for LLM tools (from backend)
    public let usesLLM: Bool
    public let supportsBatch: Bool
    public let supportsStreaming: Bool
    public let supportsStructuredOutput: Bool
    public let sortOrder: Int
    public let tested: Bool  // false = UNTESTED; only the HTR chain is tested today
    /// A HARD requirement, not a preference (#4345): the tool parses the
    /// model's answer, so a recognition-only model (Apple Vision OCR returns
    /// page text and ignores the prompt) can never satisfy it. Preflight
    /// refuses such a node before the run starts.
    public let requiresGenerativeModel: Bool
    /// How the tool consumes its batch (Python ToolDef.parallelism):
    /// "elementwise" | "reducing" | "batch". Mirrored for model sync (#4604
    /// gate 2026-08-19); optional so older engines decode.
    public let parallelism: String?
    /// What the tool writes and where it attaches (Python ToolDef.writes /
    /// anchors_at, #5596). Mirrored for model sync; optional so older engines decode.
    public let writes: [String]
    public let anchorsAt: String?
    /// The kind of model the tool needs (Python `model_kind`): "none", "text", "vision" or "speech".
    /// Nil on an older engine; the app keeps no table of its own (`recipe-tools.card.kind-of-model`).
    public let modelKind: String?

    public var id: String { name }

    public enum CodingKeys: String, CodingKey {
        case name, description, category, icon, color, tested
        case displayName = "display_name"
        case inputPorts = "input_ports"
        case outputPorts = "output_ports"
        case configSchema = "config_schema"
        case configDefaults = "config_defaults"
        case defaultOutputSchema = "default_output_schema"
        case defaultPrompt = "default_prompt"
        case usesLLM = "uses_llm"
        case supportsBatch = "supports_batch"
        case supportsStreaming = "supports_streaming"
        case supportsStructuredOutput = "supports_structured_output"
        case sortOrder = "sort_order"
        case requiresGenerativeModel = "requires_generative_model"
        case parallelism
        case writes
        case anchorsAt = "anchors_at"
        case modelKind = "model_kind"
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        name = try container.decode(String.self, forKey: .name)
        displayName = try container.decode(String.self, forKey: .displayName)
        description = try container.decode(String.self, forKey: .description)
        category = try container.decode(String.self, forKey: .category)
        icon = try container.decode(String.self, forKey: .icon)
        color = try container.decode(String.self, forKey: .color)
        inputPorts = try container.decode([PortInfo].self, forKey: .inputPorts)
        outputPorts = try container.decode([PortInfo].self, forKey: .outputPorts)
        configSchema = try container.decodeIfPresent([String: AnyCodableValue].self, forKey: .configSchema) ?? [:]
        configDefaults = try container.decodeIfPresent([String: AnyCodableValue].self, forKey: .configDefaults) ?? [:]
        defaultOutputSchema = try container.decodeIfPresent([String: AnyCodableValue].self, forKey: .defaultOutputSchema)
        defaultPrompt = try container.decodeIfPresent(String.self, forKey: .defaultPrompt)
        usesLLM = try container.decode(Bool.self, forKey: .usesLLM)
        supportsBatch = try container.decode(Bool.self, forKey: .supportsBatch)
        supportsStreaming = try container.decode(Bool.self, forKey: .supportsStreaming)
        supportsStructuredOutput = try container.decode(Bool.self, forKey: .supportsStructuredOutput)
        sortOrder = try container.decode(Int.self, forKey: .sortOrder)
        // Default to UNTESTED when the backend omits the field (older engines).
        tested = try container.decodeIfPresent(Bool.self, forKey: .tested) ?? false
        requiresGenerativeModel = try container.decodeIfPresent(
            Bool.self, forKey: .requiresGenerativeModel) ?? false
        parallelism = try container.decodeIfPresent(String.self, forKey: .parallelism)
        writes = try container.decodeIfPresent([String].self, forKey: .writes) ?? []
        anchorsAt = try container.decodeIfPresent(String.self, forKey: .anchorsAt)
        modelKind = try container.decodeIfPresent(String.self, forKey: .modelKind)
    }

    /// Memberwise initializer for creating ToolInfo from code
    public init(
        name: String,
        displayName: String,
        description: String,
        category: String,
        icon: String,
        color: String,
        inputPorts: [PortInfo],
        outputPorts: [PortInfo],
        configSchema: [String: AnyCodableValue] = [:],
        configDefaults: [String: AnyCodableValue] = [:],
        defaultOutputSchema: [String: AnyCodableValue]? = nil,
        defaultPrompt: String? = nil,
        usesLLM: Bool,
        supportsBatch: Bool,
        supportsStreaming: Bool,
        supportsStructuredOutput: Bool,
        sortOrder: Int,
        tested: Bool = false,
        requiresGenerativeModel: Bool = false,
        parallelism: String? = nil,
        writes: [String] = [],
        anchorsAt: String? = nil,
        modelKind: String? = nil
    ) {
        self.name = name
        self.displayName = displayName
        self.description = description
        self.category = category
        self.icon = icon
        self.color = color
        self.inputPorts = inputPorts
        self.outputPorts = outputPorts
        self.configSchema = configSchema
        self.configDefaults = configDefaults
        self.defaultOutputSchema = defaultOutputSchema
        self.defaultPrompt = defaultPrompt
        self.usesLLM = usesLLM
        self.requiresGenerativeModel = requiresGenerativeModel
        self.supportsBatch = supportsBatch
        self.supportsStreaming = supportsStreaming
        self.supportsStructuredOutput = supportsStructuredOutput
        self.sortOrder = sortOrder
        self.tested = tested
        self.parallelism = parallelism
        self.writes = writes
        self.anchorsAt = anchorsAt
        self.modelKind = modelKind
    }
}

/// Codable wrapper for Any values in config schemas
public enum AnyCodableValue: Codable, Hashable {
    case string(String)
    case int(Int)
    case double(Double)
    case bool(Bool)
    case array([AnyCodableValue])
    case dictionary([String: AnyCodableValue])
    case null

    public init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if let string = try? container.decode(String.self) {
            self = .string(string)
        } else if let int = try? container.decode(Int.self) {
            self = .int(int)
        } else if let double = try? container.decode(Double.self) {
            self = .double(double)
        } else if let bool = try? container.decode(Bool.self) {
            self = .bool(bool)
        } else if let array = try? container.decode([AnyCodableValue].self) {
            self = .array(array)
        } else if let dict = try? container.decode([String: AnyCodableValue].self) {
            self = .dictionary(dict)
        } else if container.decodeNil() {
            self = .null
        } else {
            throw DecodingError.typeMismatch(
                AnyCodableValue.self,
                DecodingError.Context(codingPath: decoder.codingPath, debugDescription: "Unsupported type")
            )
        }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .string(let value):
            try container.encode(value)
        case .int(let value):
            try container.encode(value)
        case .double(let value):
            try container.encode(value)
        case .bool(let value):
            try container.encode(value)
        case .array(let value):
            try container.encode(value)
        case .dictionary(let value):
            try container.encode(value)
        case .null:
            try container.encodeNil()
        }
    }
}

public struct PortInfo: Codable, Identifiable, Hashable {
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

/// How a workflow folder presents in the capability bar, as the engine
/// describes it (`GET /api/workflows/folders`). Order and glyph are DATA —
/// a folder the engine has not described still appears, after the known
/// route and with a fallback glyph.
public struct WorkflowFolderInfo: Codable, Identifiable, Hashable {
    public init(path: String, displayName: String, sortOrder: Int, icon: String) {
        self.path = path
        self.displayName = displayName
        self.sortOrder = sortOrder
        self.icon = icon
    }

    public var id: String { path }
    public let path: String
    public let displayName: String
    public let sortOrder: Int
    public let icon: String

    /// The bar groups by top-level folder name, so that is the key.
    public var familyKey: String {
        let trimmed = path.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        return trimmed.split(separator: "/").first.map(String.init) ?? trimmed
    }
}
