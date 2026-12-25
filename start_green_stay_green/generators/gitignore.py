"""Generate the ``.gitignore`` for a new project.

Without one, the first ``git add .`` commits virtual environments, build
output and coverage reports, and the gates then lint what they produced.
"""

from __future__ import annotations

_COMMON = ("# Editors and operating systems", ".DS_Store", ".idea/", ".vscode/")
_SECRETS = ("# Local settings and secrets", ".env", ".env.*", "!.env.example")

# What each language's own tools and generated scripts write.
LANGUAGE_PATTERNS: dict[str, tuple[str, ...]] = {
    "python": (
        ".venv/",
        "__pycache__/",
        "*.py[cod]",
        "*.egg-info/",
        "build/",
        "dist/",
        ".coverage",
        ".coverage.*",
        "coverage.xml",
        "htmlcov/",
        ".mypy_cache/",
        ".pytest_cache/",
        ".ruff_cache/",
        ".mutmut-cache",
        "html/",
    ),
    "typescript": (
        "node_modules/",
        "dist/",
        "coverage/",
        "reports/",
        ".stryker-tmp/",
        "*.tsbuildinfo",
        "npm-debug.log*",
    ),
    "go": ("bin/", "coverage.out", "coverage.html", "*.test"),
    "rust": ("target/", "mutants.out*/", "lcov.info", "tarpaulin-report.html"),
    "java": ("target/", "*.class", ".gradle/", "build/"),
    "csharp": ("bin/", "obj/", "TestResults/", "coverage*.xml", "coverage*.json"),
    "ruby": (".bundle/", "vendor/bundle/", "coverage/", "pkg/", "tmp/"),
    "swift": (".build/", ".swiftpm/", "DerivedData/", "xcuserdata/"),
    "kotlin": (".gradle/", ".kotlin/", "build/", "local.properties"),
    "cpp": ("build/", "Debug/", "Release/", "CMakeUserPresets.json", "*.tpk"),
}


def render_gitignore(languages: tuple[str, ...]) -> str:
    """Render the ignore file for one or more languages.

    Args:
        languages: Supported languages, in the order the user gave them.

    Returns:
        Content for ``.gitignore``.
    """
    sections = [
        (f"# {language}", *LANGUAGE_PATTERNS[language]) for language in languages
    ]
    sections += [_COMMON, _SECRETS]
    return "\n\n".join("\n".join(section) for section in sections) + "\n"
