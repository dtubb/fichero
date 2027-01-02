import Foundation

public struct ScheduleConfigRequest: Codable, Sendable {
    public init(
        scheduleType: String,
        cronExpression: String?,
        intervalSeconds: Int?,
        runAt: String?,
        timezone: String,
        startDate: String?,
        endDate: String?,
        maxRuns: Int?
    ) {
        self.scheduleType = scheduleType
        self.cronExpression = cronExpression
        self.intervalSeconds = intervalSeconds
        self.runAt = runAt
        self.timezone = timezone
        self.startDate = startDate
        self.endDate = endDate
        self.maxRuns = maxRuns
    }

    public let scheduleType: String
    public let cronExpression: String?
    public let intervalSeconds: Int?
    public let runAt: String?
    public let timezone: String
    public let startDate: String?
    public let endDate: String?
    public let maxRuns: Int?

    public enum CodingKeys: String, CodingKey {
        case scheduleType = "schedule_type"
        case cronExpression = "cron_expression"
        case intervalSeconds = "interval_seconds"
        case runAt = "run_at"
        case timezone
        case startDate = "start_date"
        case endDate = "end_date"
        case maxRuns = "max_runs"
    }
}
