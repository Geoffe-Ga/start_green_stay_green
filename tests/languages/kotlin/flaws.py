"""Flaws that a new Kotlin project's checks must catch."""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

FILE: Final = "app/src/main/kotlin/com/example/demoapp/Planted.kt"
PACKAGE: Final = "package com.example.demoapp\n\n"

# The app's first dependency, and one with a known hole to put before it.
FIRST_DEPENDENCY: Final = '    implementation("androidx.activity:activity-compose:'
OLD_LOG4J: Final = '    implementation("org.apache.logging.log4j:log4j-core:2.14.1")\n'

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"Planted\.kt:3:\d+: .*\(standard:no-multi-spaces\)",
        files={FILE: f"{PACKAGE}const val ANSWER   =   42\n"},
    ),
    Flaw(
        name="an unsafe call that hides its error",
        check="lint.sh",
        evidence=r"Planted\.kt:\d+:\d+: .*\[SwallowedException\]",
        files={
            FILE: (
                f"{PACKAGE}/** Reads a number, or gives up without a word. */\n"
                "fun number(typed: String): Int =\n    try {\n"
                "        typed.toInt()\n    } catch (e: IllegalStateException) {\n"
                "        0\n    }\n"
            )
        },
    ),
    Flaw(
        name="a compile error",
        check="test.sh",
        evidence=r"^e: \S*Planted\.kt:3:\d+",
        files={FILE: f'{PACKAGE}const val COUNT: Int = "three"\n'},
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"^PlantedTest > failsOnPurpose FAILED",
        files={
            "app/src/test/kotlin/com/example/demoapp/PlantedTest.kt": (
                f"{PACKAGE}import org.junit.Assert.assertEquals\n"
                "import org.junit.Test\n\nclass PlantedTest {\n    @Test\n"
                "    fun failsOnPurpose() {\n        assertEquals(3, 1 + 1)\n    }\n}\n"
            )
        },
    ),
    Flaw(
        name="a dependency with a known hole",
        check="security.sh",
        evidence=r"log4j-core.*2\.14\.1",
        edits={
            "app/build.gradle.kts": (FIRST_DEPENDENCY, OLD_LOG4J + FIRST_DEPENDENCY)
        },
    ),
)
