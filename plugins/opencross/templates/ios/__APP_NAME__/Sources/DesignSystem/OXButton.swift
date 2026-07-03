import SwiftUI

struct OXButton: View {
    let title: String
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title)
                .font(DesignTokens.Typography.body)
                .foregroundColor(DesignTokens.Color.onPrimary)
                .padding(.vertical, DesignTokens.Spacing.sm)
                .padding(.horizontal, DesignTokens.Spacing.md)
                .background(DesignTokens.Color.primary)
                .cornerRadius(DesignTokens.Radius.md)
        }
        .buttonStyle(.plain)
    }
}

#Preview {
    OXButton(title: "Preview Button", action: {})
        .padding()
}
