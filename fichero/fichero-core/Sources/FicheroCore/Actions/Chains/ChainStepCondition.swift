import Foundation

/// Condition for executing a chain step
public struct ChainStepCondition: Codable, Equatable, Hashable {
    public var expression: String
    public var trueStep: String?
    public var falseStep: String?

    public init(expression: String, trueStep: String? = nil, falseStep: String? = nil) {
        self.expression = expression
        self.trueStep = trueStep
        self.falseStep = falseStep
    }

    public enum CodingKeys: String, CodingKey {
        case expression
        case trueStep = "true_step"
        case falseStep = "false_step"
    }
}
