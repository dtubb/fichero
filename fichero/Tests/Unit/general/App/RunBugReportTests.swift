@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// `run.fail.bug-report-destination` and `run.fail.report-shows-then-sends` (#6354): the preview is the engine's report, the zip holds
/// exactly its three parts, and saving writes a file and touches nothing else.
@Suite("Run bug report")
struct RunBugReportTests {
    private func archive() throws -> RunBugReportArchive {
        let json = """
        {"title":"unexpected: Something went wrong.","body":"What stopped, where.",
         "attachments":[{"name":"run.json","text":"{\\"kind\\":\\"unexpected\\"}"},{"name":"log.txt","text":"a problem line"}]}
        """
        return RunBugReportArchive(report: try JSONDecoder().decode(Components.Schemas.BugReport.self, from: Data(json.utf8)))
    }

    @Test("the preview is the engine's title and body, the attachments' names and what is left out")
    func preview() throws {
        let text = try archive().preview
        #expect(text.hasPrefix("unexpected: Something went wrong.\n\nWhat stopped, where."))
        #expect(text.contains("Attached: run.json, log.txt"))
        #expect(text.hasSuffix(RunBugReportArchive.leftOut))
    }

    @Test("the zip holds exactly the three parts, readable by the system's unzip")
    func zipHoldsThreeParts() throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("\(UUID().uuidString).zip")
        defer { try? FileManager.default.removeItem(at: url) }
        try archive().save(to: url)
        let list = Process()
        list.executableURL = URL(fileURLWithPath: "/usr/bin/unzip")
        list.arguments = ["-t", url.path]
        let pipe = Pipe()
        list.standardOutput = pipe
        try list.run()
        list.waitUntilExit()
        let out = String(bytes: pipe.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
        #expect(list.terminationStatus == 0)
        for name in ["report.txt", "run.json", "log.txt"] { #expect(out.contains("testing: \(name)")) }
        #expect(try archive().parts.map(\.name) == ["report.txt", "run.json", "log.txt"])
    }

    @Test("the crc is the standard one and the same report packs to the same bytes")
    func crcAndDeterminism() throws {
        #expect(RunBugReportArchive.crc32(Data("123456789".utf8)) == 0xCBF4_3926)
        #expect(try archive().zip == archive().zip)
    }

    @Test("the file is named fichero-bug-<date>-<kind>.zip")
    func name() {
        let date = Date(timeIntervalSince1970: 1_800_000_000)
        let name = RunBugReportArchive.fileName(kind: "unexpected", on: date)
        #expect(name.hasPrefix("fichero-bug-"))
        #expect(name.hasSuffix("-unexpected.zip"))
    }
}
