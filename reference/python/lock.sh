#!/usr/bin/env bash
# scripts/lock.sh - Write the exact versions that everyone installs
# Usage: ./scripts/lock.sh [--upgrade] [--check] [--verbose] [--help]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

CHECK=false
UPGRADE=()

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --upgrade)
            UPGRADE=(--upgrade)
            shift
            ;;
        --check)
            CHECK=true
            shift
            ;;
        --verbose)
            set -x
            shift
            ;;
        --help)
            cat << EOF
Usage: $(basename "$0") [OPTIONS]

Write requirements.lock from requirements.txt and requirements-dev.txt.
Versions that are already locked stay as they are, unless a requirement
no longer allows them.

OPTIONS:
    --upgrade   Move every locked version to the newest one allowed
    --check     Change nothing, and fail if a requirement isn't locked
    --verbose   Show detailed output
    --help      Display this help message

EXIT CODES:
    0           The lock was written, or every requirement is locked
    1           A requirement isn't locked
    2           Error running the script

EXAMPLES:
    $(basename "$0")            # After changing a requirements file
    $(basename "$0") --upgrade  # To take new versions of everything
EOF
            exit 0
            ;;
        *)
            echo "Error: Unknown option: $1" >&2
            exit 2
            ;;
    esac
done

cd "$PROJECT_ROOT"

# Needs no network, so check-all.sh runs it every time.
if $CHECK; then
    echo "=== Locked Versions ==="
    python - << 'PYTHON'
import sys
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def read(name: str) -> list[Requirement]:
    """Parse the requirements in a file, without comments and options."""
    lines = Path(name).read_text(encoding="utf-8").splitlines()
    parts = (line.split(" #")[0].strip() for line in lines)
    return [Requirement(part) for part in parts if part and part[0] not in "#-"]


locked: dict[str, list[str]] = {}
for pin in read("requirements.lock"):
    versions = locked.setdefault(canonicalize_name(pin.name), [])
    versions.extend(spec.version for spec in pin.specifier)

problems = []
for name in ("requirements.txt", "requirements-dev.txt"):
    for wanted in read(name):
        versions = locked.get(canonicalize_name(wanted.name), [])
        allowed = [v for v in versions if wanted.specifier.contains(v, True)]
        if not versions or allowed != versions:
            found = ", ".join(versions) or "no version of it"
            problems.append(f"{name} asks for {wanted}; the lock has {found}")

if problems:
    print("\n".join(f"✗ {problem}" for problem in problems), file=sys.stderr)
    print("Run ./scripts/lock.sh, then commit requirements.lock", file=sys.stderr)
    sys.exit(1)
print("✓ Every requirement is locked")
PYTHON
    exit 0
fi

if ! command -v uv &> /dev/null; then
    echo "Error: uv is not installed" >&2
    echo "Install with: python -m pip install uv" >&2
    exit 2
fi

# --universal: one file for every platform, from Python 3.11 up.
uv pip compile requirements.txt requirements-dev.txt \
    --universal --python-version 3.11 \
    --custom-compile-command "./scripts/lock.sh" \
    --quiet --output-file requirements.lock \
    "${UPGRADE[@]+"${UPGRADE[@]}"}"
echo "✓ Wrote requirements.lock"
