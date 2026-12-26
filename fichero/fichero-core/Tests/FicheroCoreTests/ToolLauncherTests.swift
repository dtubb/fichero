@testable import FicheroCore
import Testing

@Suite("ToolLauncher (#8356)")
struct ToolLauncherTests {
    private let embedded = "/A/Fichero.app/Contents/Resources/Fichero Server.app/Contents/MacOS/Fichero Server"

    @Test func aBundleWithTheEmbeddedServerExecsIt() {
        let launcher = ToolLauncher.choose(bundlePath: "/A/Fichero.app", checkout: nil, python: nil, fileExists: { $0 == embedded })
        #expect(launcher == .embedded(binary: embedded))
        #expect(launcher.script(module: "fichero_cli", bundlePath: "/A/Fichero.app")!.contains("FICHERO_RUN_MODULE=fichero_cli"))
    }

    @Test func aBundleWithoutItRunsTheCheckoutsPythonOnTheModule() {
        let launcher = ToolLauncher.choose(bundlePath: "/A/Fichero.app", checkout: "/C", python: "/C/py", fileExists: { $0 == "/C/py" })
        let script = launcher.script(module: "fichero_mcp.server", bundlePath: "/A/Fichero.app")!
        #expect(script.contains("exec \"/C/py\" -m fichero_mcp.server"))
        #expect(script.contains("/C/fichero-server/src"))
        #expect(!script.contains("Fichero Server.app"))
    }

    @Test func aBundleWithNeitherIsUnavailableWithASentence() {
        let none = ToolLauncher.choose(bundlePath: "/A/Fichero.app", checkout: nil, python: nil, fileExists: { _ in false })
        #expect(none.reason != nil)
        #expect(none.script(module: "fichero_cli", bundlePath: "/A") == nil)
        let noPython = ToolLauncher.choose(bundlePath: "/A/Fichero.app", checkout: "/C", python: "/C/py", fileExists: { _ in false })
        #expect(noPython.reason?.contains("Python") == true)
    }

    @Test func theSelfChecksNameTheExactFailure() {
        #expect(ToolLauncher.cliCheck(status: 0, output: "2026.7.24\n") == nil)
        #expect(ToolLauncher.cliCheck(status: 126, output: "No such file or directory")!.contains("No such file or directory"))
        #expect(ToolLauncher.mcpCheck(output: "{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{}}") == nil)
        #expect(ToolLauncher.mcpCheck(output: "")!.contains("no initialize answer"))
    }

    @Test func installingAgainFromAMovedAppWritesTheNewBundlePath() {
        let launcher = ToolLauncher.choose(bundlePath: "/B/Fichero.app", checkout: "/C", python: "/C/py", fileExists: { $0 == "/C/py" })
        let before = launcher.script(module: "fichero_cli", bundlePath: "/A/Fichero.app")!
        let after = launcher.script(module: "fichero_cli", bundlePath: "/B/Fichero.app")!
        #expect(before.contains("Installed by Fichero (/A/Fichero.app)"))
        #expect(after.contains("Installed by Fichero (/B/Fichero.app)") && !after.contains("/A/Fichero.app"))
    }
}
