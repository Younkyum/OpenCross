package com.opencross.demoapp.designsystem

import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun OXButton(
    title: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Button(
        onClick = onClick,
        modifier = modifier,
        shape = RoundedCornerShape(DesignTokens.Radius.md),
        colors = ButtonDefaults.buttonColors(
            containerColor = DesignTokens.Color.primary,
            contentColor = DesignTokens.Color.onPrimary
        ),
        contentPadding = PaddingValues(
            vertical = DesignTokens.Spacing.sm,
            horizontal = DesignTokens.Spacing.md
        )
    ) {
        Text(
            text = title,
            style = DesignTokens.Typography.body
        )
    }
}
