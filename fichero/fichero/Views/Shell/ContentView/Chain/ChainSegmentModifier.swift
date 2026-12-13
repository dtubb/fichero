import SwiftUI

/// One segment of ContentView's window chain as its own graph node: SwiftUI evaluates `body` on a fresh frame, so the
/// nested getters of the whole modifier stack no longer run inside one another on the main thread's stack (#7750).
struct ChainSegmentModifier<Output: View>: ViewModifier {
    let build: (Content) -> Output
    func body(content: Content) -> some View { build(content) }
}

#Preview {
    Text("Segment").modifier(ChainSegmentModifier { $0.padding() })
}
