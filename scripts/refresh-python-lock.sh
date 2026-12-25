#!/usr/bin/env bash
# scripts/refresh-python-lock.sh - Update the versions a new Python app starts with
# Usage: ./scripts/refresh-python-lock.sh [--help]
#
# Generates a Python app, moves its lock to the newest versions allowed, and
# copies the result to reference/python/requirements.lock. Run it when the
# generated requirements change, or when pip-audit reports a locked version.
# Afterwards, a test names any commit hook in generators/precommit.py whose
# version no longer matches.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

case "${1:-}" in
    "") ;;
    --help)
        sed -n '2,/^$/s/^# \{0,1\}//p' "$0"
        exit 0
        ;;
    *)
        echo "Error: Unknown option: $1" >&2
        exit 2
        ;;
esac

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

python -m start_green_stay_green.cli init --project-name lock-app --language python \
    --output-dir "$WORK_DIR" --offline --no-interactive > /dev/null
"$WORK_DIR/lock-app/scripts/lock.sh" --upgrade
cp "$WORK_DIR/lock-app/requirements.lock" reference/python/requirements.lock
echo "✓ Updated reference/python/requirements.lock"
