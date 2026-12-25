#!/usr/bin/env python3
"""Write docs/LANGUAGES.md: what each language checks, and when it was proven.

The checks are read from freshly generated projects: the scripts that
``check-all.sh`` runs, and the secret scanners among the pre-commit hooks. So
the table can't promise a check that a new project doesn't have.

The proof is the newest weekly run of ``first-run.yml`` on ``main`` in which
every job of that language passed. ``docs/language-proof.json`` holds it, and a
language that isn't in there is marked unproven.

Usage:
    scripts/language_table.py            # write the page from the templates
    scripts/language_table.py --check    # only say whether it's up to date
    scripts/language_table.py --refresh  # read the weekly runs first, with gh
"""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Final

from first_run import generate
from weekly_runs import REPOSITORY
from weekly_runs import WORKFLOW
from weekly_runs import read_jobs
from weekly_runs import read_weekly_runs
import yaml

ROOT: Final = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from start_green_stay_green.generators.base import (  # noqa: E402  # needs ROOT
    SUPPORTED_LANGUAGES,
)

PAGE: Final = ROOT / "docs" / "LANGUAGES.md"
PROOF: Final = ROOT / "docs" / "language-proof.json"

# How far back to look for a passing week. Older proof stays in the file.
WEEKS: Final = 12

LANGUAGE_NAMES: Final = {
    "python": "Python",
    "typescript": "TypeScript",
    "go": "Go",
    "rust": "Rust",
    "java": "Java",
    "csharp": "C#",
    "ruby": "Ruby",
    "swift": "Swift",
    "kotlin": "Kotlin",
    "cpp": "C/C++",
}

# Table columns, and the scripts whose tools belong in each.
COLUMNS: Final = {
    "Format": ("format.sh",),
    "Lint and types": ("lint.sh", "typecheck.sh", "complexity.sh"),
    "Tests with coverage": ("test.sh",),
    "Build": ("build.sh",),
    "Security": ("security.sh",),
}
SECRET_SCANNERS: Final = ("gitleaks", "detect-secrets")

# The command that shows a tool is run, and the name people know it by.
TOOLS: Final = (
    # Python
    (r"isort ", "isort"),
    (r"black ", "Black"),
    (r"ruff check", "Ruff"),
    (r"pylint ", "Pylint"),
    (r"vulture$", "Vulture"),
    (r"mypy ", "mypy"),
    (r"radon ", "Radon"),
    (r"xenon ", "Xenon"),
    (r"pytest ", "pytest"),
    (r"python -m build", "build"),
    (r"bandit ", "Bandit"),
    (r"pip-audit ", "pip-audit"),
    # TypeScript
    (r"prettier --check", "Prettier"),
    (r"eslint ", "ESLint"),
    (r"tsc ", "tsc"),
    (r"jest ", "Jest"),
    (r"npm audit", "npm audit"),
    # Go
    (r"golangci-lint@\S+ fmt", "gofmt, goimports"),
    (r"golangci-lint@\S+ (?!fmt)", "golangci-lint"),
    (r"go test ", "go test -race"),
    (r"go build ", "go build"),
    (r"govulncheck@", "govulncheck"),
    # Rust
    (r"cargo fmt ", "rustfmt"),
    (r"cargo clippy ", "Clippy"),
    (r"cargo llvm-cov ", "cargo llvm-cov"),
    (r"cargo build ", "cargo build"),
    (r"cargo audit", "cargo-audit"),
    # Java
    (r"spotless:check", "google-java-format"),
    (r"checkstyle:check", "Checkstyle"),
    (r"pmd:check", "PMD"),
    (r"mvn clean verify", "JUnit, JaCoCo"),
    (r"spotbugs:check", "SpotBugs"),
    # C#
    (r"dotnet format ", "dotnet format"),
    (r"dotnet build ", "Roslyn analyzers"),
    (r"dotnet test /p:CollectCoverage=true", "xUnit, Coverlet"),
    (r"dotnet list package --vulnerable", "dotnet list package"),
    # Ruby
    (r"rubocop ", "RuboCop"),
    (r"COVERAGE=true bundle exec rspec", "RSpec, SimpleCov"),
    (r"bundler-audit ", "bundler-audit"),
    # Swift
    (r"swift format ", "swift-format"),
    (r"swiftlint ", "SwiftLint"),
    (r"swift test --enable-code-coverage", "XCTest, llvm-cov"),
    (r"xcodebuild build ", "xcodebuild"),
    (r"periphery scan ", "Periphery"),
    # Kotlin
    (r"ktlintCheck", "ktlint"),
    (r"detekt$", "detekt"),
    (r"koverVerifyDebug", "JUnit, Robolectric, Kover"),
    # C and C++
    (r"clang-format --dry-run", "clang-format"),
    (r"clang-tidy ", "clang-tidy"),
    (r"cppcheck ", "cppcheck"),
    (r"lizard ", "Lizard"),
    (r"ctest ", "Catch2"),
    (r"gcovr ", "gcovr"),
    (r"flawfinder ", "Flawfinder"),
    # Several
    (r"osv-scanner scan ", "OSV-Scanner"),
)

