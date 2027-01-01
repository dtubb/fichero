import Foundation

/// The one date-and-time text for a reading, pass, artifact or run in every list (`runs.name.dates-are-absolute`, #9545):
/// day, month and time, and the year when it is not the current year. Never a relative phrase.
public enum RunNameDate {
    public static func text(
        _ date: Date, now: Date = Date(), calendar: Calendar = .current, locale: Locale = .autoupdatingCurrent
    ) -> String {
        let sameYear = calendar.component(.year, from: date) == calendar.component(.year, from: now)
        let formatter = DateFormatter()
        formatter.locale = locale
        formatter.calendar = calendar
        formatter.timeZone = calendar.timeZone
        formatter.setLocalizedDateFormatFromTemplate(sameYear ? "MMMdjmm" : "MMMdyyyyjmm")
        return formatter.string(from: date)
    }
}
