import Foundation

/// The app's one conversion from a text view's offsets to the engine's (`etp.statement.anchor-offsets-are-half-open-code-points`):
/// a text view and the page's JavaScript count UTF-16 units, the engine counts Unicode code points (a Python `str`
/// index). Every request that sends the engine an offset measured in the app calls it.
public enum CodePointOffset {
    /// `utf16Offset` into `text` in code points. Nil when it is outside the text or falls between the two units of a
    /// character outside the Basic Multilingual Plane: such an offset names no place in the engine's string.
    public static func of(utf16 utf16Offset: Int, in text: String) -> Int? {
        let units = text.utf16
        guard utf16Offset >= 0,
              let index = units.index(units.startIndex, offsetBy: utf16Offset, limitedBy: units.endIndex),
              let scalar = index.samePosition(in: text.unicodeScalars) else { return nil }
        return text.unicodeScalars.distance(from: text.unicodeScalars.startIndex, to: scalar)
    }
}