# Where each language sets a complexity limit of 10. Xenon's grade B ends there,
# and PMD and detekt name the first number that fails.
COMPLEXITY_LIMITS: Final = {
    "python": ("scripts/complexity.sh", "xenon --max-absolute B "),
    "typescript": ("eslint.config.mjs", 'complexity: ["error", 10]'),
    "go": (".golangci.yml", "min-complexity: 10\n"),
    "java": ("pmd-ruleset.xml", '"methodReportLevel" value="11"'),
    "csharp": ("CodeMetricsConfig.txt", "CA1502: 10\n"),
    "ruby": (".rubocop.yml", "CyclomaticComplexity:\n  Max: 10\n"),
    "swift": (".swiftlint.yml", "complexity:\n  warning: 10\n  error: 10\n"),
    "kotlin": ("detekt.yml", "    threshold: 11\n"),
    "cpp": ("scripts/lint.sh", "MAX_CCN=10\n"),
}

RUN_CHECK: Final = re.compile(r'^run_check "[^"]+" "?([\w-]+\.sh)"?(.*)$', re.MULTILINE)
HERE_DOCUMENT: Final = re.compile(r"<< ?'?(\w+)'?.*?^\1$", re.MULTILINE | re.DOTALL)
# Lines that talk about a tool without running it.
TALK: Final = re.compile(r"(#|echo |fail |(if|elif) .*command -v )")

INTRO: Final = """\
<!-- Made by scripts/language_table.py. Change the templates, not this page. -->

# What each language checks

Every new project gets one command, `./scripts/check-all.sh`, and its CI runs
that same command. This is what the command runs, read from a freshly
generated project of each language. Tests fail below 90% line coverage.

"""
LEGEND: Final = f"""
**Complexity limit** is the most paths a function may have through it. A dash
means that nothing checks it. A dash under **Build** means there's no separate
step: C#, Java, Kotlin and C/C++ compile as part of their tests, and Ruby has
nothing to build. The tools under **Secrets** run as pre-commit hooks, which CI
runs too.

**Last proven** is the last weekly run in which a brand new project in that
language passed all of its checks on GitHub's machines. An older date than the
others means it hasn't passed since. **Unproven** means no weekly run has
passed yet. The [weekly runs][runs] are public.

The [CLI reference](CLI_REFERENCE.md#--language---l-text-optional) says what
to install for each language.

[runs]: https://github.com/{REPOSITORY}/actions/workflows/{WORKFLOW}?query=event%3Aschedule
"""

Proof = dict[str, dict[str, str | int]]


class TableError(Exception):
    """A generated project has something the table can't describe."""


def commands(script: str) -> list[str]:
    """List what a shell script runs, without its help texts and messages.

    Args:
        script: The script's text.

    Returns:
        One entry for each line, up to what happens when it fails.
    """
    text = HERE_DOCUMENT.sub("", script).replace("\\\n", " ")
    lines = (line.strip() for line in text.splitlines())
    return [line.split(" || ")[0].strip() for line in lines if not TALK.match(line)]


def tools_in(script: Path) -> list[str]:
    """Name the tools that a script runs.

    Args:
        script: A check of a generated project.

    Returns:
        Their names, in the order of :data:`TOOLS`.

    Raises:
        TableError: If it runs none that the table knows.
    """
    ran = commands(script.read_text(encoding="utf-8"))
    names = [
        name
        for pattern, name in TOOLS
        if any(re.search(rf"(^|[\s/(]){pattern}", line) for line in ran)
    ]
    if not names:
        msg = f"{script.name} runs no tool that TOOLS names: add the new one there"
        raise TableError(msg)
    return names


def read_checks(language: str, project: Path) -> dict[str, list[str]]:
    """Read what a generated project checks.

    Args:
        language: Language it was generated for.
        project: Its root folder.

    Returns:
        What belongs in each column, nothing where there's no such check.

    Raises:
        TableError: If ``check-all.sh`` runs a script that has no column, or
            the tests without coverage.
    """
    scripts = project / "scripts"
    check_all = (scripts / "check-all.sh").read_text(encoding="utf-8")
    ran = {match[1]: match[2] for match in RUN_CHECK.finditer(check_all)}
    known = set(itertools.chain.from_iterable(COLUMNS.values()))
    if unknown := sorted(set(ran) - known):
        msg = f"check-all.sh runs {unknown}, which has no column in the table"
        raise TableError(msg)
    if "--coverage" not in ran.get("test.sh", ""):
        msg = "check-all.sh doesn't ask the tests for their coverage"
        raise TableError(msg)
    checks = {
        column: [
            tool for name in names if name in ran for tool in tools_in(scripts / name)
        ]
        for column, names in COLUMNS.items()
    }
    return checks | {
        "Secrets": secret_scanners(project),
        "Complexity limit": complexity_limit(language, project),
    }


