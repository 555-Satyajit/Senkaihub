---
name: senkaihub-code-standards
description: Folder structure and architecture rules for SenkaiHub (Next.js + Django Ninja + PostgreSQL). Keeps business logic, data fetching, and UI strictly separated using a feature-driven, layered structure. Use this skill whenever writing, editing, reviewing, refactoring, or scaffolding ANY SenkaiHub code - components, hooks, API calls, pages, forms, Django models, endpoints, services, Celery tasks, tests - and whenever deciding which folder or file a piece of code belongs in. Also use it when the user asks "where should this go", "how should I structure this", or mentions clans, vaults, wars, hall of fame, tracker, feed, or chat code, even if they don't mention the standards.
---

# SenkaiHub Code Standards

These rules decide **where code lives** and **what each layer may do**. Business logic, data fetching, and UI never mix. Follow them for every file you create or change.

Read the reference files when you need detail:
- `references/frontend-structure.md` - full frontend tree, naming, import rules
- `references/backend-structure.md` - full Django tree and layer rules
- `references/templates.md` - copy-ready code templates for every layer

---

## 1. Repository layout

```text
senkaihub/
├── frontend/          # Next.js app (TypeScript)
├── backend/           # Django + Django Ninja
├── infra/             # docker-compose files, Caddyfile, deploy scripts
└── docs/              # architecture notes, decision records
```

Never put backend code in `frontend/` or the reverse. Shared contracts flow one way: Django Ninja generates an OpenAPI spec, and the frontend generates its types from it.

---

## 2. The core idea: one direction of dependency

Frontend layers, from lowest to highest. A layer may only import from layers **below** it.

```text
Layer 1  api/          HTTP calls only. No React. No business rules.
Layer 2  model/        Pure business logic: rules, mappers, selectors. No React. No HTTP.
Layer 3  hooks/        React Query + model. Computes ready-to-render state. No JSX.
Layer 4  containers/   Calls hooks, handles loading/error/empty, passes props down.
Layer 5  components/   Presentational. Props in, JSX out. No hooks that fetch, no HTTP.
```

Pages in `app/` sit above all of this and only arrange containers.

Backend layers, from lowest to highest:

```text
models.py      data shape and invariants only
selectors.py   read queries (no side effects)
services.py    ALL business rules and writes
permissions.py access rules (e.g. vault unlock)
api.py         thin Django Ninja endpoints: validate, call service/selector, return schema
tasks.py       Celery tasks: call services, never contain rules themselves
```

---

## 3. Where does this code go? (decision table)

| If the code... | It goes in |
|---|---|
| Calls the backend over HTTP | `features/<f>/api/<name>-api.ts` |
| Decides a rule (can this user vote? is this locked? how many episodes behind?) | `features/<f>/model/` (pure function) |
| Uses `useQuery` / `useMutation`, caches, invalidates | `features/<f>/hooks/use-<name>.ts` |
| Calls a hook and chooses what to render (loading, error, empty, data) | `features/<f>/containers/<Name>Container.tsx` |
| Only renders given props (cards, lists, buttons, layout) | `features/<f>/components/<Name>.tsx` |
| Is reused by 2+ features and has no domain knowledge | `components/` (shared) |
| Is a raw shadcn primitive | `components/ui/` |
| Is a route, layout, or metadata | `app/**` (thin page shell) |
| Is a type generated from the API | `lib/api/schema.d.ts` (never edit by hand) |
| Is a UI-only type (props, view models) | `features/<f>/types.ts` |
| Is a global singleton (api client, query client) | `lib/` or `providers/` |
| Enforces a business rule on the server | `backend/apps/<domain>/services.py` |
| Reads data for an endpoint | `backend/apps/<domain>/selectors.py` |
| Is a Django Ninja endpoint | `backend/apps/<domain>/api.py` |
| Runs in the background or on a schedule | `backend/apps/<domain>/tasks.py` calling a service |

If a file does two of these jobs, split it.

---

## 4. Hard rules (never break)

