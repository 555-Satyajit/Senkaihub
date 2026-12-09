---
trigger: glob
globs: "frontend/**/*.ts, frontend/**/*.tsx, frontend/**/*.css"
description: "SenkaiHub frontend rules: shadcn, design tokens, layering, React patterns"
---

# Frontend rules (Next.js + TypeScript + shadcn/ui)

Full architecture: skill `senkaihub-code-standards` (read its `references/` only when you need detail).

## Components and styling
- Use shadcn/ui from `src/components/ui/` first. If one is missing: `cd frontend && pnpm dlx shadcn@canary add <name>`. Never hand-build Input, Textarea, Dialog, Tooltip, Select, etc.
- Colors only from tokens in `src/app/globals.css`: `bg-background`, `bg-card`, `text-card-foreground`, `bg-secondary`, `bg-muted`, `text-muted-foreground`, `border-border`, `text-primary`/`bg-primary` (Crimson Flame), `text-accent`/`bg-accent` (Solar Flame Gold).
- Never write hex/rgb/hsl literals: no `bg-[#...]`, `shadow-[...rgba(...)]`, inline `style={{ color }}`. Use `shadow-*`, `ring-*`, opacity modifiers (`bg-primary/20`), or a new token in `globals.css`.
- Radii: `rounded-lg`, `rounded-md`, `rounded-sm`.
- Clickable things are `<Button>`/`<button>`/`<Link>`, never a bare `div` with `onClick`. Inputs need a label or `aria-label`.

## Layers (one direction only)
`api/` → `model/` → `hooks/` → `containers/` → `components/`; pages in `app/` only arrange containers.
- HTTP only in `features/<f>/api/`, using `apiClient` / `getCsrfToken` from `src/lib/api/client.ts`. Never copy a `getCookie` helper or call `fetch` elsewhere.
- Types for API data come from `src/lib/api/schema.d.ts` (generated). Do not hand-write duplicate shapes.
- `components/` = props in, JSX out. No API calls, no data hooks. A file that calls a data hook is a container.
- Containers call hooks, never `api/` directly.
- Cross-feature imports only through the feature's `index.ts`.

## React patterns (these are lint errors in CI)
- No `any`. Use generated types, `unknown` + narrowing, or a precise type.
- No synchronous `setState` in `useEffect` body. Derive from props, use `key` to reset state, or React Query.
- No impure calls during render (`Date.now()`, `Math.random()`, `new Date()`); compute in an effect, event, or memoized value.
- Server data uses React Query. Only invalidate/update query keys that actually exist.
- Optimistic updates need rollback in `onError`. Never optimistic for votes or anything the server can reject.
- Every container shows loading, error (with retry), and empty states. An error is never shown as "empty" or "end of list".

## Data
- `sample-*`/`mock*` data is for unbuilt screens only. Never mix it into a screen that talks to the real API, and never let a route return sample data for unknown ids (use `notFound()`).
- Idempotency keys: generate once per user action and reuse on retry.
- Split files over ~200 lines.
