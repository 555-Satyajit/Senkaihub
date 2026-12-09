---
name: fix-ci
description: Diagnose and fix a failed SenkaiHub GitHub Actions run (CI Checks). Pulls only the failing log lines, reproduces locally with the same steps, fixes, and pushes to a branch. Use when CI is red, a check failed, or a PR is blocked.
---

# /fix-ci

1. **Find the failure** (keep output short):
   `gh run list --limit 5`
   `gh run view <run-id> --log-failed | tail -n 80`
2. **Branch.** If the failure is on `main`, create `fix/ci-<short-slug>` from `origin/main`. If it is on a PR branch, stay on that branch.
3. **Reproduce locally:** `scripts/check.sh` runs the exact CI steps. CI stops at the first failing step of each job; the local run shows every failing step at once.
4. **Fix** using `/run-checks` (root-cause fixes only, no suppressions).
5. **Ship:** commit `fix(ci): <what was broken>` and push the branch. For a `main` failure, open a PR with `/ship-pr`.
