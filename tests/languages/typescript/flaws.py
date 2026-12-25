"""Flaws that a new TypeScript project's checks must catch."""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

# The lockfile's first package, and one with known holes to put before it.
FIRST_PACKAGE: Final = '    "node_modules/@babel/code-frame": {\n'
OLD_LODASH: Final = """\
    "node_modules/lodash": {
      "version": "4.17.15"
    },
"""

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"\[warn\] src/planted\.ts",
        files={"src/planted.ts": "export const answer   = 42\n"},
    ),
    Flaw(
        name="a variable that nothing uses",
        check="lint.sh",
        evidence=r"@typescript-eslint/no-unused-vars",
        files={"src/planted.ts": "const unused = 42;\n\nexport {};\n"},
    ),
    Flaw(
        name="a type error",
        check="typecheck.sh",
        evidence=r"src/planted\.ts.*error TS2322",
        files={"src/planted.ts": 'export const count: number = "three";\n'},
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"● fails on purpose",
        files={
            "tests/planted.test.ts": (
                'it("fails on purpose", () => {\n  expect(1).toBe(2);\n});\n'
            )
        },
    ),
    Flaw(
        # The type check reads the tests too, so it knows Jest's names. The
        # build must not.
        name="app code that calls the test framework",
        check="build.sh",
        evidence=r"src/planted\.ts.*Cannot find name 'expect'",
        files={
            "src/planted.ts": (
                "export function check(): void {\n  expect(1).toBe(1);\n}\n"
            )
        },
    ),
    Flaw(
        name="a dependency with a known hole",
        check="security.sh",
        evidence=r"lodash.*4\.17",
        edits={"package-lock.json": (FIRST_PACKAGE, OLD_LODASH + FIRST_PACKAGE)},
    ),
)
