package com.example.wristtempo;

/**
 * Assembles the greeting shown on the watch face.
 *
 * <p>Pure logic with no Android imports, so Maven builds it without the Android SDK.
 */
public final class Greeting {

  private Greeting() {
    // Static utility class: not instantiable.
  }

  /**
   * Returns the greeting assembled from the project name.
   *
   * @param projectName the name to greet from
   * @return the assembled greeting, e.g. {@code "Hello from wear!"}
   */
  public static String greet(final String projectName) {
    return "Hello from " + projectName + "!";
  }
}
