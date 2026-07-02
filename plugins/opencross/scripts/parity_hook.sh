#!/usr/bin/env bash
# parity_hook.sh — thin passthrough for the OpenCross Stop hook.
# Delegates to check_parity.py when python3 is available.
# Always exits 0 so the hook never blocks the session on infrastructure errors
# (no set -e on purpose: an unreachable interpreter/script must fall through
# to the continue JSON below, not propagate a non-zero exit).

if ! command -v python3 > /dev/null 2>&1; then
    printf '{"continue": true}\n'
    exit 0
fi

_PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}"

python3 "$(dirname "$0")/check_parity.py" \
    --hook-mode --all --level 2 \
    --project-dir "$_PROJECT_DIR" 2> /dev/null \
    || printf '{"continue": true, "suppressOutput": true}\n'

exit 0
