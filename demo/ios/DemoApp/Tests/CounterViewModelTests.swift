import XCTest
@testable import DemoApp

final class CounterViewModelTests: XCTestCase {
    func testIncrementIncreasesCount() {
        let vm = CounterViewModel()
        vm.increment()
        vm.increment()
        XCTAssertEqual(vm.count, 2)
    }

    func testDecrementDecreasesCount() {
        let vm = CounterViewModel()
        vm.increment()
        vm.increment()
        vm.decrement()
        XCTAssertEqual(vm.count, 1)
    }

    func testDecrementClampsAtZero() {
        let vm = CounterViewModel()
        vm.decrement()
        XCTAssertEqual(vm.count, 0)
    }

    func testResetReturnsCountToZero() {
        let vm = CounterViewModel()
        vm.increment()
        vm.increment()
        vm.increment()
        vm.increment()
        vm.increment()
        vm.reset()
        XCTAssertEqual(vm.count, 0)
    }
}
