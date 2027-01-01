import FicheroCore
import Foundation
import Testing

/// `runs.name.dates-are-absolute` (#9545): a date and time, never "2 hours ago", and the year only when it is not this year.
struct RunNameDateTests {
    private var calendar: Calendar {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = TimeZone(identifier: "UTC")!
        return cal
    }

    private func date(_ year: Int, _ month: Int, _ day: Int, _ hour: Int, _ minute: Int) -> Date {
        calendar.date(from: DateComponents(year: year, month: month, day: day, hour: hour, minute: minute))!
    }

    /// The text with the narrow no-break space newer systems put before AM/PM read as a plain space, and the system's
    /// word between date and time ("Dec 31, 2026 at 11:59 PM") read as the comma the other forms carry.
    private func text(_ when: Date, now: Date) -> String {
        RunNameDate.text(when, now: now, calendar: calendar, locale: Locale(identifier: "en_US"))
            .replacingOccurrences(of: "\u{202F}", with: " ").replacingOccurrences(of: "\u{00A0}", with: " ")
            .replacingOccurrences(of: " at ", with: ", ")
    }

    @Test("runs.name.dates-are-absolute: today and earlier this year read as day, month and time, without the year")
    func thisYear() {
        let now = date(2027, 5, 20, 12, 0)
        #expect(text(date(2027, 5, 20, 9, 41), now: now) == "May 20, 9:41 AM")
        #expect(text(date(2027, 1, 3, 14, 5), now: now) == "Jan 3, 2:05 PM")
    }

    @Test("runs.name.dates-are-absolute: a date from last year carries the year")
    func lastYear() {
        let now = date(2027, 5, 20, 12, 0)
        #expect(text(date(2026, 12, 31, 23, 59), now: now) == "Dec 31, 2026, 11:59 PM")
    }

    @Test("runs.name.dates-are-absolute: a reading made a moment ago is a date, not a relative phrase")
    func neverRelative() {
        let now = date(2027, 5, 20, 12, 0)
        #expect(text(now.addingTimeInterval(-30), now: now) == "May 20, 11:59 AM")
    }

    @Test("runs.name.dates-are-absolute: a second call with the same inputs gives the same text")
    func cachedFormatterAgrees() {
        let now = date(2027, 5, 20, 12, 0)
        #expect(text(date(2027, 2, 2, 8, 0), now: now) == text(date(2027, 2, 2, 8, 0), now: now))
    }
}
