# Code Templates

Contents: frontend layers 1 to 5, page shell with server prefetch, optimistic like, Django service, API endpoint, permission, test.

Adapt names. Verify library APIs against the installed versions (Next.js `params` handling in particular has changed between versions).

---

## Frontend

### API client (`lib/api/client.ts`)

```ts
import createClient from "openapi-fetch";
import type { paths } from "./schema";

export const api = createClient<paths>({
  baseUrl: process.env.NEXT_PUBLIC_API_URL,
  credentials: "include", // httpOnly session cookie
});
```

### Layer 1: API (`features/vaults/api/vault-api.ts`)

No React. No business rules. Returns generated types.

```ts
import { api } from "@/lib/api/client";

export async function fetchVaultThread(animeId: string, episode: number) {
  const { data, error } = await api.GET(
    "/api/vaults/{anime_id}/episodes/{episode}",
    { params: { path: { anime_id: animeId, episode } } },
  );
  if (error) throw error;
  return data; // union: unlocked (with comments) | locked (no content)
}
```

### Layer 2: Model (`features/vaults/model/vault-access.ts`)

Pure TypeScript. No React, no HTTP. Easy to test.

```ts
export type LockedInfo = {
  status: "locked";
  animeTitle: string;
  requiredEpisode: number;
  userEpisode: number;
};

export function episodesBehind(info: Pick<LockedInfo, "requiredEpisode" | "userEpisode">) {
  return Math.max(0, info.requiredEpisode - info.userEpisode);
}

export function lockMessage(info: LockedInfo) {
  const n = episodesBehind(info);
  return n === 1 ? "You are 1 episode behind." : `You are ${n} episodes behind.`;
}
```

```ts
// vault-access.test.ts
import { episodesBehind } from "./vault-access";

test("never negative", () => {
  expect(episodesBehind({ requiredEpisode: 3, userEpisode: 9 })).toBe(0);
});
```

### Layer 3: Hook (`features/vaults/hooks/use-vault-access.ts`)

React Query plus model. Returns ready-to-render state. No JSX.

```ts
import { useQuery } from "@tanstack/react-query";
import { fetchVaultThread } from "../api/vault-api";
import { episodesBehind } from "../model/vault-access";

export const vaultKey = (animeId: string, episode: number) =>
  ["vault", animeId, episode] as const;

export function useVaultAccess(animeId: string, episode: number) {
  const query = useQuery({
    queryKey: vaultKey(animeId, episode),
    queryFn: () => fetchVaultThread(animeId, episode),
    staleTime: 60_000,
  });

  const data = query.data;
  const isLocked = data?.status === "locked";

  return {
    isLoading: query.isLoading,
    isError: query.isError,
    refetch: query.refetch,
    isLocked,
    locked: isLocked ? { ...data, behind: episodesBehind(data) } : null,
    thread: data?.status === "unlocked" ? data : null,
  };
}
```

### Layer 4: Container (`features/vaults/containers/VaultDiscussionContainer.tsx`)

Calls hooks. Chooses what to render. No styling decisions beyond layout of states.

```tsx
"use client";

import { useVaultAccess } from "../hooks/use-vault-access";
import { LockedGateCard } from "../components/LockedGateCard";
import { VaultThreadView } from "../components/VaultThreadView";
import { VaultSkeleton } from "../components/VaultSkeleton";
import { ErrorState } from "@/components/feedback/ErrorState";

type Props = { animeId: string; episode: number };

export function VaultDiscussionContainer({ animeId, episode }: Props) {
  const { isLoading, isError, refetch, locked, thread } = useVaultAccess(animeId, episode);

  if (isLoading) return <VaultSkeleton />;
  if (isError) return <ErrorState onRetry={refetch} />;
  if (locked) return <LockedGateCard info={locked} behind={locked.behind} />;
  if (!thread) return null;
  return <VaultThreadView thread={thread} />;
}
```

### Layer 5: Presentational component (`features/vaults/components/LockedGateCard.tsx`)

Props in, JSX out. Semantic color tokens.

```tsx
import { lockMessage, type LockedInfo } from "../model/vault-access";

type Props = { info: LockedInfo; behind: number };

export function LockedGateCard({ info }: Props) {
  return (
    <section className="rounded-xl border border-border bg-card p-6 text-card-foreground">
      <h2 className="text-xl font-semibold">{info.animeTitle}: Episode {info.requiredEpisode}</h2>
      <p className="mt-2 text-muted-foreground">{lockMessage(info)}</p>
    </section>
  );
}
```

### Page shell with server prefetch (`app/vaults/[animeId]/episode/[ep]/page.tsx`)

Thin. Metadata uses real data. Verify the `params` type for your Next.js version (recent versions pass a Promise).

