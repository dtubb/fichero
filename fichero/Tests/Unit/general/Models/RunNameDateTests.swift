@testable import Fichero
import FicheroCore
import Foundation
import Testing

/// `runs.name.dates-are-absolute` (#9545): a date and time, never "2 hours ago", and the year only when it is not this year.
@MainActor
struct RunNameDateTests {
    private var calendar: Calendar {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = TimeZone(identifier: "UTC")!
        return cal
    }
    private let locale = Locale(identifier: "en_US")

    private func date(_ year: Int, _ month: Int, _ day: Int, _ hour: Int, _ minute: Int) -> Date {
        calendar.date(from: DateComponents(year: year, month: month, day: day, hour: hour, minute: minute))!
    }

    private func text(_ when: Date, now: Date) -> String {
        RunNameDate.text(when, now: now, calendar: calendar, locale: locale)
    }

    @Test("today, earlier this year and last year each carry day, month and time; only last year carries the year")
    func threeForms() {
        let now = date(2027, 5, 20, 12, 0)
        let today = text(date(2027, 5, 20, 9, 41), now: now)
        let thisYear = text(date(2027, 1, 3, 14, 5), now: now)
        let lastYear = text(date(2026, 12, 31, 23, 59), now: now)
        #expect(today.contains("May") && today.contains("20") && today.contains("9:41"))
        #expect(thisYear.contains("Jan") && thisYear.contains("3") && thisYear.contains("2:05"))
        #expect(lastYear.contains("Dec") && lastYear.contains("31") && lastYear.contains("11:59"))
        #expect(!today.contains("2027") && !thisYear.contains("2027"))
        #expect(lastYear.contains("2026"))
    }

    @Test("a reading made a moment ago is still a date, not a relative phrase")
    func neverRelative() {
        let now = date(2027, 5, 20, 12, 0)
        let words = text(now.addingTimeInterval(-30), now: now)
        #expect(!words.lowercased().contains("ago") && !words.lowercased().contains("now"))
    }

    @Test("a line's versions caption ends with the formatter's text")
    func lineVersionsCaption() {
        var reading = InspectorText.Reading(id: "r", kind: "transcription", content: "x", maker: "workflow", author: nil,
                                            guideline: nil, pairId: nil, pairRole: nil)
        let made = Date(timeIntervalSinceNow: -3 * 86_400)
        reading.createdAt = made
        #expect(ReaderLineVersions.caption(reading).hasSuffix(RunNameDate.text(made)))
    }
}
