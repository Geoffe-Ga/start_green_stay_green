#!/usr/bin/env bash
# scripts/verify-package.sh - Build the package and prove a pipx install works
#
# Builds the sdist and wheel, installs the wheel with pipx into a throwaway
# home, and runs `green init` for every supported language from a directory
# with no checkout in it. CI and the release workflow run this same script.
#
# Usage: ./scripts/verify-package.sh [--out-dir DIR] [--tag TAG] [--help]
#
# Needs pipx, and network access to PyPI for the runtime dependencies.
#
# Exit codes:
#   0  The package installs and generates a project for every language.
#   1  A check failed.
#   2  Bad arguments or a missing tool.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
PACKAGE="start-green-stay-green"

usage() {
    cat <<'EOF'
Usage: ./scripts/verify-package.sh [--out-dir DIR] [--tag TAG] [--help]

Build the sdist and wheel, install the wheel with pipx into a throwaway
home, and run `green init` for every supported language.

Options:
  --out-dir DIR  Keep the built sdist and wheel in DIR (must not hold others).
  --tag TAG      Also require TAG to be v<version> (used by the release).
  --help         Show this help message and exit.
EOF
}

OUT_DIR=""
TAG=""
while [ $# -gt 0 ]; do
    case "$1" in
        --out-dir) OUT_DIR="${2:?--out-dir needs a directory}"; shift 2 ;;
        --tag) TAG="${2:?--tag needs a tag}"; shift 2 ;;
        --help|-h) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

command -v pipx >/dev/null || {
    echo "pipx is required: https://pipx.pypa.io/stable/installation/" >&2
    exit 2
}

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
OUT_DIR="${OUT_DIR:-$WORK/dist}"
mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"

export PIPX_HOME="$WORK/pipx-home"
export PIPX_BIN_DIR="$WORK/bin"
export PIPX_MAN_DIR="$WORK/man"
export PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring
unset ANTHROPIC_API_KEY CLAUDE_API_KEY PYTHONPATH

echo "=== Build ==="
pipx run --spec build pyproject-build --outdir "$OUT_DIR" "$PROJECT_ROOT"
pipx run twine check --strict "$OUT_DIR"/*

shopt -s nullglob
WHEELS=("$OUT_DIR"/*.whl)
if [ "${#WHEELS[@]}" -ne 1 ]; then
    echo "✗ Expected one wheel in $OUT_DIR, found ${#WHEELS[@]}" >&2
    exit 1
fi

echo "=== Install with pipx ==="
pipx install "${WHEELS[0]}"

# Leave the checkout, so nothing can be read from it by accident.
cd "$WORK"
INSTALLED="$("$PIPX_BIN_DIR/green" --version)"
echo "$INSTALLED"
if [ -n "$TAG" ]; then
    case "$(basename "${WHEELS[0]}")" in
        "start_green_stay_green-${TAG#v}-"*) ;;
        *)
            echo "✗ Tag $TAG does not match $(basename "${WHEELS[0]}")" >&2
            exit 1
            ;;
    esac
fi

echo "=== green init, every language ==="
LANGUAGES="$("$PIPX_HOME/venvs/$PACKAGE/bin/python" -c \
    'from start_green_stay_green.generators.base import SUPPORTED_LANGUAGES as s; print(*s)')"
for language in $LANGUAGES; do
    "$PIPX_BIN_DIR/green" init --project-name "demo-$language" \
        --language "$language" --output-dir "$WORK/out" \
        --with-ralph-loop --enable-live-dashboard \
        --offline --no-interactive >"$WORK/init.log" 2>&1 || {
        cat "$WORK/init.log" >&2
        echo "✗ green init failed for $language" >&2
        exit 1
    }
    for file in .github/workflows/ci.yml .pre-commit-config.yaml CLAUDE.md \
        scripts/check-all.sh .claude/agents/chief-architect.md \
        scripts/collect_metrics.py; do
        if [ ! -s "$WORK/out/demo-$language/$file" ]; then
            echo "✗ $language: $file is missing" >&2
            exit 1
        fi
    done
    echo "✓ $language"
done

echo "✓ $PACKAGE installs with pipx and green init works"
