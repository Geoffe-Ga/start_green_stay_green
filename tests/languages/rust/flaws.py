"""Flaws that a new Rust project's checks must catch.

Cargo builds every file in ``src/bin`` as a program of its own, so a planted
one needs no line in the code that's already there.
"""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

# The lockfile's own entry for the project, and a crate with a known hole.
OWN_ENTRY: Final = '[[package]]\nname = "demo-app"\nversion = "0.1.0"\n'
OLD_TIME: Final = """
[[package]]
name = "time"
version = "0.1.42"
source = "registry+https://github.com/rust-lang/crates.io-index"
"""

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"^Diff in .*src/bin/planted\.rs",
        files={"src/bin/planted.rs": "fn main() { println!(  ); }\n"},
    ),
    Flaw(
        name="a comparison that Clippy warns about",
        check="lint.sh",
        evidence=r"clippy::len.zero",
        files={
            "src/bin/planted.rs": (
                "fn main() {\n"
                "    let words: Vec<String> = std::env::args().collect();\n"
                '    println!("{}", words.len() == 0);\n}\n'
            )
        },
    ),
    Flaw(
        name="a function with too many branches",
        check="lint.sh",
        evidence=r"\s11\s.*\spick@\d+-\d+@\./src/bin/planted\.rs",
        files={
            "src/bin/planted.rs": (
                "fn pick(value: usize) -> usize {\n"
                + "".join(
                    f"    if value == {n} {{\n        return {n * n + 7};\n    }}\n"
                    for n in range(10)
                )
                + "    0\n}\n\nfn main() {\n"
                '    println!("{}", pick(std::env::args().count()));\n}\n'
            )
        },
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"^test fails_on_purpose \.\.\. FAILED",
        files={
            "tests/planted.rs": (
                "#[test]\nfn fails_on_purpose() {\n    assert_eq!(1 + 1, 3);\n}\n"
            )
        },
    ),
    Flaw(
        name="a type error",
        check="build.sh",
        evidence=r"^error\[E0308\]: mismatched types",
        files={
            "src/bin/planted.rs": (
                'fn main() {\n    let count: u32 = "three";\n'
                '    println!("{count}");\n}\n'
            )
        },
    ),
    Flaw(
        name="a dependency with a known hole",
        check="security.sh",
        evidence=r"^Crate: +time",
        edits={"Cargo.lock": (OWN_ENTRY, OWN_ENTRY + OLD_TIME)},
    ),
)
