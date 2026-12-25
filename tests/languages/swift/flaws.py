"""Flaws that a new Swift project's checks must catch."""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

FILE: Final = "Sources/demo_app/Planted.swift"

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"Planted\.swift:1:\d+: error: \[Spacing\]",
        files={FILE: "let answer   =   42\n"},
    ),
    Flaw(
        name="an unsafe call",
        check="lint.sh",
        evidence=r"Planted\.swift:2:\d+: error: .*\(force_unwrapping\)",
        files={
            FILE: "func first(of words: [String]) -> String {\n    words.first!\n}\n"
        },
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"PlantedTests\.testFailsOnPurpose|PlantedTests testFailsOnPurpose",
        files={
            "Tests/demo_appTests/PlantedTests.swift": (
                "import XCTest\n\nfinal class PlantedTests: XCTestCase {\n"
                "    func testFailsOnPurpose() {\n"
                "        XCTAssertEqual(1 + 1, 3)\n    }\n}\n"
            )
        },
    ),
    Flaw(
        name="a compile error",
        check="build.sh",
        evidence=r"Planted\.swift:1:\d+: error: cannot convert value of type",
        files={FILE: 'let count: Int = "three"\n'},
    ),
    Flaw(
        name="code that nothing uses",
        check="security.sh",
        evidence=r"Planted\.swift:1:\d+: .*[Ff]unction 'neverCalled\(\)' is unused",
        files={FILE: "func neverCalled() {}\n"},
    ),
)
