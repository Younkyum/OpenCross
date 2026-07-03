import XCTest
import SnapshotTesting
import SwiftUI
@testable import __APP_NAME__

// When no snapshot files exist (the __Snapshots__ directory), the first run
// records the baseline. Subsequent runs compare against the stored reference
// image and fail on any difference. To force-refresh the baseline, add
// record: true or set the RECORD_SNAPSHOTS=1 environment variable.
final class SnapshotSmokeTests: XCTestCase {
    func testContentViewSnapshot() {
        let view = ContentView()
        assertSnapshot(of: view, as: .image(layout: .device(config: .iPhone13)))
    }
}
