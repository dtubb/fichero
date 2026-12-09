import SwiftUI

/// The page's display switches, as the mounted canvas (an image or a PDF page) hands them to its bottom bar. Nil
/// switch: the canvas has no such layer, so the menu leaves it out.
struct SourceShowSwitches {
    var image: Binding<Bool>?
    var annotations: Binding<Bool>?
    var wordBoxes: Binding<Bool>?
    var regions: Binding<Bool>?
    var lines: Binding<Bool>?
    var baselines: Binding<Bool>?
    var selection: Binding<Bool>?
    var inlineText: Binding<Bool>?
    var orderNumbers: Binding<Bool>?
    var boundingBoxes: Binding<Bool>?
    var shadeByOrder: Binding<Bool>?
    /// Each region's hue, first to last (#5426).
    var regionLegend: [Int] = []

    /// Whether Show ▸ has anything to switch: false for a page still loading or whose original failed to load, where
    /// the menu stays in place and says so (`source.preview.what-to-show-always-there`, #6010).
    var hasSwitches: Bool { wordBoxes != nil || annotations != nil || image != nil }
}
