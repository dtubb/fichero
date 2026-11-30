/// Cross-platform pasteboard / clipboard wrapper.
///
/// **Why this file?**
/// macOS uses `NSPasteboard` (general pasteboard, `NSPasteboard.general`);
/// iOS / iPadOS uses `UIPasteboard` (`.general` singleton). The surface area
/// required by Fichero today is tiny — read and write plain strings — so this
/// wrapper exposes exactly that and nothing more.
///
/// Extend this type with additional UTI flavours (RTF, URL, image) only when a
/// concrete call site needs them (YAGNI). Do NOT reach into `NSPasteboard` or
/// `UIPasteboard` directly from view code; always go through this type so that
/// the iOS port doesn't need scattered `#if os(macOS)` blocks.
///
/// **Usage**
/// ```swift
/// PlatformPasteboard.writeString("Hello, world!")
/// let text = PlatformPasteboard.string() // → "Hello, world!"
/// ```

#if canImport(AppKit)
import AppKit

/// Thin clipboard wrapper over `NSPasteboard.general`.
enum PlatformPasteboard {

    /// Write `string` to the system clipboard, replacing its current contents.
    static func writeString(_ string: String) {
        let pasteboard = NSPasteboard.general
        pasteboard.clearContents()
        pasteboard.setString(string, forType: .string)
    }

    /// Return the first plain-text item on the system clipboard, or `nil` if
    /// the clipboard is empty or contains no plain text.
    static func string() -> String? {
        NSPasteboard.general.string(forType: .string)
    }

    /// Write `data` under the custom `type` and `string` as plain text, replacing the pasteboard's contents.
    /// `named` picks a private pasteboard (tests); nil is the system clipboard.
    static func writeData(_ data: Data, type: String, alongside string: String, named: String? = nil) {
        let pasteboard = named.map { NSPasteboard(name: NSPasteboard.Name($0)) } ?? .general
        pasteboard.clearContents()
        pasteboard.setData(data, forType: NSPasteboard.PasteboardType(type))
        pasteboard.setString(string, forType: .string)
    }

    /// The data under the custom `type`, or nil when the pasteboard holds none.
    static func data(type: String, named: String? = nil) -> Data? {
        let pasteboard = named.map { NSPasteboard(name: NSPasteboard.Name($0)) } ?? .general
        return pasteboard.data(forType: NSPasteboard.PasteboardType(type))
    }

    /// Whether the pasteboard holds the custom `type`: its types are read, not its payload.
    static func holds(type: String) -> Bool {
        NSPasteboard.general.types?.contains(NSPasteboard.PasteboardType(type)) == true
    }
}

#elseif canImport(UIKit)
import UIKit

/// Thin clipboard wrapper over `UIPasteboard.general`.
enum PlatformPasteboard {

    /// Write `string` to the system clipboard, replacing its current contents.
    static func writeString(_ string: String) {
        UIPasteboard.general.string = string
    }

    /// Return the current plain-text clipboard contents, or `nil` if the
    /// clipboard is empty or contains no plain text.
    static func string() -> String? {
        UIPasteboard.general.string
    }

    /// Write `data` under the custom `type` and `string` as plain text, replacing the pasteboard's contents.
    /// `named` picks a private pasteboard (tests); nil is the system clipboard.
    static func writeData(_ data: Data, type: String, alongside string: String, named: String? = nil) {
        let pasteboard = named.flatMap { UIPasteboard(name: UIPasteboard.Name($0), create: true) } ?? .general
        pasteboard.items = [[type: data, "public.utf8-plain-text": string]]
    }

    /// The data under the custom `type`, or nil when the pasteboard holds none.
    static func data(type: String, named: String? = nil) -> Data? {
        let pasteboard = named.flatMap { UIPasteboard(name: UIPasteboard.Name($0), create: true) } ?? .general
        return pasteboard.data(forPasteboardType: type)
    }

    /// Whether the pasteboard holds the custom `type`: its types are read, not its payload.
    static func holds(type: String) -> Bool {
        UIPasteboard.general.contains(pasteboardTypes: [type])
    }
}

#endif