1. **UI never fetches.** Components and containers never call `fetch`, `openapi-fetch`, or `axios` directly. Only `api/` files do.
2. **Business rules live in `model/` (frontend) and `services.py` (backend).** Not in JSX, not in hooks, not in API endpoints.
3. **The server enforces every lock.** A locked spoiler vault response must never contain the protected content. Frontend flags like `isLocked` are presentation only. Never rely on the client to hide data.
4. **One API client, generated types.** Use `openapi-fetch` with types generated from the Django Ninja OpenAPI spec. Do not hand-write types that duplicate API shapes.
5. **Features do not reach into each other.** Import another feature only through its `index.ts` public API.
6. **Pages are thin.** A `page.tsx` reads params, sets metadata, prefetches, and arranges containers. Aim for under 50 lines.
7. **No business logic in `api.py`.** Endpoints validate input, call one service or selector, and return a schema.
8. **Every user-generated HTML is sanitized twice:** `nh3` on the server before saving, `DOMPurify` before rendering.
9. **Uploads never pass through the web server.** Django issues a pre-signed R2 URL with size and content-type limits; the client uploads with Uppy; the server verifies and generates thumbnails before the file counts.
10. **Auth lives in httpOnly cookies.** Never store tokens in `localStorage`. Handle CSRF.
11. **Colors come from semantic tokens** (`bg-background`, `text-foreground`, `border-border`, and clan CSS variables), not hard-coded `zinc-*` classes. Dark mode and clan themes are theme values, not scattered class names.

---

## 5. Behavior rules by situation

**Optimistic updates.** Allowed only for low-stakes actions that the server will almost always accept (likes, follows, bookmarks). Use `onMutate` with rollback in `onError`. **Never** use optimistic updates for contest votes, war entries, or anything the server can reject for rule reasons. Show a pending state and update when the server confirms.

**Caching.** Set `staleTime` per query based on how wrong stale data would be. After an AniList sync, invalidate vault, tracker, and clan-access queries. On logout, clear the entire query cache.

**Server vs client rendering.** Public pages (clan pages, hall of fame, vault landing, share cards) fetch on the server and hand data to React Query through hydration, so previews and first paint have real data. Logged-in interactive parts are client components. Layer 1 functions are plain async functions, so they run in either place.

**Container vs presentational.** A container calls hooks and decides what to show. A presentational component receives props and renders. If a component calls a data hook, it is a container and belongs in `containers/`. Do not call a component "pure UI" if it uses a data hook.

**Pragmatism.** Do not create five files for a trivial static component. A presentational component with no data needs only `components/`. Split any file over about 200 lines.

**Errors and states.** Every container handles loading (skeleton), error (retry), and empty states. The API returns a consistent error shape. Add error boundaries at feature level.

**Forms.** Use `react-hook-form` with `zod`. Put the zod schema in the feature's `model/`, and reuse it in the form component.

---

## 6. Naming conventions

| Thing | Convention | Example |
|---|---|---|
| Folders and files | kebab-case | `vault-access.ts` |
| React components | PascalCase file and export | `VaultDiscussionContainer.tsx` |
| Hooks | `use-` prefix, camelCase export | `use-vault-access.ts` exports `useVaultAccess` |
| API files | `<name>-api.ts` | `vault-api.ts` |
| Model files | descriptive noun | `vault-access.ts`, `vote-rules.ts` |
| Feature public API | `index.ts` | exports only what other features may use |
| Django apps | singular domain, lowercase | `clans`, `vaults`, `wars` |
| Tests | beside the code, `tests/` in Django, `*.test.ts` on frontend | `vault-access.test.ts` |

---

## 7. Workflow when asked to write code

1. Identify the **feature/domain** (clans, vaults, wars, hall-of-fame, tracker, feed, chat, users).
2. Use the decision table in section 3 to pick the layer and file for each piece.
3. Start from the template in `references/templates.md`, adapting names.
4. Write the **lowest layer first** (backend service and tests, then API, then model, then hook, then container, then component, then page).
5. Check the finished work against the checklist below.
6. If the user's request would break a hard rule, say so briefly, follow the rule, and explain the compliant alternative.

---

## 8. Final checklist

- [ ] No fetching inside any component or container
- [ ] Every business rule is in `model/` or `services.py`, with a test
- [ ] Locked content is withheld by the server, not hidden by the client
- [ ] Types come from the generated schema, not duplicated by hand
- [ ] No cross-feature imports except through `index.ts`
- [ ] Page shell is thin and sets metadata
- [ ] Loading, error, and empty states exist
- [ ] Votes are not optimistic
- [ ] User HTML sanitized on both sides
- [ ] No hard-coded color classes where a semantic token exists
- [ ] Files are under about 200 lines and named per convention
