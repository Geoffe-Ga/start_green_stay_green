"""Flaws that a new Python project's checks must catch."""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"would reformat \S*demo_app/planted\.py",
        files={"demo_app/planted.py": '"""Planted module."""\n\nANSWER = {"a":1}\n'},
    ),
    Flaw(
        name="an unused import",
        check="lint.sh",
        evidence=r"F401.*`os`",
        files={"demo_app/planted.py": '"""Planted module."""\n\nimport os\n'},
    ),
    Flaw(
        name="a type error",
        check="typecheck.sh",
        evidence=r"demo_app/planted\.py:3: error: Incompatible types",
        files={
            "demo_app/planted.py": '"""Planted module."""\n\nCOUNT: int = "three"\n'
        },
    ),
    Flaw(
        name="a function with too many branches",
        check="complexity.sh",
        evidence=r'block "demo_app/planted\.py:\d+ pick" has a rank of C',
        files={
            "demo_app/planted.py": (
                '"""Planted module."""\n\n\ndef pick(value: int) -> int:\n'
                '    """Pick a number."""\n'
                + "".join(
                    f"    if value == {n}:\n        return {n + 1}\n" for n in range(10)
                )
                + "    return 0\n"
            )
        },
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"FAILED tests/test_planted\.py::test_fails_on_purpose",
        files={
            "tests/test_planted.py": (
                '"""Planted test."""\n\n\ndef test_fails_on_purpose() -> None:\n'
                '    """Compare two numbers that differ."""\n    assert len("a") == 2\n'
            )
        },
    ),
    Flaw(
        name="a version that no package can have",
        check="build.sh",
        evidence=r"not-a-version",
        edits={"pyproject.toml": ('version = "0.1.0"', 'version = "not-a-version"')},
    ),
    Flaw(
        name="an unsafe call",
        check="security.sh",
        evidence=r"B307:blacklist",
        files={
            "demo_app/planted.py": (
                '"""Planted module."""\n\n\ndef run(typed: str) -> object:\n'
                '    """Evaluate whatever somebody typed."""\n    return eval(typed)\n'
            )
        },
    ),
)
