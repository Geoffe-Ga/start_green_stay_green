// Android application module for the Wear OS app.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlinx.kover")
}

android {
    namespace = "com.example.wristcounter"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "com.example.wristcounter"
        // Wear OS 3 (Galaxy Watch 4+) baseline.
        minSdk = 30
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
    }

    buildFeatures {
        compose = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        // Robolectric needs the merged resources to start the activity.
        unitTests.isIncludeAndroidResources = true
        // It downloads Android itself, past the repositories in
        // settings.gradle.kts, so it needs the address of Google's copy.
        unitTests.all {
            it.systemProperty(
                "robolectric.dependency.repo.url",
                "https://maven-central.storage-download.googleapis.com/maven2/",
            )
        }
    }
}

// Records the versions every configuration resolves to, for the CVE scan
// in scripts/security.sh. Lenient: a record, not a pin that could fail a
// build after a dependency bump.
dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.LENIENT
    lockFile = layout.buildDirectory.file("gradle.lockfile")
}

// Android lint's own classpath asks for versions with known CVEs. These
// are build tools and never ship in the app.
configurations.matching { it.name == "androidLintTool" }.configureEach {
    resolutionStrategy.force(
        "com.google.guava:guava:33.8.0-jre",
        "org.apache.commons:commons-lang3:3.22.0",
        "org.apache.httpcomponents:httpclient:4.5.14",
        "org.bouncycastle:bcpkix-jdk18on:1.87",
        "org.bouncycastle:bcprov-jdk18on:1.87",
        "org.bouncycastle:bcutil-jdk18on:1.87",
    )
}

// Coverage gate: scripts/test.sh --coverage runs koverVerifyDebug, which
// fails the build when debug-variant line coverage drops below 90%. This
// block is the single source of truth for the bound.
kover {
    reports {
        variant("debug") {
            verify {
                rule {
                    minBound(90)
                }
            }
        }
    }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2026.12.00"))
    implementation("androidx.activity:activity-compose:1.13.1")

    // Jetpack Compose for Wear OS (androidx.wear.compose).
    implementation("androidx.wear.compose:compose-material:1.7.2")
    implementation("androidx.wear.compose:compose-foundation:1.7.2")

    // JUnit scaffold for the unit tests (run: scripts/test.sh). Robolectric
    // runs the Compose UI test on the JVM, with no emulator.
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.18.1")
    testImplementation(platform("androidx.compose:compose-bom:2026.12.00"))
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")

    // Konsist backs the generated architecture test: copy
    // plans/architecture/ArchitectureTest.kt into app/src/test/kotlin/
    // and it compiles with no further dependency edits.
    testImplementation("com.lemonappdev:konsist:0.18.1")
}
