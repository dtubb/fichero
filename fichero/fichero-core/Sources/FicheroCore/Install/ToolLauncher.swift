import Foundation

/// What the installed `fichero` and `fichero-mcp` wrappers run (#8356): the signed engine binary a release build
/// embeds, or, in a Dev Local build that embeds none, the checkout's own Python running the module, which is the
/// code the dev engine runs. A build with neither cannot install working tools, so it says why. Pure: the file
/// system is passed in.
public enum ToolLauncher: Equatable, Sendable {
    case embedded(binary: String)
    case devLocal(python: String, checkout: String)
    case unavailable(reason: String)

    public static func choose(
        bundlePath: String,
        checkout: String?,
        python: String?,
        fileExists: (String) -> Bool
    ) -> ToolLauncher {
        let binary = bundlePath + "/Contents/Resources/Fichero Server.app/Contents/MacOS/Fichero Server"
        if fileExists(binary) { return .embedded(binary: binary) }
        guard let checkout, !checkout.isEmpty else {
            return .unavailable(
                reason: "This build has no embedded Fichero Server and no dev checkout, so the tools would not run.")
        }
        guard let python, !python.isEmpty, fileExists(python) else {
            return .unavailable(
                reason: "This Dev Local build has no working engine Python; "
                    + "set FICHERO_PYTHON_BIN or create \(checkout)/fichero-server/.venv.")
        }
        return .devLocal(python: python, checkout: checkout)
    }

    public var reason: String? {
        if case .unavailable(let reason) = self { return reason }
        return nil
    }

    /// The wrapper's text for `module` (`fichero_cli` or `fichero_mcp.server`); nil when unavailable.
    public func script(module: String, bundlePath: String) -> String? {
        let header = "#!/bin/sh\n# Installed by Fichero (\(bundlePath)).\n"
            + "# Re-run Fichero ▸ Install Command-Line & MCP Tools… after moving the app.\n"
        switch self {
        case .embedded(let binary):
            return header + "export FICHERO_RUN_MODULE=\(module)\nexec \"\(binary)\" \"$@\"\n"
        case .devLocal(let python, let checkout):
            let paths = ["fichero-cli", "fichero-mcp", "fichero-server"]
                .map { "\(checkout)/\($0)/src" }.joined(separator: ":")
            return header + "export PYTHONPATH=\"\(paths)\"\nexec \"\(python)\" -m \(module) \"$@\"\n"
        case .unavailable:
            return nil
        }
    }

    /// The MCP `initialize` request the post-install handshake sends on stdin.
    public static let mcpInitializeRequest = #"{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"#
        + #""protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"fichero-install-check","version":"1"}}}"#

    /// Whether the CLI's `--version` run succeeded; else the exact failure.
    public static func cliCheck(status: Int32, output: String) -> String? {
        let text = output.trimmingCharacters(in: .whitespacesAndNewlines)
        return status == 0 && !text.isEmpty ? nil : "`fichero --version` failed (exit \(status)): \(text)"
    }

    /// Whether the MCP server answered `initialize`; else the exact failure.
    public static func mcpCheck(output: String) -> String? {
        let text = output.trimmingCharacters(in: .whitespacesAndNewlines)
        return output.contains("\"result\"") ? nil : "`fichero-mcp` gave no initialize answer: \(text)"
    }
}
