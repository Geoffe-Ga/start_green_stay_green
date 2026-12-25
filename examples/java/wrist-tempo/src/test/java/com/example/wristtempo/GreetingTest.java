package com.example.wristtempo;

import static org.junit.Assert.assertEquals;

import org.junit.Test;

/** Verifies the greeting assembly logic in {@link Greeting}. */
public class GreetingTest {

  @Test
  public void greetingIsAssembledFromProjectName() {
    // greet() concatenates its argument, so this checks real logic
    // rather than comparing two identical literals.
    final String project = "wrist-tempo";
    assertEquals("Hello from " + project + "!", Greeting.greet(project));
  }

  @Test
  public void greetingReflectsAnArbitraryName() {
    assertEquals("Hello from wear!", Greeting.greet("wear"));
  }
}
