//
//  FicheroActionCommand.swift
//  Fichero
//
//  The one command class behind every generated engine verb in the dictionary
//  (`scripts/check_sdef_current.py --write`, #5262). A verb that changes a library is not written by
//  hand: this class looks up its action name in `ActionVerbTable`, takes the direct
//  parameter as the action's JSON params and sends it through `ActionLibraryService.invokeAction`
//  to `POST /api/actions/invoke`, so it is gated and audited like the CLI and MCP.
//

#if os(macOS)
import Cocoa
import Foundation

@objc(FicheroActionCommand)
class FicheroActionCommand: NSScriptCommand {
    override func performDefaultImplementation() -> Any? {
        let verb = commandDescription.commandName
        guard let action = ActionVerbTable.actionForVerb[verb] else {
            scriptErrorNumber = NSInternalScriptError
            scriptErrorString = "No engine action is registered for the verb \"\(verb)\"."
            return nil
        }
        let text = (directParameter as? String) ?? "{}"
        do {
            return try runAsyncWithoutBlocking { () async throws -> String in
                let result = try await AppleScriptBridge.shared.actions.invokeAction(
                    name: action, paramsJSON: text, client: "applescript"
                )
                return result.resultJSON ?? "{}"
            }
        } catch {
            scriptErrorNumber = NSInternalScriptError
            scriptErrorString = error.localizedDescription
            return nil
        }
    }
}
#endif
