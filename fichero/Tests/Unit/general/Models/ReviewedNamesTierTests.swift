@testable import Fichero
import Testing

/// The reviewed-names block in the Models window is dev tier only (#7758).
struct ReviewedNamesTierTests {
    @Test func theBlockIsShownOnTheDevTierOnly() {
        for tier in FeatureTier.allCases {
            #expect(ReviewedNames.isShown(on: tier) == (tier == .dev))
        }
    }
}
