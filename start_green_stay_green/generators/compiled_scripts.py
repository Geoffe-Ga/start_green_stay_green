"""Quality scripts for the Go, Rust and Swift scaffolds.

CI runs ``scripts/check-all.sh`` itself, so anything CI must check is a gate
here, and a missing tool fails with its install command instead of passing.
Checks never change a file. The one file they may add is a missing
``Cargo.lock``, which ``--locked`` can't do without.
"""

from __future__ import annotations

from dataclasses import dataclass
from textwrap import indent
from typing import TYPE_CHECKING

from start_green_stay_green.utils.go import GOLANGCI_LINT
from start_green_stay_green.utils.go import GOVULNCHECK_VERSION
from start_green_stay_green.utils.go import GREMLINS_VERSION
from start_green_stay_green.utils.rust import CARGO_AUDIT_VERSION
from start_green_stay_green.utils.rust import CARGO_LLVM_COV_VERSION
from start_green_stay_green.utils.rust import CARGO_MUTANTS_VERSION
from start_green_stay_green.utils.rust import LIZARD_VERSION

if TYPE_CHECKING:
    from collections.abc import Iterable

COVERAGE_THRESHOLD = 90


@dataclass(frozen=True)
class _Option:
    """A command-line switch: its flag, the assignment it makes, and its help."""

    flag: str
    assignment: str
    description: str


@dataclass(frozen=True)
class _Script:
    """What differs from one gate script to the next.

    Attributes:
        purpose: One line saying what the script does.
        body: Bash that runs at the project root once the options are parsed.
        options: Switches beyond ``--verbose`` and ``--help``.
        defaults: Variable assignments that come before option parsing.
        details: Extra help text.
        exit_codes: Help text for the exit codes.
    """

    purpose: str
    body: str
    options: tuple[_Option, ...] = ()
    defaults: tuple[str, ...] = ()
    details: str = ""
    exit_codes: str = "0  Passed\n    1  Failed\n    2  Wrong usage"


_FORMAT_OPTIONS = (
    _Option("--fix", "FIX=true", "Format the files in place"),
    _Option("--check", "FIX=false", "Only check, write nothing (default)"),
)
_LINT_OPTIONS = (_Option("--fix", "FIX=true", "Fix what the linter can fix"),)
_COVERAGE_OPTIONS = (
    _Option(
        "--coverage",
        "COVERAGE=true",
        f"Also fail below {COVERAGE_THRESHOLD}% line coverage",
    ),
)


def _render_option_case(option: _Option) -> str:
    """Render the ``case`` branch that handles one switch."""
    return f"""\
        {option.flag})
            {option.assignment}
            shift
            ;;
"""


def _join(lines: Iterable[str]) -> str:
    """Put each line on a line of its own."""
    return "".join(f"{line}\n" for line in lines)


def _render(name: str, script: _Script, root: str) -> str:
    """Render one gate script.

    Args:
        name: File name of the script.
        script: What the script does.
        root: Path from the script's folder to the project root.

    Returns:
        The full contents of the script.
    """
    options = (
        *script.options,
        _Option("--verbose", "VERBOSE=true", "Print each command"),
    )
    usage = " ".join(f"[{option.flag}]" for option in options)
    details = f"\n{script.details}\n" if script.details else ""
    helps = _join(f"    {option.flag:<12}{option.description}" for option in options)
    defaults = _join((*script.defaults, "VERBOSE=false"))
    cases = "".join(map(_render_option_case, options))
    return f"""#!/usr/bin/env bash
# scripts/{name} - {script.purpose}
# Usage: ./scripts/{name} {usage} [--help]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/{root}" && pwd)"

{defaults}
fail() {{
    echo "✗ $1" >&2
    exit "${{2:-1}}"
}}

while [[ $# -gt 0 ]]; do
    case $1 in
{cases}\
        --help)
            cat << 'EOF'
Usage: {name} {usage}

{script.purpose}.
{details}
OPTIONS:
{helps}    --help      Show this message

EXIT CODES:
    {script.exit_codes}
EOF
            exit 0
            ;;
        *)
            fail "Unknown option: $1" 2
            ;;
    esac
done

cd "$PROJECT_ROOT"

if $VERBOSE; then
    set -x
fi

{script.body}"""