```tsx
import type { Metadata } from "next";
import { dehydrate, HydrationBoundary } from "@tanstack/react-query";
import { getQueryClient } from "@/lib/query/get-query-client";
import { fetchVaultSummary } from "@/features/vaults/api/vault-api";
import { VaultDiscussionContainer } from "@/features/vaults";

type Props = { params: Promise<{ animeId: string; ep: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { animeId, ep } = await params;
  const summary = await fetchVaultSummary(animeId, Number(ep)); // public fields only
  return {
    title: `${summary.animeTitle} Episode ${ep} Vault | SenkaiHub`,
    description: "Spoiler-safe discussion unlocked by your watch progress.",
  };
}

export default async function Page({ params }: Props) {
  const { animeId, ep } = await params;
  const queryClient = getQueryClient();
  // Prefetch only PUBLIC data on the server. Access-controlled data stays client-side.
  return (
    <HydrationBoundary state={dehydrate(queryClient)}>
      <main className="container mx-auto max-w-4xl py-6">
        <VaultDiscussionContainer animeId={animeId} episode={Number(ep)} />
      </main>
    </HydrationBoundary>
  );
}
```

### Optimistic like (allowed) (`features/feed/hooks/use-toggle-like.ts`)

```ts
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toggleLike } from "../api/feed-api";

export function useToggleLike(postId: string) {
  const qc = useQueryClient();
  const key = ["post", postId] as const;

  return useMutation({
    mutationFn: () => toggleLike(postId),
    onMutate: async () => {
      await qc.cancelQueries({ queryKey: key });
      const previous = qc.getQueryData<{ liked: boolean; likes: number }>(key);
      if (previous) {
        qc.setQueryData(key, {
          liked: !previous.liked,
          likes: previous.likes + (previous.liked ? -1 : 1),
        });
      }
      return { previous };
    },
    onError: (_e, _v, ctx) => ctx?.previous && qc.setQueryData(key, ctx.previous),
    onSettled: () => qc.invalidateQueries({ queryKey: key }),
  });
}
```

### Vote (NOT optimistic) (`features/wars/hooks/use-cast-vote.ts`)

```ts
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { castVote } from "../api/war-api";

export function useCastVote(roundId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (entryId: string) => castVote(roundId, entryId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["round", roundId] }),
  });
  // UI shows a pending state via mutation.isPending, then the confirmed result.
}
```

---

## Backend

### Permission (`apps/vaults/permissions.py`)

```python
def can_view_vault_thread(user, thread) -> bool:
    progress = user.tracker_progress_for(thread.anime_id)  # synced from AniList
    return progress is not None and progress.episode >= thread.min_episode
```

### Service (`apps/wars/services.py`)

```python
from django.db import transaction
from apps.wars.models import Entry, Round, Vote
from common.errors import RuleViolation


@transaction.atomic
def cast_vote(*, user, entry_id: int) -> Vote:
    entry = Entry.objects.select_related("round", "clan").select_for_update().get(pk=entry_id)

    if not entry.round.is_open():
        raise RuleViolation("round_closed", "Voting for this round has ended.")
    if user.clan_id == entry.clan_id:
        raise RuleViolation("own_clan", "You cannot vote for your own clan.")
    if not user.meets_vote_requirements():
        raise RuleViolation("not_eligible", "Your account is not yet eligible to vote.")
    if Vote.objects.filter(user=user, entry=entry).exists():
        raise RuleViolation("duplicate", "You already voted for this entry.")

    return Vote.objects.create(user=user, entry=entry)
```

### Selector (`apps/vaults/selectors.py`)

```python
from apps.vaults.models import VaultThread


def get_thread_with_comments(*, anime_id: str, episode: int):
    return (
        VaultThread.objects.filter(anime_id=anime_id, episode=episode)
        .prefetch_related("comments__author")
        .first()
    )
```

### Endpoint (`apps/vaults/api.py`)

Thin: authenticate, check access, call selector, return the right schema. Locked responses carry no content.

```python
from ninja import Router
from apps.vaults import selectors
from apps.vaults.permissions import can_view_vault_thread
from apps.vaults.schemas import LockedOut, UnlockedOut

router = Router(tags=["vaults"])


@router.get("/{anime_id}/episodes/{episode}", response={200: UnlockedOut | LockedOut})
def get_vault(request, anime_id: str, episode: int):
    thread = selectors.get_thread_with_comments(anime_id=anime_id, episode=episode)
    if not can_view_vault_thread(request.user, thread):
        return LockedOut.from_thread(thread, user=request.user)  # no comments included
    return UnlockedOut.from_thread(thread)
```

### Test (`apps/vaults/tests/test_permissions.py`)

```python
import pytest

@pytest.mark.django_db
def test_locked_user_gets_no_comment_text(client, behind_user, thread_with_comments):
    client.force_login(behind_user)
    res = client.get(f"/api/vaults/{thread_with_comments.anime_id}/episodes/{thread_with_comments.episode}")
    body = res.json()
    assert body["status"] == "locked"
    assert "comments" not in body
```

### Celery task (`apps/wars/tasks.py`)

```python
from celery import shared_task
from apps.wars import services


@shared_task(bind=True, max_retries=3)
def close_round(self, round_id: int):
    services.close_round(round_id=round_id)  # idempotent: safe to run twice
```
