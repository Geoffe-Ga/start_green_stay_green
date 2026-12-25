package com.example.wristtempo;

import android.app.Activity;
import android.os.Bundle;
import android.widget.TextView;

/**
 * Wear OS entry point (legacy Android Wear).
 *
 * <p>Needs the Android SDK: Android Studio or Gradle builds it, not the Maven build.
 *
 * <p>Add src/main/java/ as a source root there so {@link Greeting} resolves.
 *
 * <p>The README explains this under "The two builds".
 */
public class MainActivity extends Activity {

  @Override
  protected void onCreate(final Bundle savedInstanceState) {
    super.onCreate(savedInstanceState);
    setContentView(R.layout.activity_main);
    final String project = "wrist-tempo";
    final TextView greetingView = findViewById(R.id.greeting);
    greetingView.setText(Greeting.greet(project));
  }
}
