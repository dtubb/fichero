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
            // Client.swift and Types.swift under Generated/ are committed output of the pinned generator in
            // tools/openapi-generator (tools/openapi-generator/regenerate.sh); no build step writes them. The
            // contract and generator config are its inputs, not resources.
            exclude: ["openapi.json", "openapi-generator-config.yaml"]
        ),
        .testTarget(
            name: "FicheroAPIClientTests",
            dependencies: ["FicheroAPIClient"]
        ),
    ]
)
