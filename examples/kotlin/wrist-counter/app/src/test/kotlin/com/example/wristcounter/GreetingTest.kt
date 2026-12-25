package com.example.wristcounter

import org.junit.Assert.assertEquals
import org.junit.Test

/** Verifies the greeting interpolation logic in Greeting.kt. */
class GreetingTest {
    @Test
    fun greetingIsAssembledFromProjectName() {
        // greeting() interpolates its argument, so this verifies real
        // logic rather than comparing two identical literals.
        val project = "wrist-counter"
        assertEquals("Hello from " + project + "!", greeting(project))
    }

    @Test
    fun greetingReflectsAnArbitraryName() {
        assertEquals("Hello from wear!", greeting("wear"))
    }
}
