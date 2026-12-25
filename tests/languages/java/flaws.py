"""Flaws that a new Java project's checks must catch."""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

# Where the project's own dependencies start, and one with a known hole.
DEPENDENCIES: Final = "    </pluginRepositories>\n\n    <dependencies>\n"
OLD_LOG4J: Final = """\
        <dependency>
            <groupId>org.apache.logging.log4j</groupId>
            <artifactId>log4j-core</artifactId>
            <version>2.14.1</version>
        </dependency>
"""

FOLDER: Final = "src/main/java/com/example/demoapp"


def planted(body: str, imports: str = "") -> dict[str, str]:
    """Write a class that breaks no rule but the one in its body.

    Args:
        body: Members of the class, with the format's own indent.
        imports: Import lines.

    Returns:
        The file, by path.
    """
    head = f"{imports}\n" if imports else ""
    text = (
        f"package com.example.demoapp;\n\n{head}/** Planted. */\n"
        f"public final class Planted {{\n\n  private Planted() {{}}\n\n{body}}}\n"
    )
    return {f"{FOLDER}/Planted.java": text}


FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"src/main/java/com/example/demoapp/Planted\.java",
        files=planted("  static   final int ANSWER = 42;\n"),
    ),
    Flaw(
        name="a variable that nothing uses",
        check="lint.sh",
        evidence=r"PMD Failure: \S+\.Planted:\d+ Rule:UnusedLocalVariable",
        files=planted(
            "  /** Counts. */\n  public static int count() {\n"
            "    final int spare = 1;\n    return 2;\n  }\n"
        ),
    ),
    Flaw(
        name="a compile error",
        check="test.sh",
        evidence=r"Planted\.java:\[\d+,\d+\] incompatible types",
        files=planted('  static final int COUNT = "three";\n'),
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"PlantedTest\.failsOnPurpose",
        files={
            "src/test/java/com/example/demoapp/PlantedTest.java": (
                "package com.example.demoapp;\n\n"
                "import static org.junit.Assert.assertEquals;\n\n"
                "import org.junit.Test;\n\n/** Planted. */\n"
                "public class PlantedTest {\n\n  @Test\n"
                "  public void failsOnPurpose() {\n    assertEquals(1, 2);\n  }\n}\n"
            )
        },
    ),
    Flaw(
        name="an unsafe call",
        check="security.sh",
        evidence=r"SQL_NONCONSTANT_STRING_PASSED_TO_EXECUTE",
        files=planted(
            "  /** Finds whatever somebody typed. */\n"
            "  public static boolean find(final Statement sql, final String typed)\n"
            "      throws SQLException {\n"
            '    return sql.execute("SELECT 1 FROM t WHERE x = \'" + typed + "\'");\n'
            "  }\n",
            "import java.sql.SQLException;\nimport java.sql.Statement;\n",
        ),
    ),
    Flaw(
        name="a dependency with a known hole",
        check="security.sh",
        evidence=r"log4j-core.*2\.14\.1",
        edits={"pom.xml": (DEPENDENCIES, DEPENDENCIES + OLD_LOG4J)},
    ),
)
