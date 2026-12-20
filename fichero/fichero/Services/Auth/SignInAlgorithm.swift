import Foundation

/// The sign-in key algorithm the engine accepts, as it names it (`crypto.signin.algorithm-per-key`). One value, so a
/// future algorithm is a change here and in the engine, not a migration.
nonisolated enum SignInAlgorithm {
    static let mlDSA65 = "ml-dsa-65"
}
