// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "FicheroAPIClient",
    platforms: [
        .macOS("26.0"),
        .iOS("27.0")
    ],
    products: [
        .library(
            name: "FicheroAPIClient",
            targets: ["FicheroAPIClient"]
        ),
    ],
    dependencies: [
        // Below 1.13.0 until apple/swift-openapi-generator#947 ships: 1.13 emits `public import` in every generated file
        // and the protocol-only Types.swift warns UnusedImportAccess four times (#968). Lift the cap and re-baseline the
        // generated bucket of check_swift_compiler_warning_ratchet in one commit
        // (spec code-org.ratchet.generated-warnings-fixed-at-source).
        .package(url: "https://github.com/apple/swift-openapi-generator", "1.6.0"..<"1.13.0"),
        .package(url: "https://github.com/apple/swift-openapi-runtime", from: "1.7.0"),
        .package(url: "https://github.com/apple/swift-openapi-urlsession", from: "1.0.0"),
        .package(url: "https://github.com/apple/swift-http-types", from: "1.0.0"),
        // UDS transport: AsyncHTTPClient (pulls SwiftNIO) can dial an AF_UNIX
        // socket via the `http+unix://` URL scheme. Used only for `.uds` mode;
        // the default `.https` path stays on URLSession.
        .package(url: "https://github.com/swift-server/swift-openapi-async-http-client", from: "1.1.0"),
        // Direct AsyncHTTPClient + NIOPosix (already in the graph transitively via
        // the line above) so the UDS transport can pin a NIOPosix (BSD-sockets)
        // event loop instead of AsyncHTTPClient's macOS default NIOTSEventLoopGroup
        // (Network.framework), whose AF_UNIX NWConnection flows fail to establish
        // under Xcode's debug launch. Versions match the resolved pins → no churn.
        .package(url: "https://github.com/swift-server/async-http-client", from: "1.35.0"),
        .package(url: "https://github.com/apple/swift-nio", from: "2.101.0"),
    ],
    targets: [
        .target(
            name: "FicheroAPIClient",
            dependencies: [
                .product(name: "OpenAPIRuntime", package: "swift-openapi-runtime"),
                .product(name: "OpenAPIURLSession", package: "swift-openapi-urlsession"),
                .product(name: "HTTPTypes", package: "swift-http-types"),
                .product(name: "OpenAPIAsyncHTTPClient", package: "swift-openapi-async-http-client"),
                .product(name: "AsyncHTTPClient", package: "async-http-client"),
                .product(name: "NIOPosix", package: "swift-nio"),
            ],
            plugins: [
                .plugin(name: "OpenAPIGenerator", package: "swift-openapi-generator")
            ]
        ),
        .testTarget(
            name: "FicheroAPIClientTests",
            dependencies: ["FicheroAPIClient"]
        ),
    ]
)
