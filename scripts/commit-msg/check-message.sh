#!/usr/bin/env bash
set -euo pipefail

exec uv run --frozen --script scripts/run-hook.py --commit-msg "$@"
