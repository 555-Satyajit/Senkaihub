# SenkaiHub Agent Rules

These rules are permanent project guidelines and must be followed on every task. This file is always loaded, so it stays short; detail lives in the files it points to.

## 1. Workflow (every task)
1. `/start-task` → branch from `origin/main`, plan, **wait for approval**.
2. Implement, lowest layer first.
3. `/run-checks` → must end with `RESULT: ALL PASSED`.
4. `/ship-pr` → self-review, docs sync, commit, push branch, open PR.
5. CI red? `/fix-ci`.

Hard rules:
- Never commit or push to `main`. Never `--no-verify`. Never force-push without asking.
- One feature per branch and PR. Split anything over ~500 changed lines.
- A task is **not done** until `scripts/check.sh` ends with `RESULT: ALL PASSED` and you quote that line.
- Never silence a check (`noqa`, `eslint-disable`, `@ts-ignore`, `any`, skipped tests) without the user's OK.

## 2. Area rules (read before editing that area)
- `frontend/**` → `.agents/rules/frontend.md` (shadcn/ui only, design tokens only, layering, React patterns)
- `backend/**` → `.agents/rules/backend.md` (layering, `RuleViolation`, concurrency, caching, Celery, ruff)
- Architecture and templates → skill `senkaihub-code-standards` (`api/` → `model/` → `hooks/` → `containers/` → `components/`; presentational components take props and never fetch).
- UI, HTML, CSS, or client JS work → use skill `modern-web-guidance` first.

## 3. Token economy
- Search (grep / code search) before opening files. Open only files you will change and their direct imports; read large files by line range.
- Do not re-read a file you just wrote. Do not paste whole files or long logs into replies.
- Use `scripts/check.sh` (compact output) instead of raw tool commands; `grep` `.check-logs/<step>.log` for detail.
- Load skill `references/` files only when the summary is not enough.
- Replies: what changed, what passed, what is left. No restating the plan.
- One task per conversation. Start a new conversation for the next task.

## 4. Documentation Sync (Strict — Applies to Every Task)
Before a task is considered done, check whether it affects the docs below and update them **in the same change**. Do not wait to be asked.

- **`docs/API_Docs.md`**: update when any API surface or flow changes:
  - New, removed, or renamed endpoints; changed method, path, auth/CSRF requirements, request/response shapes, status codes, or error cases.
  - Changes to caching (Valkey keys/TTL), storage (R2 uploads/presigning), sessions, or env vars needed to run the flow.
  - Follow the existing format: a numbered `## Step N: ...` section per flow, with endpoint, payload, responses, and notes. Edit existing steps instead of duplicating them.
- **`docs/system.excalidraw`**: update when architecture or flow changes:
  - New or removed services/infrastructure (DB, cache, queue, storage, third-party APIs), new modules, or changes in how frontend → API → services → data connect.
  - Add a new titled frame per module (matching the existing "SenkaiHub <Module> ..." frames) or edit the existing frame. Keep it valid Excalidraw JSON (unique element ids, arrow `startBinding`/`endBinding` pointing at real elements, bound text `containerId` set).
- **Skip only when** the change truly doesn't touch either (e.g. pure styling, copy tweaks, refactors with no contract or flow change). When skipping, say so briefly in the final summary ("Docs: no API/architecture change").
- In the final summary of every task, state which of these files were updated.
