import Foundation

/// The one date-and-time text for a reading, pass, artifact or run in every list (`runs.name.dates-are-absolute`, #9545):
/// day, month and time, and the year when it is not the current year. Never a relative phrase.
public enum RunNameDate {
    /// One formatter per template, locale, calendar and zone: a list calls this for every row of every redraw.
    /// `NSCache` and `DateFormatter.string(from:)` are thread-safe; the compiler cannot see it (`NSCache` is not `Sendable`).
    nonisolated(unsafe) private static let formatters = NSCache<NSString, DateFormatter>()

    public static func text(
        _ date: Date, now: Date = Date(), calendar: Calendar = .current, locale: Locale = .autoupdatingCurrent
    ) -> String {
        let sameYear = calendar.component(.year, from: date) == calendar.component(.year, from: now)
        let template = sameYear ? "MMMdjmm" : "MMMdyyyyjmm"
        let key = "\(template)|\(locale.identifier)|\(calendar.identifier)|\(calendar.timeZone.identifier)" as NSString
        if let cached = formatters.object(forKey: key) { return cached.string(from: date) }
        let formatter = DateFormatter()
        formatter.locale = locale
        formatter.calendar = calendar
        formatter.timeZone = calendar.timeZone
        formatter.setLocalizedDateFormatFromTemplate(template)
        formatters.setObject(formatter, forKey: key)
        return formatter.string(from: date)
    }
}
