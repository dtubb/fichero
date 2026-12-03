import FicheroAPIClient
import Foundation

/// The bug report the engine built, as the person sees it and as the `.zip` they save (`run.fail.report-shows-then-sends`,
/// `run.fail.bug-report-destination`, #6354). The report's text is the engine's; this only lays it out and packs it. Nothing is
/// sent anywhere: the person saves the file and sends it themselves.
struct RunBugReportArchive {
    let report: Components.Schemas.BugReport

    /// What the preview says is left out, in one line.
    static let leftOut = "Left out: file paths, keys and tokens, and the text of your pages."

    /// The preview: the report's title and body, the names of its attachments, and what is left out.
    var preview: String {
        let names = report.attachments.map(\.name).joined(separator: ", ")
        return [report.title, report.body, "Attached: \(names)", Self.leftOut].joined(separator: "\n\n")
    }

    /// The three parts of the file: the body as `report.txt`, then the report's attachments (`run.json`, `log.txt`).
    var parts: [(name: String, data: Data)] {
        [("report.txt", Data(report.body.utf8))] + report.attachments.map { ($0.name, Data($0.text.utf8)) }
    }

    /// `fichero-bug-<date>-<kind>.zip`.
    static func fileName(kind: String, on date: Date = Date()) -> String {
        let day = date.formatted(.iso8601.year().month().day())
        return "fichero-bug-\(day)-\(kind).zip"
    }

    /// A zip of `parts`, stored without compression, with a fixed timestamp so the same report packs to the same bytes.
    var zip: Data {
        var out = Data()
        var central = Data()
        for part in parts {
            let name = Data(part.name.utf8)
            let crc = Self.crc32(part.data)
            let offset = UInt32(out.count)
            out.append(contentsOf: Self.le32(0x0403_4B50) + Self.le16(20) + Self.le16(0x0800) + Self.le16(0) + Self.le16(0)
                + Self.le16(33) + Self.le32(crc) + Self.le32(UInt32(part.data.count)) + Self.le32(UInt32(part.data.count))
                + Self.le16(UInt16(name.count)) + Self.le16(0))
            out.append(name)
            out.append(part.data)
            central.append(contentsOf: Self.le32(0x0201_4B50) + Self.le16(20) + Self.le16(20) + Self.le16(0x0800) + Self.le16(0)
                + Self.le16(0) + Self.le16(33) + Self.le32(crc) + Self.le32(UInt32(part.data.count))
                + Self.le32(UInt32(part.data.count)) + Self.le16(UInt16(name.count)) + Self.le16(0) + Self.le16(0)
                + Self.le16(0) + Self.le16(0) + Self.le32(0) + Self.le32(offset))
            central.append(name)
        }
        let count = UInt16(parts.count)
        let start = UInt32(out.count)
        out.append(central)
        out.append(contentsOf: Self.le32(0x0605_4B50) + Self.le16(0) + Self.le16(0) + Self.le16(count) + Self.le16(count)
            + Self.le32(UInt32(central.count)) + Self.le32(start) + Self.le16(0))
        return out
    }

    /// Writes the zip to `url` (the Save panel's choice). Throws on a write failure; never touches the network.
    func save(to url: URL) throws {
        try zip.write(to: url, options: .atomic)
    }

    private static func le16(_ value: UInt16) -> [UInt8] { [UInt8(value & 0xFF), UInt8(value >> 8)] }
    private static func le32(_ value: UInt32) -> [UInt8] { le16(UInt16(value & 0xFFFF)) + le16(UInt16(value >> 16)) }

    private static let crcTable: [UInt32] = (0..<256).map { index in
        (0..<8).reduce(UInt32(index)) { crc, _ in crc & 1 == 1 ? 0xEDB8_8320 ^ (crc >> 1) : crc >> 1 }
    }

    static func crc32(_ data: Data) -> UInt32 {
        ~data.reduce(~UInt32(0)) { crc, byte in crcTable[Int((crc ^ UInt32(byte)) & 0xFF)] ^ (crc >> 8) }
    }
}
