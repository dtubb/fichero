// swift-tools-version: 6.2
import Foundation
import PackageDescription

// Host-less unit tests (no Fichero.app, no GUI session): `swift test` from this directory.
// The same source files the app target compiles (the logic-only closure listed in sources.txt)
// are compiled here as module `Fichero`, so `@testable import Fichero` in the existing tests works
// unchanged, and the matching test files (tests.txt) run as a plain xctest bundle with no TEST_HOST.
// Regenerate the lists with `python3 compute_closure.py`; see README.md.

let here = URL(fileURLWithPath: #filePath).deletingLastPathComponent()

func list(_ name: String) -> [String] {
    let text = (try? String(contentsOf: here.appendingPathComponent(name), encoding: .utf8)) ?? ""
    return text.split(separator: "\n").map(String.init).filter { !$0.isEmpty && !$0.hasPrefix("#") }
}

// Same language settings as the app and FicheroTests targets (Swift 5 mode, MainActor default isolation).
let settings: [SwiftSetting] = [
    .swiftLanguageMode(.v5),
    .defaultIsolation(MainActor.self),
    .enableUpcomingFeature("NonisolatedNonsendingByDefault"),
    .enableUpcomingFeature("InferIsolatedConformances"),
    .enableUpcomingFeature("MemberImportVisibility"),
]

let package = Package(
    name: "FicheroLogic",
    platforms: [.macOS("26.0")],
    products: [.library(name: "Fichero", targets: ["Fichero"])],
    dependencies: [.package(path: "../fichero-api-client")],
    targets: [
        .target(
            name: "Fichero",
            dependencies: [.product(name: "FicheroAPIClient", package: "fichero-api-client")],
            path: "Sources/Fichero",
            sources: list("sources.txt"),
            swiftSettings: settings
        ),
        .testTarget(
            name: "FicheroLogicTests",
            dependencies: [
                "Fichero",
                .product(name: "FicheroAPIClient", package: "fichero-api-client"),
            ],
            path: "Tests/FicheroLogicTests",
            sources: list("tests.txt"),
            swiftSettings: settings
        ),
    ]
)
