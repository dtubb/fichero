@testable import FicheroCore
import Foundation
import Testing

@Suite("LibraryOpenPolicy")
struct LibraryOpenPolicyTests {
    private let policy = LibraryOpenPolicy(allowedRoot: URL(fileURLWithPath: "/Volumes/FicheroDev/test-libs"))

    @Test("a library under the allowed root is permitted")
    func underRoot() {
        #expect(policy.permits(URL(fileURLWithPath: "/Volumes/FicheroDev/test-libs/a.fichero")))
    }

    @Test("the owner's real library is refused")
    func ownersLibraryRefused() {
        #expect(!policy.permits(URL(fileURLWithPath: NSHomeDirectory() + "/Documents/Mine.fichero")))
    }

    @Test("a sibling folder sharing the root's name prefix is refused")
    func prefixSibling() {
        #expect(!policy.permits(URL(fileURLWithPath: "/Volumes/FicheroDev/test-libs-real/a.fichero")))
    }

    @Test("dot-dot escapes out of the root are refused")
    func dotDot() {
        #expect(!policy.permits(URL(fileURLWithPath: "/Volumes/FicheroDev/test-libs/../x/a.fichero")))
    }

    @Test("with no root named every library is permitted")
    func noRoot() {
        #expect(LibraryOpenPolicy(allowedRoot: nil).permits(URL(fileURLWithPath: "/anywhere/a.fichero")))
    }
}
