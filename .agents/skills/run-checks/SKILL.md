---
name: run-checks
description: Run the same lint, format, type-check, and test steps as SenkaiHub CI and fix failures until they pass. Use after every code change, before saying a task is done, and before /ship-pr.
---

# /run-checks

1. Run `scripts/check.sh` from the repo root.
   - Only backend changed: `scripts/check.sh backend`. Only frontend: `scripts/check.sh frontend`.
   - Passing steps print one line; failing steps print the error tail. Full logs are in `.check-logs/<step>.log`; `grep` them instead of reading them whole.
2. If ruff fails, first run the autofix in `backend/`: `ruff check --fix . && ruff format .`
3. Fix the remaining errors at the root cause. Not allowed without the user's explicit OK:
   - `# noqa`, `eslint-disable`, `@ts-ignore`, `@ts-expect-error`, `any`
   - skipping, deleting, or weakening tests or assertions
   - editing CI config or `scripts/` to make a check pass
4. Re-run only the failing scope. Stop after 3 fix rounds and report what still fails (`file:line` + one-line reason).
5. The task is done only when the output ends with `RESULT: ALL PASSED`. Quote that line in your reply.
