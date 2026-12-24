// swift-tools-version: 5.9
import PackageDescription

// The one pinned copy of the OpenAPI code generator. It is a tool, not a dependency of the app:
// tools/openapi-generator/regenerate.sh runs it to write fichero/fichero-api-client/Sources/FicheroAPIClient/Generated,
// and scripts/check_swift_client_current.py runs it again to prove the committed files match.
// Bumping `exact` means regenerating the client in the same commit.
let package = Package(
    name: "openapi-generator-tool",
    dependencies: [
        .package(url: "https://github.com/apple/swift-openapi-generator", exact: "1.12.2")
    ]
)
