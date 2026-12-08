// swift-tools-version: 6.2
import PackageDescription

// The app's models and services that name no view type, built apart from the app so their tests run
// with `swift test --package-path fichero/fichero-core` and no app host (code-org.core.package).
// Sources compile as the `Fichero` target does: Swift 6 mode, no default actor isolation, no upcoming
// feature. Tests compile as `FicheroTests` does: Swift 5 mode, MainActor default isolation
// (code-org.core.settings-match-the-target).
let package = Package(
    name: "FicheroCore",
    platforms: [
        .macOS("26.0"),
        .iOS("27.0")
    ],
    products: [
        .library(
            name: "FicheroCore",
            targets: ["FicheroCore"]
        )
    ],
    dependencies: [
        .package(path: "../fichero-api-client")
    ],
    targets: [
        .target(
            name: "FicheroCore",
            dependencies: [
                .product(name: "FicheroAPIClient", package: "fichero-api-client")
            ],
            swiftSettings: [
                .swiftLanguageMode(.v6)
            ]
        ),
        .testTarget(
            name: "FicheroCoreTests",
            dependencies: ["FicheroCore"],
            swiftSettings: [
                .swiftLanguageMode(.v5),
                .defaultIsolation(MainActor.self)
            ]
        )
    ]
)
