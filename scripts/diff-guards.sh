#!/usr/bin/env bash
# Scans lines ADDED on this branch (vs origin/main) for mistakes that lint and
# tests do not catch. Prints one line per hit; exits 1 if anything is found.
#
# Usage: scripts/diff-guards.sh [base-ref]   (default: origin/main)

set -uo pipefail

BASE="${1:-origin/main}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 2

HITS=0

# guard <label> <regex> <pathspec...>
guard() {
  local label="$1" pattern="$2"
  shift 2
  local out
  out="$(git diff -U0 "$BASE"...HEAD -- "$@" \
    | awk '/^\+\+\+ /{file=substr($0,7); next} /^@@/{split($3,a,/[,+]/); line=a[2]-1; next} /^\+/{line++; print file":"line": "substr($0,2)}' \
    | grep -E "$pattern")"
  if [[ -n "$out" ]]; then
    echo "[$label]"
    echo "$out" | head -n 15 | sed 's/^/  /'
    HITS=1
  fi
}

# Hardcoded colors (AGENTS.md: design tokens only).
guard "hardcoded color" '#[0-9a-fA-F]{3,8}\b|rgba?\([0-9]|hsla?\([0-9]' \
  'frontend/src/**/*.tsx' 'frontend/src/**/*.ts' ':!frontend/src/app/globals.css'
# Sample/mock data newly used by pages or containers (real code paths).
guard "sample data in real route" '\b(sample|mock)[A-Z][A-Za-z]*' \
  'frontend/src/app' 'frontend/src/**/containers/**'
# Debug leftovers.
guard "debug leftover" 'console\.(log|debug)\(|debugger;|\bprint\(|breakpoint\(\)' \
  'frontend/src' 'backend/apps' 'backend/common' ':!**/tests/**' ':!**/*.test.ts'
# Raw fetch outside the api/ layer.
guard "fetch outside api/" '\bfetch\(' \
  'frontend/src/**/components/**' 'frontend/src/**/containers/**' 'frontend/src/**/hooks/**'
# HTTP errors raised from the service layer (use common.errors.RuleViolation).
guard "HttpError in services" 'HttpError' 'backend/apps/*/services.py'
# Celery beat schedule replaced in code instead of extending settings.
guard "beat_schedule override" 'beat_schedule\s*=' 'backend/config/celery.py'

if [[ "$HITS" == 0 ]]; then
  echo "diff-guards: clean"
fi
exit "$HITS"
