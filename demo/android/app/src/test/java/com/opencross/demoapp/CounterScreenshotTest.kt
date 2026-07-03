package com.opencross.demoapp

import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import com.opencross.demoapp.features.counter.CounterScreen
import com.opencross.demoapp.features.counter.CounterViewModel

// Roborazzi는 기준 이미지가 없어도 첫 실행 시 캡처 후 저장한다 — 비교 실패 없음.
// 저장 경로: app/build/outputs/roborazzi/testCounterMain.png
// 기준 이미지 재생성: ./gradlew :app:recordRoborazziDebug
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class CounterScreenshotTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun counterMain() {
        composeRule.setContent {
            CounterScreen(viewModel = CounterViewModel())
        }
        val outputDir = System.getProperty(
            "roborazzi.output.dir",
            "${System.getProperty("user.dir")}/build/outputs/roborazzi"
        )
        composeRule.onRoot().captureRoboImage(filePath = "$outputDir/testCounterMain.png")
    }
}