def complexity_limit(language: str, project: Path) -> list[str]:
    """Look the complexity limit up in the project's settings.

    Args:
        language: Language it was generated for.
        project: Its root folder.

    Returns:
        The limit, or nothing for a language without one.

    Raises:
        TableError: If the setting isn't where it used to be.
    """
    if language not in COMPLEXITY_LIMITS:
        return []
    name, setting = COMPLEXITY_LIMITS[language]
    if setting not in (project / name).read_text(encoding="utf-8"):
        msg = f"{name} no longer sets the limit that COMPLEXITY_LIMITS expects"
        raise TableError(msg)
    return ["10"]


def secret_scanners(project: Path) -> list[str]:
    """Name the secret scanners among a project's pre-commit hooks.

    Args:
        project: Its root folder.

    Returns:
        Their names.
    """
    text = (project / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    repos = yaml.safe_load(text)["repos"]
    hooks = {hook["id"] for repo in repos for hook in repo["hooks"]}
    return [name for name in SECRET_SCANNERS if name in hooks]


def find_proof(languages: list[str]) -> Proof:
    """Find each language's newest passing weekly run on GitHub.

    Args:
        languages: Languages to look for.

    Returns:
        Date and run id for each one that passed in the last weeks.
    """
    proof: Proof = {}
    for run in read_weekly_runs(WEEKS):
        missing = [language for language in languages if language not in proof]
        if not missing:
            break
        jobs = read_jobs(run["id"])
        for language in missing:
            verdicts = [job.conclusion for job in jobs if job.project == language]
            if verdicts and set(verdicts) == {"success"}:
                proof[language] = {"date": run["created_at"][:10], "run": run["id"]}
    return proof


def render(checks: dict[str, dict[str, list[str]]], proof: Proof) -> str:
    """Write the page.

    Args:
        checks: What :func:`read_checks` found for each language.
        proof: Each language's last passing weekly run.

    Returns:
        The page as Markdown.
    """
    columns = ["Language", *COLUMNS, "Secrets", "Complexity limit", "Last proven"]
    rows = [columns, ["---"] * len(columns)]
    for language, tools in checks.items():
        cells = [", ".join(names) or "—" for names in tools.values()]
        name = LANGUAGE_NAMES[language]
        rows.append([f"**{name}**", *cells, last_proven(proof.get(language))])
    table = "".join(f"| {' | '.join(row)} |\n" for row in rows)
    return INTRO + table + LEGEND


def last_proven(entry: dict[str, str | int] | None) -> str:
    """Say when a language last passed, with a link to the run.

    Args:
        entry: Its entry in the proof, if it has one.

    Returns:
        A table cell.
    """
    if entry is None:
        return "unproven"
    run = f"https://github.com/{REPOSITORY}/actions/runs/{entry['run']}"
    return f"[{entry['date']}]({run})"


def read_all_checks() -> dict[str, dict[str, list[str]]]:
    """Generate a project in each language and read its checks.

    Returns:
        The checks, by language.
    """
    checks = {}
    with tempfile.TemporaryDirectory() as folder:
        for language in SUPPORTED_LANGUAGES:
            work_dir = Path(folder) / language
            work_dir.mkdir()
            checks[language] = read_checks(language, generate(language, work_dir))
    return checks


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments, defaulting to the process's own.

    Returns:
        Exit code: 0 when the page is right, 1 otherwise.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="write nothing")
    mode.add_argument("--refresh", action="store_true", help="read the weekly runs")
    arguments = parser.parse_args(argv)
    proof: Proof = json.loads(PROOF.read_text(encoding="utf-8"))
    try:
        if arguments.refresh:
            proof |= find_proof([*SUPPORTED_LANGUAGES])
        page = render(read_all_checks(), proof)
    except (TableError, subprocess.CalledProcessError, FileNotFoundError) as error:
        sys.stderr.write(f"FAILED: {error}\n")
        return 1
    if arguments.check:
        return report(up_to_date=PAGE.read_text(encoding="utf-8") == page)
    if arguments.refresh:
        text = json.dumps(proof, indent=2, sort_keys=True)
        PROOF.write_text(f"{text}\n", encoding="utf-8")
    PAGE.write_text(page, encoding="utf-8")
    return 0


def report(*, up_to_date: bool) -> int:
    """Say whether the page matches the templates.

    Args:
        up_to_date: Whether it does.

    Returns:
        Exit code.
    """
    if up_to_date:
        return 0
    sys.stderr.write("docs/LANGUAGES.md is old: run scripts/language_table.py\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