def _check_all(gates: tuple[tuple[str, str], ...]) -> _Script:
    """Build ``check-all.sh``, which runs every gate and reports them all.

    Args:
        gates: Name and command line of each gate, in order.

    Returns:
        The script definition.
    """
    listing = "\n".join(
        f"  {number}. {label}: {command}"
        for number, (label, command) in enumerate(gates, start=1)
    )
    runs = "\n".join(f'run_check "{label}" {command}' for label, command in gates)
    return _Script(
        purpose="Run every quality check, as CI does",
        details=f"Runs:\n{listing}",
        body=f"""\
PASSED=()
FAILED=()

run_check() {{
    local name=$1 script=$2
    shift 2
    if $VERBOSE; then
        set -- "$@" --verbose
    fi

    echo "=== $name ==="
    if "$SCRIPT_DIR/$script" "$@"; then
        PASSED+=("$name")
    else
        FAILED+=("$name")
    fi
    echo ""
}}

{runs}

echo "=== Summary ==="
echo "Passed: ${{#PASSED[@]}}"
echo "Failed: ${{#FAILED[@]}}"

if [[ ${{#FAILED[@]}} -gt 0 ]]; then
    fail "Failed checks: ${{FAILED[*]}}"
fi

echo "✓ All quality checks passed"
""",
    )


def _require(binary: str, install: str) -> str:
    """Render a guard that fails with ``install`` when ``binary`` is missing."""
    return f"""\
if ! command -v {binary} &> /dev/null; then
    fail "{binary} is not installed. Install it with: {install}" 2
fi
"""


# golangci-lint and govulncheck refuse code newer than the Go they were built
# with, so both are built with the release go.mod names.
_GO_TOOLCHAIN = """\
# Build the tool with the Go release that go.mod names.
GOTOOLCHAIN="$(go env GOVERSION)"
export GOTOOLCHAIN
"""
_GOVULNCHECK = f"golang.org/x/vuln/cmd/govulncheck@v{GOVULNCHECK_VERSION}"
_GREMLINS = f"github.com/go-gremlins/gremlins/cmd/gremlins@v{GREMLINS_VERSION}"

_GO_SCRIPTS: dict[str, _Script] = {
    "check-all.sh": _check_all(
        (
            ("Format", "format.sh --check"),
            ("Lint", "lint.sh"),
            ("Tests", "test.sh --coverage"),
            ("Build", "build.sh"),
            ("Security", "security.sh"),
        )
    ),
    "format.sh": _Script(
        purpose="Check Go formatting with gofmt and goimports",
        options=_FORMAT_OPTIONS,
        defaults=("FIX=false",),
        details="golangci-lint runs both formatters; .golangci.yml names them.",
        body=f"""\
{_GO_TOOLCHAIN}
if $FIX; then
    go run {GOLANGCI_LINT} fmt || fail "Formatting failed"
    echo "✓ Code formatted"
    exit 0
fi

go run {GOLANGCI_LINT} fmt --diff ||
    fail "Formatting needed. Run: ./scripts/format.sh --fix"
echo "✓ Formatting is right"
""",
    ),
    "lint.sh": _Script(
        purpose="Lint Go code with golangci-lint",
        options=_LINT_OPTIONS,
        defaults=("FIX=false",),
        details="Reads .golangci.yml: complexity up to 10, vet, staticcheck and gosec.",
        body=f"""\
{_GO_TOOLCHAIN}
ARGS=(run)
if $FIX; then
    ARGS+=(--fix)
fi

go run {GOLANGCI_LINT} "${{ARGS[@]}}" ./... || fail "Linting failed"
echo "✓ Linting passed"
""",
    ),
    "test.sh": _Script(
        purpose="Run the Go tests with the race detector",
        options=_COVERAGE_OPTIONS,
        defaults=("COVERAGE=false", f"THRESHOLD={COVERAGE_THRESHOLD}"),
        body="""\
go test -race -covermode=atomic -coverprofile=coverage.out ./... || fail "Tests failed"

if $COVERAGE; then
    PERCENT="$(go tool cover -func=coverage.out |
        awk '/^total:/ { sub(/%/, "", $3); print $3 }')"
    echo "Coverage: ${PERCENT}% (at least ${THRESHOLD}%)"
    awk -v percent="$PERCENT" -v threshold="$THRESHOLD" \\
        'BEGIN { exit !(percent + 0 >= threshold + 0) }' ||
        fail "Coverage is below ${THRESHOLD}%"
fi

echo "✓ Tests passed"
""",
    ),
    "build.sh": _Script(
        purpose="Build every Go package",
        body="""\
# A single main package would leave its program in the project root.
go build -o /dev/null ./... || fail "Build failed"
echo "✓ Build passed"
""",
    ),
    "security.sh": _Script(
        purpose="Look for known CVEs in the Go release and the dependencies",
        details="govulncheck reports only vulnerable code that this project calls.",
        body=f"""\
{_GO_TOOLCHAIN}
go run {_GOVULNCHECK} ./... || fail "govulncheck failed"
echo "✓ No known vulnerabilities"
""",
    ),
    "mutation.sh": _Script(
        purpose="Run mutation tests with gremlins",
        details=(
            "The 80% efficacy threshold lives in .gremlins.yaml. Not part of\n"
            "check-all.sh: CI runs it weekly and on demand."
        ),
        exit_codes=(
            "0  Efficacy meets the threshold\n"
            "    1  Efficacy is below it\n"
            "    2  gremlins could not run, or wrong usage"
        ),
        body=f"""\
{_GO_TOOLCHAIN}
# Installed rather than `go run`, which hides the tool's own exit code.
GOBIN="$(go env GOPATH)/bin"
export GOBIN
go install {_GREMLINS} ||
    fail "Could not install gremlins" 2

# gremlins unleash exits 10 below the efficacy threshold and 11 below the
# mutant coverage threshold. Anything else is an error of the tool.
STATUS=0
"$GOBIN/gremlins" unleash || STATUS=$?

case $STATUS in
    0)
        echo "✓ Test efficacy meets the threshold in .gremlins.yaml"
        ;;
    10 | 11)
        echo "✗ Below the .gremlins.yaml threshold. Survivors are marked LIVED" >&2
        exit 1
        ;;
    *)
        echo "✗ gremlins failed (exit $STATUS)" >&2
        exit 2
        ;;
esac
""",
    ),
}

