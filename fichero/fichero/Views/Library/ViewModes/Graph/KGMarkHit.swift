import CoreGraphics

/// Which mark a tap on the timeline chose. Works on plot x positions so the
/// tolerance is in points, not in time.
enum KGMarkHit {
    /// Index of the mark whose x is nearest `tapX`, or `nil` when none is within
    /// `tolerance` points. Ties go to the earlier index.
    static func nearestIndex(tapX: CGFloat, markXs: [CGFloat], tolerance: CGFloat) -> Int? {
        var best: (index: Int, distance: CGFloat)?
        for (index, markX) in markXs.enumerated() {
            let distance = abs(markX - tapX)
            guard distance <= tolerance else { continue }
            if best == nil || distance < best!.distance { best = (index, distance) }
        }
        return best?.index
    }
}
