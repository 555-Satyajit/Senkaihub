#!/usr/bin/env bash
# Runs the same checks as CI (.github/workflows/ci.yml), with compact output.
# Passing steps print one line; failing steps print the tail of their log.
# Full logs are written to .check-logs/<step>.log for grepping.
#
# Usage: scripts/check.sh [backend|frontend|all] [--build]
#   --build   also run the production build (slow; CI runs it, /ship uses it)

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="$ROOT/.check-logs"
TAIL_LINES="${CHECK_TAIL_LINES:-40}"
SCOPE="all"
BUILD=0

for arg in "$@"; do
  case "$arg" in
    backend|frontend|all) SCOPE="$arg" ;;
    --build) BUILD=1 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

mkdir -p "$LOG_DIR"
FAILED=()

run_step() {
  local name="$1" dir="$2"
  shift 2
  local log="$LOG_DIR/$name.log"
  if (cd "$dir" && "$@") >"$log" 2>&1; then
    echo "PASS  $name"
  else
    echo "FAIL  $name  (full log: .check-logs/$name.log)"
    tail -n "$TAIL_LINES" "$log" | sed 's/^/      /'
    FAILED+=("$name")
  fi
}

if [[ "$SCOPE" != "frontend" ]]; then
  if [[ -f "$ROOT/backend/.venv/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$ROOT/backend/.venv/bin/activate"
  fi
  B="$ROOT/backend"
  run_step ruff-lint       "$B" ruff check . --output-format concise
  run_step ruff-format     "$B" ruff format --check --output-format concise .
  run_step django-check    "$B" python manage.py check
  run_step migrations      "$B" python manage.py makemigrations --check --dry-run
  run_step pytest          "$B" pytest -q --no-header -p no:cacheprovider
fi

if [[ "$SCOPE" != "backend" ]]; then
  F="$ROOT/frontend"
  run_step tsc             "$F" pnpm exec tsc --noEmit --pretty false
  run_step eslint          "$F" pnpm exec eslint . --quiet -f "$ROOT/scripts/eslint-compact.cjs"
  run_step vitest          "$F" pnpm exec vitest run --reporter=dot
  if [[ "$BUILD" == 1 ]]; then
    run_step build         "$F" pnpm run build --webpack
  fi
fi

if (( ${#FAILED[@]} )); then
  echo "RESULT: FAILED (${FAILED[*]})"
  exit 1
fi
echo "RESULT: ALL PASSED"
