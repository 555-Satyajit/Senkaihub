# Frontend Structure Reference

Contents: full tree, shared folders, import boundaries, feature template, enforcement.

## Full tree

```text
frontend/
└── src/
    ├── app/                              # ROUTING ONLY: thin page shells, layouts, metadata
    │   ├── layout.tsx
    │   ├── page.tsx                      # feed (/)
    │   ├── (auth)/                       # login, register, OAuth callback
    │   ├── clans/                        # /clans, /clans/[slug]
    │   ├── vaults/                       # /vaults, /vaults/[animeId]/episode/[ep]
    │   ├── wars/                         # /wars, /wars/[warId]
    │   ├── hall-of-fame/
    │   ├── messages/                     # chat (when it ships)
    │   └── user/[username]/
    │
    ├── features/                         # DOMAIN MODULES (one folder per domain)
    │   ├── clans/
    │   ├── vaults/
    │   ├── wars/
    │   ├── hall-of-fame/
    │   ├── tracker/
    │   ├── feed/
    │   ├── chat/
    │   └── users/
    │
    ├── components/                       # SHARED, DOMAIN-FREE UI
    │   ├── ui/                           # raw shadcn/ui primitives
    │   ├── layout/                       # Navbar, Sidebar, Footer, MobileNav
    │   ├── media/                        # BlurhashImage, Lightbox, MediaGallery
    │   ├── editor/                       # TiptapEditor + spoiler extension
    │   └── feedback/                     # Skeletons, ErrorState, EmptyState, ErrorBoundary
    │
    ├── lib/                              # CORE UTILITIES AND SINGLETONS
    │   ├── api/
    │   │   ├── client.ts                 # configured openapi-fetch client
    │   │   └── schema.d.ts               # GENERATED from OpenAPI. Never edit by hand.
    │   ├── query/
    │   │   ├── get-query-client.ts       # server/client query client factory
    │   │   └── query-keys.ts             # shared key helpers
    │   ├── utils.ts                      # cn() helper
    │   └── env.ts                        # validated environment variables
    │
    ├── providers/                        # query-provider, theme-provider
    ├── styles/                           # globals.css, theme tokens, clan theme variables
    └── config/                           # constants, feature flags, route helpers
```

## One feature module

```text
features/vaults/
├── api/
│   └── vault-api.ts                      # Layer 1: HTTP only
├── model/
│   ├── vault-access.ts                   # Layer 2: pure rules (episodesBehind, canUnlock)
│   ├── vault-access.test.ts
│   └── vault-schemas.ts                  # zod schemas for forms
├── hooks/
│   ├── use-vault-access.ts               # Layer 3: React Query + model
│   └── use-post-vault-comment.ts
├── containers/
│   └── VaultDiscussionContainer.tsx      # Layer 4: calls hooks, picks state to render
├── components/
│   ├── LockedGateCard.tsx                # Layer 5: props only
│   ├── CommentList.tsx
│   └── VaultHeader.tsx
├── types.ts                              # UI-only types (props, view models)
└── index.ts                              # PUBLIC API of the feature
```

## Import boundaries

Allowed directions only:

```text
app  ->  features (via index.ts)  ->  components, lib, providers, config
features/<a>  ->  features/<b> ONLY through features/<b>/index.ts
components   ->  lib, config          (never features)
lib          ->  nothing in this app
```

Inside a feature:

```text
containers -> hooks, components, model(types only)
components -> other components, components/ui, model (pure helpers only)
hooks      -> api, model
model      -> nothing (pure TypeScript)
api        -> lib/api/client, generated types
```

`api/` and `model/` must never import React. Add this check to review: if a file in those folders imports `react`, it is in the wrong place.

## What goes in `index.ts`

Export only what other features legitimately need: usually a container or two and a few types. Never export `api/` functions or internal components.

```ts
// features/vaults/index.ts
export { VaultDiscussionContainer } from "./containers/VaultDiscussionContainer";
export type { VaultSummary } from "./types";
```

## Enforcement (set up once)

- ESLint `no-restricted-imports` or `eslint-plugin-boundaries` to forbid deep imports into other features and React imports in `api/` and `model/`.
- Path alias `@/` pointing at `src/`.
- `openapi-typescript` script that regenerates `lib/api/schema.d.ts` from the backend's OpenAPI JSON. Run it in CI and fail the build if the committed file is stale.
- Tests for everything in `model/`. These are pure functions, so they are cheap to test.

## Shared components rule

`components/` must stay domain-free. If a component mentions clans, vaults, or wars, it belongs in that feature's `components/`, not the shared folder.
