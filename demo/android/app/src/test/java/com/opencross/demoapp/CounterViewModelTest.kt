package com.opencross.demoapp

import com.opencross.demoapp.features.counter.CounterViewModel
import org.junit.Assert.assertEquals
import org.junit.Test

class CounterViewModelTest {

    @Test
    fun incrementIncreasesCount() {
        val viewModel = CounterViewModel()
        viewModel.increment()
        viewModel.increment()
        assertEquals(2, viewModel.count.value)
    }

    @Test
    fun decrementDecreasesCount() {
        val viewModel = CounterViewModel()
        viewModel.increment()
        viewModel.increment()
        viewModel.decrement()
        assertEquals(1, viewModel.count.value)
    }

    @Test
    fun decrementClampsAtZero() {
        val viewModel = CounterViewModel()
        viewModel.decrement()
        assertEquals(0, viewModel.count.value)
    }

    @Test
    fun resetReturnsCountToZero() {
        val viewModel = CounterViewModel()
        repeat(5) { viewModel.increment() }
        viewModel.reset()
        assertEquals(0, viewModel.count.value)
    }
}
