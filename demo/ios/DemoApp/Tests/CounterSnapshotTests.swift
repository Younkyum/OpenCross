import XCTest
import SnapshotTesting
import SwiftUI
@testable import DemoApp

// 첫 실행 시 __Snapshots__ 디렉토리에 기준 이미지를 기록한다 (record: .missing 기본 동작).
// 이후 실행은 저장된 기준 이미지와 비교하며, 차이가 있으면 테스트가 실패한다.
final class CounterSnapshotTests: XCTestCase {
    func testCounterMain() {
        let view = CounterView()
        assertSnapshot(
            of: view,
            as: .image(layout: .device(config: .iPhone13)),
            named: "counter_main"
        )
    }
}
