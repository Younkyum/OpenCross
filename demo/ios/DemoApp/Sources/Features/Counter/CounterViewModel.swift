import Observation

@Observable
final class CounterViewModel {
    private(set) var count: Int = 0

    func increment() {
        count += 1
    }

    func decrement() {
        guard count > 0 else { return }
        count -= 1
    }

    func reset() {
        count = 0
    }
}
