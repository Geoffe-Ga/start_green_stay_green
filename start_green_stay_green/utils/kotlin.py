"""Kotlin/Android toolchain versions for the Wear OS scaffold.

Holds the pinned toolchain versions used across the generated Gradle
(Kotlin DSL) manifests, so the structure, dependencies, and tests
generators share one source of truth.

The Android package/namespace naming helpers
(:func:`~start_green_stay_green.utils.java.android_package` and
:func:`~start_green_stay_green.utils.java.android_package_path`) live in
``utils/java.py``: the sanitization rules are Java's package rules
(Kotlin packages compile to Java packages), and the Java Wear OS
scaffold (#366) shares them.

The scaffold deliberately does NOT generate the Gradle wrapper (``gradlew``,
``gradle/wrapper/gradle-wrapper.jar``): the wrapper jar is a binary artifact
and binary artifacts do not belong in text generators. Generated projects
document running ``gradle wrapper --gradle-version <version>`` once instead.
"""

from __future__ import annotations

# Pinned toolchain versions for the generated Gradle (Kotlin DSL) manifests.
# Chosen as a mutually-compatible stable set: AGP 9.5 requires Gradle 9.6+
# and compiles Kotlin itself, and the Compose compiler plugin's version
# also sets the Kotlin version.
AGP_VERSION = "9.5.0"
KOTLIN_VERSION = "2.5.0"
COMPOSE_BOM_VERSION = "2026.12.00"
WEAR_COMPOSE_VERSION = "1.7.2"
ACTIVITY_COMPOSE_VERSION = "1.13.1"
JUNIT_VERSION = "4.13.2"
GRADLE_WRAPPER_VERSION = "9.6.0"
# Highest API level the Compose libraries above compile against; the app
# still runs on Wear OS 3 (minSdk 30).
COMPILE_SDK = 37
COMPILE_SDK_MINOR = 2
TARGET_SDK = 36
# The JDK that runs the build. detekt 1.23 does not start on newer ones.
KOTLIN_BUILD_JDK = "21"
# Runs the UI test on the JVM, so the coverage gate can measure the
# activity and the composable without an emulator.
ROBOLECTRIC_VERSION = "4.18.1"
ROBOLECTRIC_SDK = 36
# Quality-tooling versions (#357). Kover is the Kotlin-native coverage
# plugin (JetBrains); Konsist powers the generated architecture test
# (plans/architecture/ArchitectureTest.kt).
KOVER_VERSION = "0.9.11"
KONSIST_VERSION = "0.18.1"
# Resolved from Maven Central by the root build.gradle.kts, so neither
# tool is installed separately and every machine runs the same version.
KTLINT_VERSION = "1.8.0"
DETEKT_VERSION = "1.23.8"
# Android lint 9.5 still resolves older versions of these, each with a
# known CVE. Drop an entry once AGP asks for a fixed version itself.
LINT_TOOL_FIXES = (
    "com.google.guava:guava:33.8.0-jre",
    "org.apache.commons:commons-lang3:3.22.0",
    "org.apache.httpcomponents:httpclient:4.5.14",
    "org.bouncycastle:bcpkix-jdk18on:1.87",
    "org.bouncycastle:bcprov-jdk18on:1.87",
    "org.bouncycastle:bcutil-jdk18on:1.87",
)
