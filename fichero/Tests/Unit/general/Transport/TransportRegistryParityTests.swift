//
//  TransportRegistryParityTests.swift
//  FicheroTests
//
//  spec: transport-http-uds -- transport.same-registry (#8957). Owner ruling 2026-12-30: registry parity is
//  checked on the engine side only (`test_registry_is_identical_across_uds_https_and_in_memory`); the app
//  shows what the engine reports. This pins that the app holds no parity check of its own, so a second,
//  app-side copy of the engine's check cannot grow back unnoticed.
//

@testable import Fichero
import XCTest

final class TransportRegistryParityTests: XCTestCase {
    func testTheAppHoldsNoRegistryParityCheckOfItsOwn() throws {
        let files = try AppSource.swiftFiles(under: "fichero")
        XCTAssertGreaterThan(files.count, 100, "the scan walked \(files.count) files: the path is wrong")
        let offenders = files.filter {
            let code = $0.code.lowercased()
            return code.contains("registryparity") || code.contains("registry parity")
        }
        XCTAssertTrue(offenders.isEmpty, "app-side registry parity check in: \(offenders.map(\.path))")
    }
}
