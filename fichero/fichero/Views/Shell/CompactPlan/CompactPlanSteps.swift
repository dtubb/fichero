import Foundation

enum CompactPlanSteps {
    /// Plan pushes the Leads list.
    static func openPlan() -> CompactPlanStep { .plan(.leads) }

    /// A row pushes its detail; a row that stands for a document pushes that
    /// document's Source.
    static func openRow(in view: CompactPlanView, isDocument: Bool) -> CompactPlanStep {
        isDocument ? .source : .rowDetail(view)
    }

    /// A swipe left moves to the next view, right to the previous; `nil` at
    /// either end. Only a Plan list swipes.
    static func swipe(from step: CompactPlanStep, toward next: Bool) -> CompactPlanStep? {
        guard case .plan(let view) = step,
              let index = CompactPlanView.allCases.firstIndex(of: view) else { return nil }
        let target = next ? index + 1 : index - 1
        guard CompactPlanView.allCases.indices.contains(target) else { return nil }
        return .plan(CompactPlanView.allCases[target])
    }
}
