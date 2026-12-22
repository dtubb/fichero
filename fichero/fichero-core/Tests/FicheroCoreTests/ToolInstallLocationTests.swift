@testable import FicheroCore
import Testing

@Suite("ToolInstallLocation (#8205)")
struct ToolInstallLocationTests {
    private let home = "/h/me"
    private let path = "/usr/bin:/bin:/usr/local/bin"

    private func choose(existing: Set<String>, writable: Set<String>, path: String? = nil) -> ToolInstallLocation {
        ToolInstallLocation.choose(
            home: home, path: path ?? self.path,
            isWritableDirectory: { writable.contains($0) }, directoryExists: { existing.contains($0) }
        )
    }

    @Test func aWritableUsrLocalBinIsChosenFirst() {
        let all: Set = ["/usr/local/bin", "/opt/homebrew/bin", "/h/me/.local/bin"]
        let location = choose(existing: all, writable: all)
        #expect(location.directory == "/usr/local/bin")
        #expect(!location.needsCreating)
        #expect(location.onPath)
    }

    @Test func homebrewBinIsNextWhenUsrLocalBinIsNotWritable() {
        let location = choose(existing: ["/usr/local/bin", "/opt/homebrew/bin"], writable: ["/opt/homebrew/bin"])
        #expect(location.directory == "/opt/homebrew/bin")
        #expect(!location.onPath)
    }

    @Test func aStandardAccountFallsToTheHomeLocalBin() {
        let location = choose(existing: ["/usr/local/bin", "/h/me/.local/bin"], writable: ["/h/me/.local/bin"])
        #expect(location.directory == "/h/me/.local/bin")
        #expect(!location.needsCreating)
    }

    @Test func homeBinIsUsedWhenOnlyItExists() {
        let location = choose(existing: ["/h/me/bin"], writable: ["/h/me/bin"])
        #expect(location.directory == "/h/me/bin")
        #expect(!location.needsCreating)
    }

    @Test func noWritableFolderProposesTheHomeLocalBinToCreate() {
        let location = choose(existing: ["/usr/local/bin"], writable: [])
        #expect(location.directory == "/h/me/.local/bin")
        #expect(location.needsCreating)
    }

    @Test func aMissingSystemFolderIsNeverChosen() {
        let location = choose(existing: [], writable: ["/usr/local/bin", "/opt/homebrew/bin"])
        #expect(location.directory == "/h/me/.local/bin")
        #expect(location.needsCreating)
    }

    @Test func onPathIgnoresATrailingSlash() {
        #expect(ToolInstallLocation.isOnPath("/usr/local/bin", path: "/bin:/usr/local/bin/"))
        #expect(!ToolInstallLocation.isOnPath("/usr/local/bin", path: "/bin:/usr/local/binx"))
        #expect(!ToolInstallLocation.isOnPath("/x", path: ""))
    }

    @Test func theSentenceSaysWhetherTheFolderIsOnThePathAndGivesTheLine() {
        let off = ToolInstallLocation(directory: "/h/me/.local/bin", needsCreating: true, onPath: false)
        #expect(off.pathSentence(home: home).contains("is not on your PATH"))
        #expect(off.pathSentence(home: home).contains("export PATH=\"$HOME/.local/bin:$PATH\""))
        let listed = ToolInstallLocation(directory: "/usr/local/bin", needsCreating: false, onPath: true)
        #expect(listed.pathSentence(home: home).contains("is on your PATH"))
    }
}
