import SwiftUI

struct CounterView: View {
    @State private var viewModel = CounterViewModel()

    var body: some View {
        VStack(spacing: 32) {
            Text("\(viewModel.count)")
                .font(DesignTokens.Typography.display)
                .foregroundColor(DesignTokens.Color.onBackground)

            HStack(spacing: 24) {
                OXButton(title: "−", action: { viewModel.decrement() })
                OXButton(title: "+", action: { viewModel.increment() })
            }

            OXButton(title: "Reset", action: { viewModel.reset() })
        }
        .padding()
    }
}

#Preview {
    CounterView()
}
