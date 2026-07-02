import SwiftUI

struct CounterView: View {
    @State private var viewModel = CounterViewModel()

    var body: some View {
        VStack(spacing: 32) {
            Text("\(viewModel.count)")
                .font(.system(size: 80, weight: .bold, design: .rounded))

            HStack(spacing: 24) {
                Button("−") {
                    viewModel.decrement()
                }
                .font(.title)
                .frame(width: 60, height: 60)
                .background(Color.secondary.opacity(0.15))
                .clipShape(Circle())

                Button("+") {
                    viewModel.increment()
                }
                .font(.title)
                .frame(width: 60, height: 60)
                .background(Color.accentColor.opacity(0.15))
                .clipShape(Circle())
            }

            Button("Reset") {
                viewModel.reset()
            }
            .font(.headline)
        }
        .padding()
    }
}

#Preview {
    CounterView()
}
