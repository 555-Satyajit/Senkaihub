# AI Agent Workflow (Antigravity)

How to work on SenkaiHub with an AI agent (Antigravity, or any agent that reads `AGENTS.md`) so changes land clean, pass CI the first time, and cost fewer tokens.

## What is in the repo

| Path | Loaded | Purpose |
|---|---|---|
| `AGENTS.md` | Every turn | Short core rules, workflow, token rules, docs sync |
| `.agents/rules/frontend.md` | Only when editing `frontend/**` | shadcn, design tokens, layering, React lint rules |
| `.agents/rules/backend.md` | Only when editing `backend/**` | Layering, errors, concurrency, caching, Celery, ruff |
| `.agents/skills/senkaihub-code-standards/` | On demand | Full architecture + code templates |
| `.agents/skills/start-task/` → `/start-task` | On demand | Branch, scope check, plan, wait for approval |
| `.agents/skills/run-checks/` → `/run-checks` | On demand | Run CI checks locally and fix |
| `.agents/skills/ship-pr/` → `/ship-pr` | On demand | Self-review, docs, commit, push, open PR |
| `.agents/skills/fix-ci/` → `/fix-ci` | On demand | Fix a red GitHub Actions run |
| `scripts/check.sh` | — | Same steps as CI, compact output |
| `scripts/diff-guards.sh` | — | Catches hardcoded colors, sample data, debug leftovers, etc. in your diff |
| `.githooks/pre-push` | — | Blocks pushes to `main`, runs checks before every push |

Rules and skills load only when relevant, so the agent's context stays small.

## One-time setup
1. Pull `main`.
2. Enable the git hook: `git config core.hooksPath .githooks`
3. In Antigravity, type `/` in the agent panel and confirm `start-task`, `run-checks`, `ship-pr`, and `fix-ci` appear.
4. Antigravity settings:
   - Set the agent to **request review** before applying changes (not "always proceed").
   - Model: use the larger model (Gemini 4 Carbon, or Orchestrator) for features that touch several files. Use Hydrogen for small, single-file fixes.
5. Windows: run the scripts from Git Bash or WSL.

## Daily flow

```
/start-task  →  approve plan  →  agent implements  →  /run-checks  →  /ship-pr  →  review + merge on GitHub
```

- One feature per conversation. Start a **new conversation** for the next task; long chats make the agent forget rules.
- If the plan touches more than one feature, accept the split it proposes.

## Prompts that work

**New feature**
```
/start-task Add bookmarks to posts.
Scope: backend endpoint already exists (POST /api/posts/{id}/bookmark); wire the frontend only.
Done when: bookmark persists after reload, feed and post detail both use it, /run-checks passes.
```

**Bug fix**
```
/start-task Fix: comments after the first 20 never load.
Where: frontend/src/features/comments/containers/CommentThreadContainer.tsx (hasMore/loadMore unused).
Done when: "Load more" appears and works, error state shows instead of "No comments yet", /run-checks passes.
```

**CI is red**
```
/fix-ci
```

**Finish**
```
/ship-pr
```

What makes a prompt work:
- **Start with a slash command**, so the agent follows the steps instead of improvising.
- **Name the place** (file, endpoint, feature folder), so it doesn't read the whole repo.
- **Say what "done" means** in checkable terms, and always include "/run-checks passes".
- **One goal per prompt.** "Do X, also Y, and polish Z" is how 58-file commits happen.

## When the agent ignores the rules
- Ask it to quote the `RESULT:` line from `scripts/check.sh`. No line means it didn't run the checks.
- Mention the rule file directly: "Follow @.agents/rules/frontend.md".
- If it keeps drifting, start a new conversation and re-run `/start-task`.
- The pre-push hook and CI still block broken code, but fixing it before pushing is cheaper.

## Never
- Push to `main`, or use `git push --no-verify`.
- Merge your own PR with red CI.
- Let the agent "fix" a check by disabling it (`noqa`, `eslint-disable`, `any`, `@ts-ignore`, deleting tests).
