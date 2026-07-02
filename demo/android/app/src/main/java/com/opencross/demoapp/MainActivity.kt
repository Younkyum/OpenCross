package com.opencross.demoapp

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.lifecycle.ViewModelProvider
import com.opencross.demoapp.features.counter.CounterScreen
import com.opencross.demoapp.features.counter.CounterViewModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val counterViewModel = ViewModelProvider(this)[CounterViewModel::class.java]
        setContent {
            MaterialTheme {
                CounterScreen(viewModel = counterViewModel)
            }
        }
    }
}
