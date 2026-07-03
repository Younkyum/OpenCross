import SwiftUI

public struct OXButton: View {
    let label: String
    public init(_ label: String) { self.label = label }
    public var body: some View {
        Button(action: {}) {
            Text(label)
        }
    }
}
