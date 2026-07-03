package __PACKAGE__

import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import __PACKAGE__.designsystem.OXButton

// Even with no baseline image, Roborazzi captures and stores on the first run — no comparison failure.
// Storage path: app/build/outputs/roborazzi/
// Regenerate the baseline: ./gradlew :app:recordRoborazziDebug
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class ScreenshotSmokeTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun testOXButtonSnapshot() {
        composeRule.setContent {
            OXButton(title = "Test Button", onClick = {})
        }
        composeRule.onRoot().captureRoboImage()
    }
}