_LLVM_COV_INSTALL = f"cargo install --locked cargo-llvm-cov@{CARGO_LLVM_COV_VERSION}"
_AUDIT_INSTALL = f"cargo install --locked cargo-audit@{CARGO_AUDIT_VERSION}"
_LIZARD_INSTALL = f"pipx install lizard=={LIZARD_VERSION}"
_MUTANTS_INSTALL = f"cargo install --locked cargo-mutants@{CARGO_MUTANTS_VERSION}"
# A project from before `green init` shipped a lockfile has none, and `--locked`
# refuses to run without one.
_LOCKFILE = """\
if [[ ! -f Cargo.lock ]]; then
    echo "Cargo.lock is missing. Creating it now: commit it to keep these versions."
    cargo generate-lockfile || fail "cargo could not create Cargo.lock"
fi
"""
_CLIPPY = "cargo clippy --locked --all-targets --all-features"

_RUST_SCRIPTS: dict[str, _Script] = {
    "check-all.sh": _check_all(
        (
            ("Format", "format.sh --check"),
            ("Lint", "lint.sh"),
            ("Tests", "test.sh --coverage"),
            ("Build", "build.sh"),
            ("Security", "security.sh"),
        )
    ),
    "format.sh": _Script(
        purpose="Check Rust formatting with rustfmt",
        options=_FORMAT_OPTIONS,
        defaults=("FIX=false",),
        body="""\
if $FIX; then
    cargo fmt --all || fail "Formatting failed"
    echo "✓ Code formatted"
    exit 0
fi

cargo fmt --all -- --check || fail "Formatting needed. Run: ./scripts/format.sh --fix"
echo "✓ Formatting is right"
""",
    ),
    "lint.sh": _Script(
        purpose="Lint Rust code with clippy and lizard",
        options=_LINT_OPTIONS,
        defaults=("FIX=false", "MAX_CCN=10"),
        details="lizard fails on a function with more than 10 paths through it.",
        body=f"""\
{_require("lizard", _LIZARD_INSTALL)}
{_LOCKFILE}
if $FIX; then
    {_CLIPPY} --fix --allow-dirty --allow-staged ||
        fail "clippy could not fix everything"
fi

{_CLIPPY} -- -D warnings || fail "Linting failed"
lizard --languages rust --exclude "./target/*" --CCN "$MAX_CCN" . ||
    fail "Functions exceed cyclomatic complexity $MAX_CCN"
echo "✓ Linting passed"
""",
    ),
    "test.sh": _Script(
        purpose="Run the Rust tests",
        options=_COVERAGE_OPTIONS,
        defaults=("COVERAGE=false", f"THRESHOLD={COVERAGE_THRESHOLD}"),
        body=f"""\
if $COVERAGE; then
{indent(_require("cargo-llvm-cov", _LLVM_COV_INSTALL).rstrip(), "    ")}
fi

{_LOCKFILE}
if $COVERAGE; then
    cargo llvm-cov --locked --all-features --fail-under-lines "$THRESHOLD" ||
        fail "Tests failed, or coverage is below ${{THRESHOLD}}%"
    # cargo llvm-cov leaves out doc tests, which only a library can have.
    if [[ -f src/lib.rs ]]; then
        cargo test --locked --all-features --doc || fail "Doc tests failed"
    fi
else
    cargo test --locked --all-features || fail "Tests failed"
fi

echo "✓ Tests passed"
""",
    ),
    "build.sh": _Script(
        purpose="Build the Rust crate for release",
        body=f"""\
{_LOCKFILE}
cargo build --locked --release || fail "Build failed"
echo "✓ Build passed"
""",
    ),
    "security.sh": _Script(
        purpose="Look for known CVEs in Cargo.lock",
        details="cargo-audit compares every locked crate with the RustSec database.",
        body=f"""\
{_require("cargo-audit", _AUDIT_INSTALL)}
{_LOCKFILE}
cargo audit || fail "cargo audit failed"
echo "✓ No known vulnerabilities"
""",
    ),
    "mutation.sh": _Script(
        purpose="Run mutation tests with cargo-mutants",
        options=(
            # The extra shift consumes the value; _render_option_case's own
            # shift consumes the flag.
            _Option(
                "--min-score",
                'MIN_SCORE="${2:-}"\n'
                "            [[ $MIN_SCORE =~ ^[0-9]+$ ]] || "
                'fail "--min-score needs a number without decimals" 2\n'
                "            shift",
                "Lowest score to accept (default 80)",
            ),
        ),
        defaults=("MIN_SCORE=80",),
        details=(
            "cargo-mutants has no threshold of its own, so this script counts the\n"
            "outcomes. Not part of check-all.sh: CI runs it weekly and on demand."
        ),
        exit_codes=(
            "0  The score meets the minimum\n"
            "    1  The score is below it\n"
            "    2  cargo-mutants could not run, or wrong usage"
        ),
        body=f"""\
{_require("cargo-mutants", _MUTANTS_INSTALL)}
# cargo mutants exits 0 with every mutant caught, 2 with some missed and 3
# with some timed out. Anything else is an error of the tool.
STATUS=0
cargo mutants || STATUS=$?

case $STATUS in
    0|2|3) ;;
    *)
        echo "✗ cargo mutants failed (exit $STATUS)" >&2
        exit 2
        ;;
esac

count_outcomes() {{
    local list="mutants.out/$1"
    if [[ -f $list ]]; then
        wc -l < "$list" | tr -d ' '
    else
        echo 0
    fi
}}

CAUGHT="$(count_outcomes caught.txt)"
MISSED="$(count_outcomes missed.txt)"
TIMEOUT="$(count_outcomes timeout.txt)"
# Unviable mutants don't compile, so they say nothing about the tests.
TOTAL=$((CAUGHT + MISSED + TIMEOUT))

if [ "$TOTAL" -eq 0 ]; then
    echo "✗ No mutants were generated" >&2
    exit 2
fi

SCORE=$((100 * CAUGHT / TOTAL))
echo "Caught $CAUGHT of $TOTAL ($MISSED missed, $TIMEOUT timed out): ${{SCORE}}%"

if [ "$SCORE" -lt "$MIN_SCORE" ]; then
    fail "Mutation score is below ${{MIN_SCORE}}%. See mutants.out/missed.txt"
fi
echo "✓ Mutation score meets ${{MIN_SCORE}}%"
""",
    ),
}

