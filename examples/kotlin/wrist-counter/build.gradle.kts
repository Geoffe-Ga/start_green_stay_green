// Root Gradle build: pins plugin and tool versions for all modules.
plugins {
    id("com.android.application") version "9.5.0" apply false
    // AGP compiles Kotlin itself; this plugin's version sets which Kotlin.
    id("org.jetbrains.kotlin.plugin.compose") version "2.5.0" apply false
    // Kover: Kotlin-native code coverage (run: scripts/test.sh --coverage).
    id("org.jetbrains.kotlinx.kover") version "0.9.11" apply false
}

// ktlint and detekt come from Maven Central at pinned versions, so there
// is nothing to install and CI runs exactly what you run.
val ktlint: Configuration by configurations.creating
val detekt: Configuration by configurations.creating

dependencies {
    ktlint("com.pinterest.ktlint:ktlint-cli:1.8.0") {
        attributes {
            attribute(Bundling.BUNDLING_ATTRIBUTE, objects.named(Bundling.EXTERNAL))
        }
    }
    detekt("io.gitlab.arturbosch.detekt:detekt-cli:1.23.8")
}

val ktlintGlobs = listOf("**/*.kt", "**/*.kts", "!**/build/**")

tasks.register<JavaExec>("ktlintCheck") {
    description = "Checks Kotlin formatting."
    group = "verification"
    classpath = ktlint
    mainClass = "com.pinterest.ktlint.Main"
    args(ktlintGlobs)
}

tasks.register<JavaExec>("ktlintFormat") {
    description = "Fixes Kotlin formatting."
    group = "formatting"
    classpath = ktlint
    mainClass = "com.pinterest.ktlint.Main"
    jvmArgs("--add-opens=java.base/java.lang=ALL-UNNAMED")
    args(listOf("--format") + ktlintGlobs)
}

tasks.register<JavaExec>("detekt") {
    description = "Runs static analysis, complexity gate included."
    group = "verification"
    classpath = detekt
    mainClass = "io.gitlab.arturbosch.detekt.cli.Main"
    args("--input", "app/src", "--config", "detekt.yml", "--build-upon-default-config")
}
