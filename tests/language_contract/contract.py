"""The terms of the contract that differ from language to language."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Terms:
    """Where a language keeps what the contract asks for.

    A project must build with the same versions next month as today. Most
    package managers write a lockfile by themselves, and it's committed. The
    others always resolve the same versions from a manifest that names exact
    ones, so there the manifest is what counts.

    Attributes:
        app: The app's own folder, which its checks must read.
        manifests: Files that name the dependencies.
        lockfile: What the package manager writes, or None if it writes none
            by itself.
        locks_nothing_yet: True when a new project has no dependency, so the
            package manager writes no lockfile until it gets one.
    """

    app: str
    manifests: tuple[str, ...]
    lockfile: str | None = None
    locks_nothing_yet: bool = False


CONTRACT: Final = {
    "python": Terms("demo_app", ("requirements-dev.in",), "requirements-dev.txt"),
    "typescript": Terms("src", ("package.json",), "package-lock.json"),
    "go": Terms("cmd/demo_app", ("go.mod",), "go.sum", locks_nothing_yet=True),
    "rust": Terms("src", ("Cargo.toml",), "Cargo.lock"),
    "java": Terms("src/main/java/com/example/demoapp", ("pom.xml",)),
    "csharp": Terms("src", ("demo-app.csproj",)),
    "ruby": Terms("lib", ("Gemfile",), "Gemfile.lock"),
    "swift": Terms(
        "Sources/demo_app",
        ("Package.swift",),
        "Package.resolved",
        locks_nothing_yet=True,
    ),
    "kotlin": Terms(
        "app/src/main/kotlin/com/example/demoapp",
        ("build.gradle.kts", "app/build.gradle.kts"),
    ),
    "cpp": Terms("src", ("conanfile.txt",)),
}

# Languages whose flaws aren't written yet. Take a language out when you add
# its tests/languages/<language>/flaws.py.
WITHOUT_FLAWS: Final = frozenset(
    {"go", "rust", "java", "csharp", "ruby", "swift", "kotlin", "cpp"}
)

# The longest that any job of a first push may take.
MAX_MINUTES: Final = 15