_SWIFT_SCRIPTS: dict[str, _Script] = {
    "check-all.sh": _check_all(
        (
            ("Format", "format.sh --check"),
            ("Lint", "lint.sh"),
            ("Tests", "test.sh --coverage"),
            ("Build", "build.sh"),
            ("Security", "security.sh"),
        )
    ),
    "format.sh": _Script(
        purpose="Check Swift formatting with swift-format",
        options=_FORMAT_OPTIONS,
        defaults=("FIX=false",),
        details="swift-format comes with Xcode 16 and later. It reads .swift-format.",
        body="""\
TARGETS=(--recursive Package.swift Sources Tests)

if $FIX; then
    swift format format --in-place "${TARGETS[@]}" || fail "Formatting failed"
    echo "✓ Code formatted"
    exit 0
fi

swift format lint --strict "${TARGETS[@]}" ||
    fail "Formatting needed. Run: ./scripts/format.sh --fix"
echo "✓ Formatting is right"
""",
    ),
    "lint.sh": _Script(
        purpose="Lint Swift code with SwiftLint",
        options=_LINT_OPTIONS,
        defaults=("FIX=false",),
        details="Reads .swiftlint.yml: complexity up to 10 and crash-safety rules.",
        body=f"""\
{_require("swiftlint", "brew install swiftlint")}
if $FIX; then
    swiftlint lint --fix || fail "SwiftLint could not fix everything"
fi

swiftlint lint --strict || fail "Linting failed"
echo "✓ Linting passed"
""",
    ),
    "test.sh": _Script(
        purpose="Run the Swift tests on the Mac",
        options=_COVERAGE_OPTIONS,
        defaults=("COVERAGE=false", f"THRESHOLD={COVERAGE_THRESHOLD}"),
        body="""\
swift test --enable-code-coverage || fail "Tests failed"

if $COVERAGE; then
    # Only Sources/ counts: test files always cover themselves.
    python3 - "$(swift test --show-codecov-path)" "$THRESHOLD" << 'PYEOF' ||
import json
import sys

path, threshold = sys.argv[1], float(sys.argv[2])
with open(path, encoding="utf-8") as handle:
    files = json.load(handle)["data"][0]["files"]
lines = [f["summary"]["lines"] for f in files if "/Sources/" in f["filename"]]
total = sum(n["count"] for n in lines)
percent = 100 * sum(n["covered"] for n in lines) / total if total else 0.0
print(f"Coverage: {percent:.1f}% (at least {threshold:.0f}%)")
sys.exit(0 if percent >= threshold else 1)
PYEOF
        fail "Coverage is below ${THRESHOLD}%"
fi

echo "✓ Tests passed"
""",
    ),
    "build.sh": _Script(
        purpose="Build the app for the Apple Watch simulator",
        details=(
            "Needs Xcode with its watchOS platform. To install the platform:\n"
            "xcodebuild -downloadPlatform watchOS"
        ),
        body="""\
SCHEME="$(xcodebuild -list -json | python3 -c '
import json
import sys

listing = json.load(sys.stdin)
print((listing.get("workspace") or listing.get("project"))["schemes"][0])
')" || fail "Xcode found no scheme in this package"

xcodebuild build -quiet \\
    -scheme "$SCHEME" \\
    -destination "generic/platform=watchOS Simulator" \\
    -derivedDataPath .build/xcode ||
    fail "The watchOS build failed"
echo "✓ Build passed"
""",
    ),
    "security.sh": _Script(
        purpose="Look for known CVEs in the dependencies, and for unused code",
        details=(
            "osv-scanner reads Package.resolved, which exists once the package has a\n"
            "dependency. Periphery looks for unused code. Secrets are pre-commit's job."
        ),
        body=f"""\
{_require("periphery", "brew install periphery")}
if [[ -f Package.resolved ]]; then
{indent(_require("osv-scanner", "brew install osv-scanner").rstrip(), "    ")}

    osv-scanner scan source --lockfile Package.resolved || fail "osv-scanner failed"
    echo "✓ No known vulnerabilities"
else
    echo "✓ No dependencies to scan"
fi

periphery scan --strict || fail "Periphery found unused code"
echo "✓ No unused code"
""",
    ),
}

_SCRIPTS: dict[str, dict[str, _Script]] = {
    "go": _GO_SCRIPTS,
    "rust": _RUST_SCRIPTS,
    "swift": _SWIFT_SCRIPTS,
}


def render_compiled_scripts(language: str, *, root: str = "..") -> dict[str, str]:
    """Render every gate script for Go, Rust or Swift.

    Args:
        language: ``go``, ``rust`` or ``swift``.
        root: Path from the scripts folder to the project root.

    Returns:
        Mapping of script file name to contents.
    """
    return {
        name: _render(name, script, root) for name, script in _SCRIPTS[language].items()
    }
