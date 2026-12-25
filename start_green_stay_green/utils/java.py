"""Java/Android naming helpers and Maven toolchain versions (#366).

Provides a single source of truth for the Android package derived from a
project's package name, shared by the Java and Kotlin Wear OS scaffolds:
the structure, dependencies, and tests generators all derive source
``package`` declarations, the manifest application ID, and the on-disk
source paths from :func:`android_package`, so they can never drift apart.
The Android package sanitization rules are Java's package rules (Kotlin
packages compile to Java packages), which is why the canonical
implementation lives here.

The pinned Maven toolchain versions for the generated Java ``pom.xml``
live here for the same reason. The pom deliberately covers only the
PURE-LOGIC half of the legacy Android Wear scaffold (``src/main/java`` +
``src/test/java``): the watch-app module under ``app/`` needs the Android
SDK and the androidx.wear AAR, which plain Maven cannot consume (the
android-maven-plugin is unmaintained), so the APK build belongs to
Android tooling (Android Studio / Gradle) that the generator does not
scaffold — the same two-builds split as the C/C++ Tizen scaffold (#361).
"""

from __future__ import annotations

import re

# Google's copy of Maven Central. Central answers 429 (Too Many Requests)
# to networks that download a lot, and GitHub's runners share theirs with
# everyone else's builds, so a new project's first CI run could fail on a
# download. A 429 outlasts Gradle's retries and Sonatype asks for fewer
# requests, not more: https://central.sonatype.org/faq/429-error/
# The copy trails Central by about a day and has no uptime promise, so
# generated builds keep Central as the fallback for files it lacks.
MAVEN_CENTRAL_MIRROR = "https://maven-central.storage-download.googleapis.com/maven2/"

# Pinned toolchain versions for the generated Maven (pom.xml) manifest.
# JUnit 4 (not 5) matches the Android ecosystem convention shared with
# the Kotlin Wear OS scaffold (#356).
JUNIT4_VERSION = "4.13.2"
MAVEN_COMPILER_PLUGIN_VERSION = "3.16.0"
SUREFIRE_VERSION = "3.7.0"
JACOCO_VERSION = "0.8.16"
CHECKSTYLE_PLUGIN_VERSION = "3.6.0"
# The checkstyle engine the plugin runs; without the override the plugin
# brings the years-old 9.3 it was built against.
CHECKSTYLE_VERSION = "14.5.0"
PMD_PLUGIN_VERSION = "3.28.0"
SPOTBUGS_PLUGIN_VERSION = "4.10.5.0"
# Spotless runs google-java-format from the pom, so formatting needs no
# separate install and cannot differ between machines and CI.
SPOTLESS_PLUGIN_VERSION = "3.12.0"
GOOGLE_JAVA_FORMAT_VERSION = "2.0.0"
# ArchUnit backs the generated architecture test (#367); test-scoped in
# the pom so the plans/architecture template compiles once copied into
# src/test/java (the Konsist manifest-touch precedent from #357).
ARCHUNIT_VERSION = "1.5.1"
# CycloneDX writes the resolved dependency list (target/bom.json) that
# scripts/security.sh hands to osv-scanner.
CYCLONEDX_PLUGIN_VERSION = "2.9.3"
# Java release the pure-logic build targets. The build itself runs on
# JDK 21 or newer, which the pinned formatter and linters need;
# reference/ci/java.yml runs 21 and 25.
JAVA_RELEASE = "17"
JAVA_BUILD_JDK = "21"
# androidx.wear (Wearable Support Library successor) for the legacy
# Android Wear app module. Referenced in documentation only: the AAR is
# consumed by the Android (Gradle) build, never by the pom.
ANDROIDX_WEAR_VERSION = "1.3.0"

# Characters dropped from a package segment. javac accepts underscores,
# but Checkstyle's google_checks, ktlint and detekt all reject them, so a
# scaffold that kept them could never pass its own linters.
_INVALID_SEGMENT_CHARS = re.compile(r"[^a-z0-9]")

# Java language keywords (plus literals) that cannot be used as a package
# segment.
_JAVA_KEYWORDS = frozenset(
    {
        "abstract",
        "assert",
        "boolean",
        "break",
        "byte",
        "case",
        "catch",
        "char",
        "class",
        "const",
        "continue",
        "default",
        "do",
        "double",
        "else",
        "enum",
        "extends",
        "false",
        "final",
        "finally",
        "float",
        "for",
        "goto",
        "if",
        "implements",
        "import",
        "instanceof",
        "int",
        "interface",
        "long",
        "native",
        "new",
        "null",
        "package",
        "private",
        "protected",
        "public",
        "return",
        "short",
        "static",
        "strictfp",
        "super",
        "switch",
        "synchronized",
        "this",
        "throw",
        "throws",
        "transient",
        "true",
        "try",
        "void",
        "volatile",
        "while",
    }
)


def android_package(package_name: str) -> str:
    """Derive a valid Android package/namespace from a package name.

    The result lives under the conventional ``com.example`` placeholder
    namespace (users typically change the application ID before
    publishing). The final segment is sanitized to a valid Java package
    segment: lowercased, everything but letters and digits dropped, and
    prefixed with ``app`` when it would start with a digit or collide
    with a Java keyword. A name with no usable
    characters falls back to ``app``.

    Args:
        package_name: The project's package identifier (e.g.
            ``wrist_timer`` or ``wrist-timer``).

    Returns:
        A dotted Android package such as ``com.example.wristtimer``.
    """
    segment = _INVALID_SEGMENT_CHARS.sub("", package_name.lower())
    if not segment:
        segment = "app"
    elif segment[0].isdigit() or segment in _JAVA_KEYWORDS:
        segment = f"app{segment}"
    return f"com.example.{segment}"


def android_package_path(package_name: str) -> str:
    """Return the source-directory path for the Android package.

    Args:
        package_name: The project's package identifier.

    Returns:
        The slash-separated form of :func:`android_package`, e.g.
        ``com/example/wristtimer``, for building Java
        (``src/{main,test}/java/``, ``app/src/main/java/``) and Kotlin
        (``app/src/{main,test}/kotlin/``) source paths.
    """
    return android_package(package_name).replace(".", "/")
