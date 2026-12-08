@testable import FicheroCore
import Foundation
import Testing

@Suite("FicheroCore package shape")
struct PackageShapeTests {
    @Test func theModuleIsNamedFicheroCore() {
        #expect(FicheroCore.moduleName == "FicheroCore")
    }

    @Test func theManifestHasOneProductAndDependsOnlyOnTheClientPackage() throws {
        let manifest = try String(contentsOf: Self.manifestURL(), encoding: .utf8)
        #expect(manifest.components(separatedBy: ".library(").count == 2)
        #expect(manifest.components(separatedBy: ".package(").count == 2)
        #expect(manifest.contains(".package(path: \"../fichero-api-client\")"))
    }

    /// Walks up from this file to the folder holding `Package.swift`.
    private static func manifestURL(file: String = #filePath) throws -> URL {
        var dir = URL(fileURLWithPath: file).deletingLastPathComponent()
        while dir.path != "/" {
            let candidate = dir.appendingPathComponent("Package.swift")
            if FileManager.default.fileExists(atPath: candidate.path) { return candidate }
            dir = dir.deletingLastPathComponent()
        }
        throw CocoaError(.fileNoSuchFile, userInfo: [NSFilePathErrorKey: file])
    }
}
