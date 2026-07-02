#!/usr/bin/env bash
# parity_hook.sh — thin passthrough for the OpenCross Stop hook.
# Delegates to check_parity.py when python3 is available.
# Always exits 0 so the hook never blocks the session on infrastructure errors.

set -euo pipefail

if ! command -v python3 > /dev/null 2>&1; then
    printf '{"continue": true}\n'
    exit 0
fi

_PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}"

exec python3 "$(dirname "$0")/check_parity.py" \
    --hook-mode --all --level 2 \
    --project-dir "$_PROJECT_DIR"
