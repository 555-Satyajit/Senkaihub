# SenkaiHub — API Docs & System Flow (Login & Onboarding)

> **Diagram:** `docs/system.excalidraw` (right side: *SenkaiHub Login & Onboarding System*)

---

## Step 1: CSRF Cookie Bootstrap (Before Any `POST` Request)
* **Endpoint:** `GET /api/v1/users/csrf`
* **Status Code:** `204 No Content`
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`csrf`, decorated with `@ensure_csrf_cookie`, `auth=None`)
  * **Frontend:** `frontend/src/lib/api/client.ts` & `frontend/src/features/auth/api/auth-api.ts`
* **How it works & Security (Interview-Grade):**
  * **What is a CSRF attack?** If you are logged into `senkaihub.com` (so your browser has `sessionid`), and you visit `evil.com`, `evil.com` can submit a hidden `<form>` or `fetch` to `senkaihub.com/api/v1/users/logout`. Your browser **automatically attaches** `sessionid` to that request, so Django would think *you* made it.
  * **How Django stops it (Double-Submit Cookie):** `GET /api/v1/users/csrf` sets a `csrftoken` cookie (`SameSite=Lax`, **not** `HttpOnly`). For any `POST`/`PATCH`/`DELETE`, our frontend (`client.ts`) reads `csrftoken` from `document.cookie` and copies it into the `X-CSRFToken` HTTP header.
  * **Why `evil.com` can't fake it:** Because of the browser's **Same-Origin Policy**, JavaScript on `evil.com` **cannot read** cookies belonging to `senkaihub.com`. It can trigger the browser to *send* `sessionid` automatically, but it cannot read `csrftoken` to put it into `X-CSRFToken`. Django compares the cookie vs. the header — if they don't match (or the header is missing), Django rejects it with **`403 Forbidden`**.
  * **Why `csrftoken` is NOT `HttpOnly`, while `sessionid` IS `HttpOnly`:** Frontend JS *needs* to read `csrftoken` to copy it into `X-CSRFToken`, whereas frontend JS should *never* read `sessionid` (so an XSS script can't steal your login session).

---

## Step 2: Google Sign-In (`django-allauth` OAuth2)
* **Endpoints:**
  * Start login: `POST /accounts/google/login/`
  * Google callback: `GET /accounts/google/login/callback/`
* **Status Codes:** `302 Found` (redirects to Google, then back to frontend `FRONTEND_URL`)
* **Where it lives:**
  * **Backend:** `backend/apps/users/adapters.py`, `backend/config/settings/base.py` (`SOCIALACCOUNT_PROVIDERS["google"]`, `CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS`), `backend/.env` (`GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`)
  * **Frontend:** `frontend/src/app/login/page.tsx`, `frontend/src/features/auth/containers/LoginContainer.tsx`, `frontend/src/features/auth/components/LoginFormCard.tsx`, `frontend/src/features/auth/hooks/use-google-sign-in.ts`
* **How it works & Security (Interview-Grade):**
  * **Authorization Code Flow (not Implicit):** Frontend submits to `/accounts/google/login/`. Django generates a random **`state`** token (stored in session) and redirects to Google with `GOOGLE_OAUTH_CLIENT_ID` + `state` + `redirect_uri`.
  * **Why `state` matters:** When Google redirects back to `/accounts/google/login/callback/?code=...&state=...`, `django-allauth` verifies `state` matches. This prevents **Login CSRF** (an attacker forcing you to log into *their* Google account).
  * **Why `GOOGLE_OAUTH_CLIENT_SECRET` stays on the backend:** Django exchanges the short-lived `code` for Google's `id_token` / `access_token` server-to-server using `GOOGLE_OAUTH_CLIENT_SECRET`. The browser never sees the secret or raw Google tokens.
  * **Why `HttpOnly` `sessionid` cookie (instead of `localStorage` JWT):** After verifying Google's `id_token`, Django creates/loads `User` + `SocialAccount` in PostgreSQL and sets an **`HttpOnly; SameSite=Lax` `sessionid` cookie**. If an XSS bug ever runs JS on your page, it **cannot** read `HttpOnly` cookies, whereas `localStorage` JWTs can be stolen in 1 line of JS.
  * **CORS & Trusted Origins:** `CORS_ALLOWED_ORIGINS` and `DJANGO_CSRF_TRUSTED_ORIGINS` ensure only `http://localhost:3000` (or your production domain) can make credentialed requests.

---

## Step 3: Session Check & Onboarding Gate
* **Endpoint:** `GET /api/v1/users/me`
* **Status Codes:**
  * `200 OK` (returns `MeOut`: user profile + onboarding status)
  * `401 Unauthorized` (no valid `sessionid` cookie)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`me`, `auth=django_auth`), `backend/apps/users/schemas.py` (`MeOut`), `backend/apps/users/models.py`
  * **Frontend:** `frontend/src/features/auth/hooks/use-current-user.ts`, `frontend/src/features/auth/containers/OnboardingGuard.tsx`, `frontend/src/features/auth/model/auth-redirect.ts`
* **How it works & Security (Interview-Grade):**
  * **Server-side session lookup:** Every protected page calls `GET /api/v1/users/me` with `credentials: "include"` so the browser sends `sessionid`. Django's `django_auth` middleware hashes/looks up `sessionid` in PostgreSQL (`django_session`), loads the `User`, and attaches it to `request.auth`.
  * **Why `401 Unauthorized` vs `403 Forbidden`:** `401` means *"we don't know who you are (not logged in / expired session)"* $\rightarrow$ redirect to `/login`. `403` means *"we know who you are, but you aren't allowed"*.
  * **Onboarding Gate:** If `200 OK` returns `needs_onboarding: true`, `OnboardingGuard` redirects to `/onboarding` so no user can bypass it by typing `/feed` in the URL bar. It is `true` until the account has both finished signing up (`onboarded_at`) and given a date of birth. `needs_only_date_of_birth: true` marks an account that signed up before the date was asked for: the page then asks only for that (Step 5). `/terms`, `/privacy`, `/guidelines` and `/support` stay open to everybody, also in the middle of signing up.
  * **The date of birth is private:** `date_of_birth` is only in the caller's own `MeOut`. It is never in a profile, a log or another member's response.
  * **Server-Side Onboarding Gate:** The redirect is only a convenience; the API enforces it too. Every endpoint that needs an account, reads included, uses `auth=onboarded_auth` (`backend/common/auth.py`, an `OnboardedAuth` subclass of Ninja's `SessionAuth`). Signed out still returns `401`. Signed in with `needs_onboarding: true` (no `onboarded_at`, or no date of birth) returns `403` with `{ "code": "onboarding_required", "message": "Finish setting up your account first." }`. Only `POST /api/users/logout`, `GET /api/users/me`, `GET /api/users/username-availability`, `POST /api/users/me/onboarding` and `POST /api/users/me/date-of-birth` keep plain `django_auth`, so that somebody can still finish signing up or leave. A test goes through the OpenAPI schema, so a new endpoint can't be forgotten.
  * **Public endpoints:** They answer an unfinished account as they answer a signed-out visitor: `viewer_of(request)` in `backend/common/auth.py` leaves out what their clan, follows or own posts would add.

---

## Step 4: Live Username Availability Check
* **Endpoint:** `GET /api/v1/users/username-availability?username=<value>`
* **Status Codes:**
  * `200 OK` (returns `UsernameAvailabilityOut`: `{ "available": bool, "reason": str | null }`)
  * `401 Unauthorized` (not logged in)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`username_availability`), `backend/apps/users/services.py` (`username_problem`), `backend/common/blocklist.py` + `backend/common/data/blocked_terms.txt`
  * **Frontend:** `frontend/src/features/auth/hooks/use-username-availability.ts`, `frontend/src/hooks/use-debounced-value.ts`, `frontend/src/features/auth/components/UsernameField.tsx`
* **How it works & Security (Interview-Grade):**
  * **Debouncing (Why we don't hit DB on every keystroke):** `use-debounced-value.ts` waits ~300–400ms after the user stops typing before calling the API, preventing unnecessary PostgreSQL queries.
  * **Blocklist & Normalization:** `services.username_problem` trims whitespace, validates length/characters, checks `backend/common/data/blocked_terms.txt` (profanity, reserved words like `admin`), and checks case-insensitive uniqueness in PostgreSQL.
  * **Why it's authenticated (`401` if not logged in):** Prevents anonymous bots from scraping/enumerating all existing usernames on SenkaiHub.

---

## Step 5: Complete Onboarding
* **Endpoints** (session + CSRF):
  * `POST /api/users/me/onboarding` with `{ "username", "avatar_url", "accept_terms": true, "date_of_birth": "YYYY-MM-DD" }` (`OnboardingIn`): a new account
  * `POST /api/users/me/date-of-birth` with `{ "date_of_birth": "YYYY-MM-DD" }` (`DateOfBirthIn`): once, for an account from before the date was asked for
* **Status Codes:**
  * `200 OK` (saved, returns updated `MeOut`)
  * `400 Bad Request`: `invalid_date_of_birth` (in the future, or more than 120 years ago; `field` is `date_of_birth`), and for onboarding an invalid or blocked username or avatar, or `terms_not_accepted`
  * `401 Unauthorized` (missing/expired `sessionid`)
  * `403 Forbidden`: missing/bad `X-CSRFToken`; `under_minimum_age` (onboarding: the account was erased and the session ended); `account_locked` (older account: it was locked and the session ended); `onboarding_required` (`date-of-birth` before onboarding)
  * `409 Conflict`: `username_taken`, `already_onboarded`, `date_of_birth_already_set`
  * `422`: a date that doesn't exist, such as 31 February
* **Setting:** `MINIMUM_AGE` (`16`, `backend/config/settings/base.py`)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` and `services.py` (`complete_onboarding`, `add_date_of_birth`), `backend/apps/users/age.py`, `backend/apps/users/migrations/0002_onboarding_fields.py`, `0011_date_of_birth.py`
  * **Frontend:** `frontend/src/app/onboarding/page.tsx`, and in `frontend/src/features/auth/`: `containers/OnboardingContainer.tsx`, `components/OnboardingForm.tsx`, `DateOfBirthForm.tsx` (older accounts), `AccountRefusedCard.tsx`, `model/onboarding-schema.ts` and `date-of-birth.ts` (Zod validation), `hooks/use-complete-onboarding.ts`, `use-add-date-of-birth.ts`
* **How it works & Security (Interview-Grade):**
  * **Never trust client validation:** Frontend validates with Zod (`onboarding-schema.ts`) for instant UX, **and** Django re-validates everything in `services.complete_onboarding` (because an attacker can bypass the UI and send raw `curl` requests).
  * **Race condition & `409 Conflict`:** Even if `username-availability` returned `available: true` 1 second ago, two users might submit the same username at the exact same millisecond. PostgreSQL's `UNIQUE` constraint catches this, and Django returns **`409 Conflict`** (resource already exists) instead of `400 Bad Request` (malformed input).
  * **Minimum age:** The server decides, with today's date in UTC. Somebody who turns 16 today may sign up. The form doesn't say which age passes before it is sent, and the refusal comes only from the API.
  * **Too young, new account:** The user row is deleted in the same transaction, with the email address and the Google link, together with the person's sessions (Google's id for them is in the session data). The page then explains it. Nothing is kept, so they can sign in with Google again. The only exception is the record of an earlier strike or ban, which stays (Step 40).
  * **Too young, older account:** The account is locked (`is_active = false`) and signed out, but nothing is erased, because it may have posts or clans. The date is kept, so that support can see the reason and correct it in the Django admin. Signing in again leads to `/login?error=account_locked`.
  * **Both `sessionid` + `X-CSRFToken` required:** Missing `sessionid` $\rightarrow$ `401`; missing/bad `X-CSRFToken` $\rightarrow$ `403`.

---

## Step 6: Logout
* **Endpoint:** `POST /api/v1/users/logout`
* **Status Codes:**
  * `204 No Content` (session cleared)
  * `401 Unauthorized` (not logged in)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`logout` $\rightarrow$ `django_logout(request)`)
  * **Frontend:** `frontend/src/features/auth/hooks/use-logout.ts`, `frontend/src/features/auth/containers/AccountActionContainer.tsx`
* **How it works & Security (Interview-Grade):**
  * **Why `POST` (not `GET`) for Logout:** If logout were `GET`, an attacker could put `<img src="https://senkaihub.com/api/v1/users/logout">` on any webpage and force-log you out. Making it `POST` requires `X-CSRFToken`.
  * **Server-side invalidation:** `django_logout(request)` deletes the session row from `django_session` in PostgreSQL and tells the browser to expire `sessionid`. Even if someone had copied the old cookie, it is dead immediately on the server.

---

## Local Runners
```powershell
# 1. Start PostgreSQL & Valkey
docker compose -f infra/docker-compose.yml up -d

# 2. Backend (http://localhost:8000)
backend\.venv\Scripts\python.exe backend\manage.py migrate
cd backend; .\.venv\Scripts\uvicorn.exe config.asgi:application --reload --port 8000 --timeout-graceful-shutdown 2; cd ..
# Use uvicorn, not runserver: the event stream (Step 31) needs an async server.
# The timeout keeps an open tab from holding up a reload.
cd backend; .\.venv\Scripts\pytest.exe

# 3. Celery worker (processes banner uploads; keep it running alongside the backend)
cd backend; .\.venv\Scripts\celery.exe -A config worker -l info --pool=solo

# 4. Frontend (http://localhost:3000)
cd frontend; pnpm run dev
cd frontend; pnpm test -- --run
```

---

## Step 7: Get Public / Private Profile (with Valkey Cache)
* **Endpoint:** `GET /api/users/{username}/profile`
* **Status Codes:**
  * `200 OK` (returns `ProfileOut`: `username`, `display_name`, `bio`, `avatar_url`, `banner_url`, `is_private`, `shards_earned`, `followers_count`, `following_count`, `is_following`, `apex_champion` (`{ count, best_rank, latest_period_type, latest_period_key } | null`), `is_verified_artist`, `artist_links` (verified links only: `[{ platform, handle, profile_url }]`, see Step 18), `date_joined`)
  * `403 Forbidden` (`private_profile`: the account is private and the viewer is neither its owner nor an accepted follower, see Step 38; `blocked_by_you`: the viewer blocked them, see Step 37)
  * `404 Not Found` (username does not exist, or they blocked the viewer)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`get_profile`, `auth=None`), `backend/apps/users/schemas.py` (`ProfileOut`), `backend/apps/users/models.py` (`User`, `Follow`)
  * **Frontend:** `frontend/src/app/profile/[username]/page.tsx`, `frontend/src/features/profile/api/profile-api.ts` (`fetchProfile`), `frontend/src/features/profile/hooks/use-profile.ts` (`useProfile`), `frontend/src/features/profile/containers/ProfileContainer.tsx`, `frontend/src/features/profile/components/ProfileHeaderCard.tsx` (shows `ApexChampionBadge` at `size="md"` next to the display name when `apexChampion` is non-null, linking to `/apex?tab=hall-of-fame&period=...&key=...`)
* **How it works & Security (Interview-Grade):**
  * **Cache-Aside with Valkey (`TTL = 300s`):** `get_profile` checks `cache.get("profile:{username}")` first (guarded so a Valkey outage degrades cleanly to PostgreSQL). On cache miss, it queries PostgreSQL—including one batched `champion_summaries_for_users` query for `apex_champion`—and stores the profile in Valkey with a 5-minute TTL (required because Valkey runs `volatile-lru`). `invalidate_hof_cache` clears `profile:{username}` when a user wins a Hall of Fame slot, and the artist link services and the User admin clear it when verification changes. Cached profiles that lack a newer field (`PROFILE_CACHE_ADDED_KEYS`) are ignored and rebuilt. Shard recounts and verification changes also set a new `profile:{username}:ver` (TTL 600 s). A cached profile is only used under the version it was read with, so a reader that started before the change can't bring old data back.
  * **Why `email` is never in `ProfileOut`:** Public profile endpoints must never leak private PII like `email`. Only `/api/users/me` (`MeOut`) returns `email` to the authenticated owner.
  * **Privacy Gate (`403`):** Even when cached, `get_profile` checks `profile["is_private"]` and the viewer's follow on every request, so a private profile is only for its owner and accepted followers. The switch clears the cached profile at once and again after the commit.
  * **Maintained `shards_earned`:** `User.shards_earned` stores the authoritative count of Soul Shards earned across the user's posts (`Post.apex_shards_count`, so only shards that count for The Apex: from other users at trust level 1 or higher, see Step 12) and non-deleted comments (`CommentSoulShard` where `user != comment.author`, at any trust level). Self-shards are excluded. It can therefore be lower than the likes shown on the user's posts. It is kept up to date by the shard flush tasks (`flush_soul_shards_task`, `flush_comment_soul_shards_task`), the synchronous fallback paths when Valkey is unavailable, and post/comment delete flows, invalidating `profile:{username}` on commit.

---

## Step 8: Update Own Profile
* **Endpoint:** `PATCH /api/users/me/profile`
* **Payload (`ProfileUpdateIn`):** `{ "display_name"?: "...", "bio"?: "...", "avatar_url"?: "...", "banner_url"?: "...", "is_private"?: bool }`
* **Status Codes:**
  * `200 OK` (returns updated `ProfileOut`)
  * `401 Unauthorized` (missing/expired `sessionid` or invalid `X-CSRFToken`)
  * `403 Forbidden` (`onboarding_required`, see Step 3)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`update_profile`, `auth=onboarded_auth`), `backend/apps/users/schemas.py` (`ProfileUpdateIn`), `backend/apps/users/migrations/0003_profile_fields.py`, `0004_shards_earned.py`
  * **Frontend:** `frontend/src/features/profile/api/profile-api.ts` (`updateMyProfile`), `frontend/src/features/profile/hooks/use-profile.ts` (`useUpdateProfile`), `frontend/src/features/profile/components/EditProfileDialog.tsx`
* **How it works & Security (Interview-Grade):**
  * **Partial Update (`PATCH`):** `payload.model_dump(exclude_unset=True)` updates only the fields the user actually sent, and `user.save(update_fields=...)` avoids overwriting unrelated columns.
  * **Cache Invalidation:** Immediately calls `cache.delete(f"profile:{user.username.lower()}")` so subsequent reads never serve stale data, and TanStack Query invalidates `["auth", "me"]` + updates `["profile", username]`.
  * **Single Source of Truth:** PostgreSQL is the sole source of truth (no `localStorage` overrides).

---

## Step 9: Follow / Unfollow User
* **Endpoints:**
  * Follow: `POST /api/users/{username}/follow`
  * Unfollow: `DELETE /api/users/{username}/follow`
* **Status Codes:**
  * `204 No Content` (followed / unfollowed; for a private account: asked / withdrawn, see Step 38)
  * `400 Bad Request` (cannot follow yourself)
  * `401 Unauthorized` (not logged in)
  * `403 Forbidden` (`onboarding_required`, see Step 3)
  * `404 Not Found` (target username does not exist, or there is a block between the two, see Step 37)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`follow_user`, `unfollow_user`), `backend/apps/users/follow_services.py`, `backend/apps/users/models.py` (`Follow` with `UniqueConstraint(fields=["follower", "following"])`), `backend/apps/users/migrations/0005_follow_model.py`
  * **Frontend:** `frontend/src/features/profile/api/profile-api.ts` (`followUser`, `unfollowUser`), `frontend/src/features/profile/hooks/use-profile.ts` (`useFollowUser`, `useUnfollowUser`), `frontend/src/features/profile/components/ProfileHeaderCard.tsx`
* **How it works & Security (Interview-Grade):**
  * **Idempotency & Race Conditions:** Both users' rows are locked first (`lock_pair`, Step 37). Paired with PostgreSQL's `UniqueConstraint(follower, following)`, that prevents duplicate follow rows even if a user double-clicks.
  * **Self-Follow Guard:** Rejects `target.id == request.auth.id` with `400 Bad Request`.
  * **Guest Guard:** If a signed-out visitor clicks **Follow** or **Message**, the UI shows an inline warning (`"Please sign in to follow users."` / `"Please sign in to message users."`) instead of firing an unauthenticated mutation.

---

## Step 10: Upload a Profile Banner (Cloudflare R2 + WebP)
* **Endpoints:**
  * Start: `POST /api/media/banner-uploads` with `{ "content_type": "image/jpeg" | "image/png" | "image/webp", "size": <bytes> }`
  * Confirm: `POST /api/media/banner-uploads/{upload_id}/confirm`
  * Status: `GET /api/media/banner-uploads/{upload_id}`
  * Use it: `PATCH /api/users/me/profile` with `{ "banner_url": "<banner_url from status>" }`
* **Status Codes:**
  * Start and confirm: `403` (`onboarding_required`, see Step 3). So does status.
  * Start: `201 Created` (returns `{ id, upload_url, headers, expires_in }`), `400` (`unsupported_type`, `file_too_large`), `401`, `429` (`too_many_uploads`, 20 banners per hour)
  * Confirm: `202 Accepted` (returns `UploadStatusOut`), `401`, `404` (not your upload). Only the request that moves the upload out of `pending` queues the task.
  * Status: `200 OK` with `status` = `pending` | `processing` | `ready` | `failed` | `discarded`, plus `banner_url` when ready and `error_code` / `error_message` when failed
* **Where it lives:**
  * **Backend:** `backend/apps/media/` (`storage.py` is the only R2 client, `images.py` converts with Pillow, `services.py` holds the rules, `tasks.py` runs `process_banner_upload_task` on Celery), `backend/apps/users/services.py` (`_check_banner` accepts your own ready upload)
  * **Frontend:** `frontend/src/features/media/` (`api/media-api.ts` uploads with Uppy, `lib/prepare-image.ts` crops and encodes in the browser, `hooks/use-banner-upload.ts`), `frontend/src/features/profile/components/BannerPicker.tsx`
* **How it works & Security (Interview-Grade):**
  * **Direct-to-R2 Upload:** The browser crops the image to 4:1, shrinks it to at most 1600 px wide, and encodes WebP (JPEG on browsers without a WebP encoder). Django returns a 5-minute presigned PUT URL signed for that exact `Content-Type` and `Content-Length`, and Uppy uploads straight to R2. The file never passes through our servers; R2 rejects a PUT with any other type or size (`403`).
  * **Server-Side Re-encode:** The browser's file is never trusted. The Celery task downloads the original (capped at 10 MB), opens it with Pillow restricted to JPEG/PNG/WebP, refuses decompression bombs (over 48 MP), requires at least 800×200, applies EXIF orientation, center-crops to 4:1, and saves WebP (quality 80). EXIF and XMP (GPS, camera) are stripped. The original is deleted and the result is stored at `banners/<user_id>/<uuid>.webp` with `Cache-Control: public, max-age=31536000, immutable`.
  * **Nothing Changes Until Save:** A ready upload only becomes the banner when the user saves the profile. Cancel discards the profile edit but does not delete the ready upload; the server deletes it when the user starts another valid upload. `PATCH` accepts `""`, the 8 presets, or the caller's own ready upload; another user's upload, or one already discarded, is rejected with `invalid_banner`. Starting a new upload in the dialog also deselects the unsaved one, so it is never submitted.
  * **Concurrency:** Starting an upload (quota check + discarding unsaved uploads), saving a banner in `PATCH`, and deleting a replaced banner all lock the user's row, so the hourly quota can't be overrun by parallel requests and a banner can't be discarded between being validated and saved.
  * **Cleanup:** Replacing an uploaded banner deletes its file after the transaction commits. Unsaved ready uploads are deleted when the user starts a new upload. If an R2 delete of a `banners/` file fails, the row stays `discarded` with its `result_key` set and Celery beat's hourly `purge_discarded_banners_task` retries it (`CELERY_BEAT_SCHEDULE`, so beat must be running). Uploads stuck in `pending` for 10 minutes after starting, or in `processing` for 2 minutes after confirming (e.g. no worker running), are marked `failed` (`timed_out`) on the next status check and their original is deleted; the hourly job does the same after 1 hour, for uploads nobody asks about any more. An R2 lifecycle rule on the `uploads/` prefix removes abandoned originals after a day. Media uploads can't be deleted from the Django admin, since that would leave their R2 files behind.
  * **Retries & Idempotency:** The task retries R2 network errors up to 3 times with backoff, then marks the upload `failed`. Confirming twice queues one task. If the broker is unreachable when queueing, the upload goes back to `pending`; the frontend's status poll sees that and confirms again. A task delivered twice never deletes the banner the other delivery made ready.
  * **Image Handling:** Malformed EXIF is reported as `invalid_image`. 16-bit grayscale images are converted to 8-bit with their real tones. CMYK images with an ICC profile are converted to sRGB through it and saved with an sRGB profile; RGB profiles are kept, and profiles that don't describe RGB output are dropped.
  * **Media Base URL:** `NEXT_PUBLIC_MEDIA_BASE_URL` may include a path (e.g. `https://cdn.example.com/media`); the Next.js image allowlist becomes `<path>/banners/**`.

---

## Step 11: Create Post, Media Upload & Categories
* **Endpoints:**
  * Categories: `GET /api/posts/categories`
  * Create post: `POST /api/posts/` with `{ "title", "caption", "category_slug", "clan_slug", "audience", "image_upload_id", "is_spoiler", "include_in_gallery", "provenance", "source_url", "spoiler_threshold", "poll_options", "poll_duration" }` (optional `Idempotency-Key` header). `provenance` is one of `original` (default), `repost`, `ai_assisted`, `ai_generated`; `source_url` defaults to `""`. `image_upload_id` is the id of a `ready` upload from Step 16. `clan_slug` (default `null`, the public feed) posts to the caller's own clan; `audience` is `public` (default) or `clan` (members-only, needs `clan_slug`). For a post in a spoiler vault send `vault_id` and `unlock_unit` instead (Step 29).
* **Status Codes:**
  * Categories: `200 OK` (returns `list[PostCategoryOut]`, including `is_gallery_eligible`: whether posts in this category may opt into the Apex Art Gallery, and `is_war_eligible`: whether its posts may enter a clan war, Step 34)
  * Create post: `201 Created` (returns `PostOut` with `public_id` `uuid.uuid4`, `clan` (`{ slug, name, tag, crest_url } | null`), `audience`, `include_in_gallery`, `provenance`, `source_url`, `poll_options`, `created_at`; an idempotent replay returns the same fields), `400` (invalid/inactive category; `clan_required`: `audience: "clan"` without a clan; `clan_only_not_in_gallery`: members-only with `include_in_gallery=true`; `invalid_image_upload`: the `image_upload_id` is unknown, someone else's, a banner, not `ready`, or already used), `401`, `403` (missing/invalid CSRF, `onboarding_required`, or `apex_banned` "You can't enter posts into The Apex right now." for `include_in_gallery=true` while a strike bans the author, see Step 15; `not_a_member` or `clan_suspended` for `clan_slug`), `404` (`clan_not_found`), `409` (a request with the same `Idempotency-Key` is still in progress), `422` (empty title, >2000 char caption, missing `spoiler_threshold` when `is_spoiler=true`, invalid poll options, or `include_in_gallery=true` without an image or in a category with `is_gallery_eligible=false`; `gallery_repost` "Reposts can't enter the Apex Gallery." for `include_in_gallery=true` on a `repost`; `gallery_ai_category` for `include_in_gallery=true` on AI work outside an `is_ai_category` category; `validation_error` for an unknown `provenance`; `source_url_required` "Reposts need a link to the original." for a `repost` without `source_url`; `invalid_source_url` for a `source_url` that is longer than 500 characters, not a well-formed `http`/`https` URL, contains credentials (`user@host`), or points at our own `FRONTEND_URL` or `R2_PUBLIC_BASE_URL` host or a subdomain of either)
* **Where it lives:**
  * **Backend:** `backend/apps/posts/` (`models.py` defines `PostCategory`, `Post`, `PollOption`; `apex_status.py` holds the `provenance_apex_q` predicate; `admin.py` registers `PostCategory` & `Post` in Unfold; `selectors.py` caches active categories; `services.py` runs `create_post` inside `transaction.atomic()` and `create_post_once` handles `Idempotency-Key`), `backend/apps/media/` (`services.claim_post_upload`)
  * **Frontend:** `frontend/src/features/create-post/api/create-post-api.ts` (`fetchPostCategories`, `createPost`), `frontend/src/features/create-post/model/post-submission.ts` (idempotency key per image, when a post can be sent), `frontend/src/features/create-post/model/apex-gallery.ts` (`canEnterApexGallery`, `needsAiCategory`: in other categories AI work gets a sentence instead of the switch), `frontend/src/features/create-post/components/PostImageAttachment.tsx` (preview, progress, errors), `frontend/src/features/create-post/components/ApexGallerySwitch.tsx` ("Enter the Apex Gallery" opt-in switch), `frontend/src/features/create-post/components/PostTargetPicker.tsx` with `hooks/use-post-target.ts` and `model/clan-target.ts` ("Post to" and the members-only switch; `/create-post?clan=<slug>` preselects your clan, and a clan you have left is never silently swapped for the public feed), `frontend/src/features/create-post/containers/CreatePostContainer.tsx`
* **How it works & Security (Interview-Grade):**
  * **Admin-Configured Categories & Valkey Cache:** `PostCategory` rows are managed in Django Admin (Unfold) with `is_active` and `order`, and served via `GET /api/posts/categories`. Results are cached in Valkey (`posts:active_categories`, 5 min TTL); saving or deleting a category in Admin immediately deletes the cache key so changes appear without waiting for expiry.
  * **Images Only Come From Uploads:** `image_upload_id` is the only way to give a post an image, so every post image has been through the scanners of Step 16. `image_url`, `thumbnail_url` and `blur_data_url` in the request are **ignored** (they are output fields only), and the old `POST /api/media/post-image` endpoint is gone (`404`).
  * **One Upload, One Post:** With `image_upload_id`, `media.services.claim_post_upload` locks the `MediaUpload` row (`SELECT ... FOR UPDATE`), checks owner, kind, `ready` and unused, and sets `claimed_at`. The post's image, thumbnail and blur are copied from the upload, never from the client, and the gallery opt-in is checked against that image. `Post.image_upload` (one-to-one, `SET NULL`) links the two, and `moderation.services.attach_upload_signals` moves the upload's scan signals onto the post in the same transaction. If anything fails, the claim rolls back and the upload can be used again. `claimed_at` stays set when the post is deleted, so an upload is never reused and the purge never deletes images that Hall of Fame snapshots still show. Migration `posts/0015` sets `claimed_at` on uploads that posts or Hall of Fame snapshots already used by URL, so the purge never deletes them.
  * **Asking How It Was Made:** With an image attached, the composer shows "How was this made?" (`components/ProvenancePicker.tsx`, rules in `model/provenance.ts`). It starts as **Original**, or **AI-generated** if the upload has `ai_metadata_detected`; once the user picks something, nothing changes it for them. **Repost** asks for the source link (checked as http/https before sending) and hides the gallery switch. A text post always sends `original`.
  * **AI Tags on an "Original":** If the upload has `ai_metadata` (Step 16) and the post says `provenance="original"`, the post is created normally (`201`) and stays in the feed, but `hold_post(post, "ai_metadata_conflict")` keeps it out of The Apex and a `provenance_conflict` signal (MEDIUM) joins the upload's `ai_metadata` signal in the admin queue. Dismissing them releases the post, which is how a wrongly flagged artist is cleared. Any other provenance is not held. The API response doesn't show the hold.
  * **ACID Atomicity & Idempotency:** `create_post` wraps `Post.objects.create` and `PollOption.objects.bulk_create` inside `transaction.atomic()` so a post and its poll options never partially save. Clients send a per-submit `Idempotency-Key` header. `create_post_once` stores the created post id under `posts:idem:<user_id>:<key>` (24 h TTL) and holds a 30 s lock (`posts:idem:<user_id>:<key>:lock`, `cache.add`) while creating, so a retry returns the same post and a concurrent duplicate gets `409` instead of creating a second post. The composer keeps the same key and `image_upload_id` when a post is retried, and uses a new key once the image changes. On `invalid_image_upload` (used, or deleted after 24 hours) it removes the image, keeps the text, and asks for the image again.
  * **Provenance (how the work was made):** Every post declares `provenance`; it is separate from the category (fan art the poster drew is `original`). Reposts need `source_url`; for the other provenances it is an optional credit or reference link. The URL is checked with Django's `URLValidator` (http/https only) plus a parsed-host comparison against our own hosts, so a "source" can't point back at SenkaiHub or our R2 bucket. Hosts are NFKC-normalized before the comparison, so lookalikes a browser resolves to our host (e.g. a fullwidth `ｓenkaihub.com`) are rejected too. Provenance and `source_url` can't be changed after creation in v1 (`PATCH` ignores them, and they are read-only in the Post admin). `PostCategory.is_ai_category` (set in the admin, returned with every category) marks categories where AI work may compete. `provenance_apex_q(prefix="")` encodes the Apex rule: `original` is eligible in any category, `ai_assisted`/`ai_generated` only in `is_ai_category` categories, `repost` never. Every Apex ranking query applies it (see Step 14), and the gallery opt-in enforces the same rule; reposts stay in the normal feed.
  * **Posting to a Clan:** `Post.clan` links to the real clan (`SET NULL`), so its name is always current. Only current members can post there. A members-only post never enters the Apex Gallery; the services refuse it and a database constraint (`ck_post_gallery_is_public`) backs them up. Clan and audience can't be changed after posting. **Images are not protected:** anyone who has a direct image link can open it, and the composer says so.
  * **Validation & Edge Cases:** `title` is required (trimmed, 1–120 chars) and `public_id` is generated via `uuid.uuid4`. At least one of `caption` (<= 2000 chars), `image_upload_id`, or `poll_options` must be non-empty. Polls require 2–4 unique non-empty options (<= 80 chars each) and a duration in `{"1 day", "3 days", "7 days"}`. When `is_spoiler=true`, `spoiler_threshold` is required (<= 60 chars); otherwise it is cleared to `""`.


---

## Step 12: Feed, Soul Shards, Polls & Comments
* **Endpoints:**
  * Feed: `GET /api/posts/?cursor=<ts|id>&category_slug=<slug>&clan=<slug>&author_username=<username>&limit=10` (`limit` 1–30)
  * Post detail: `GET /api/posts/{public_id}`. A clan member who is behind in the post's spoiler vault gets `403` `vault_locked` (Step 29). Feeds never contain vault posts.
  * Toggle Soul Shard: `POST /api/posts/{public_id}/shard` -> `{ "sharded": bool, "likes_count": int }`
  * Vote on poll: `POST /api/posts/{public_id}/vote` with `{ "option_id": <int> }`
  * Toggle bookmark: `POST /api/posts/{public_id}/bookmark` -> `{ "bookmarked": bool }`
  * Saved posts: `GET /api/posts/saved?cursor=` (session, onboarding required) -> `{ "items": FeedPostOut[], "next_cursor" }`, 10 per page, the latest saved first. Only ever the caller's own. It filters with `_visibility_q`, and also leaves out posts held or excluded from The Apex; they come back if released. `400` `invalid_cursor`. Shown by `features/settings/containers/SavedPostsContainer.tsx`
  * List comments (cursor-paginated): `GET /api/posts/{public_id}/comments?cursor=<token>&limit=20` (`limit` 1–50)
  * Add comment / WhatsApp-style reply: `POST /api/posts/{public_id}/comments` (optional `Idempotency-Key: <uuid>` header) with `{ "content": "<1..1000 chars>", "reply_to_id": <int|null> }`
  * Edit comment: `PATCH /api/posts/comments/{comment_id}` with `{ "content": "<1..1000 chars>" }`
  * Soft-delete comment (tombstone): `DELETE /api/posts/comments/{comment_id}` -> `204 No Content`
  * Toggle comment Soul Shard: `POST /api/posts/comments/{comment_id}/shard` -> `{ "sharded": bool, "likes_count": int }`
  * Record post view (24h deduplicated): `POST /api/posts/{public_id}/view` -> `204 No Content`
  * Edit post (author-only): `PATCH /api/posts/{public_id}` with `{ "title"?: str, "caption"?: str, "is_spoiler"?: bool, "include_in_gallery"?: bool }`
  * Delete post (author-only): `DELETE /api/posts/{public_id}` -> `204 No Content`
* **Status Codes:**
  * Feed: `200 OK` (`{ items, next_cursor }`; each `FeedPostOut` includes `clan` (`{ slug, name, tag, crest_url } | null`), `audience`, `include_in_gallery`, `is_apex_gallery`, `is_boosted`, `apex_champion` (`{ count, best_rank, latest_period_type, latest_period_key } | null`), `category.is_gallery_eligible`, `provenance` and `source_url`), `400` (invalid cursor), `404` (`clan_not_found` for `clan`)
  * Post detail: `200 OK` (`PostDetailOut`, including `clan`, `audience`, `include_in_gallery`, `is_apex_gallery`, `is_boosted` (always `false`), `apex_champion`, `provenance` and `source_url`), `404` (not found, or not visible to the viewer: see Who Sees a Post)
  * All write endpoints below (shard, vote, bookmark, comment create/edit/delete, comment shard, edit/delete post): `403` (`onboarding_required`, see Step 3) for signed-in users who haven't finished onboarding. `GET` endpoints and the view endpoint are unaffected.
  * Shard / bookmark: `200 OK`, `401`, `404` (missing post, or a post/comment on a private account the viewer can't see)
  * Vote: `200 OK`, `401`, `404` (hidden post or option not on this post), `409` (poll closed: `created_at` + `poll_duration` has passed)
  * Comments: `200 OK` list (`400` invalid cursor), `201 Created` add, `401`, `403` edit after the 15-minute edit window, `404` (hidden post, missing parent on this post, or edit/delete of a comment you don't own or that is already deleted), `409` (reply to a deleted comment), `422` (empty or >1000 chars), `429` (>10 comments per 60 s, or the same text on the same post within 60 s)
  * Edit / delete post: `200 OK` / `204`, `400` (`clan_only_not_in_gallery`), `401`, `403` (`apex_banned`: a banned author sent `include_in_gallery=true` for a post that isn't in the gallery yet; posts already in it can still be edited), `404` (missing or not the author), `422` (invalid title/caption, or `include_in_gallery=true` on a post without an image or in a non-gallery-eligible category; `gallery_repost` for `include_in_gallery=true` on a repost; `gallery_ai_category` for AI work outside an AI category; `include_in_gallery=false` is always allowed)
  * View: `204`, `404` (hidden post), `429` (>60 view calls per minute per user or client IP)
* **Where it lives:**
  * **Backend:** `backend/apps/posts/` (`models.py` adds `SoulShard`, `PollVote`, `PostBookmark`, `PostComment`, `CommentSoulShard`; `selectors.py` handles cursor pagination, zero-N+1 queries, private-account filtering, and overlays live Valkey shard state; `services.py` holds all writes; `shard_store.py` owns the Valkey key layout; `tasks.py` flushes Valkey to PostgreSQL; `api.py` exposes the endpoints)
  * **Frontend:** `frontend/src/features/feed/api/feed-api.ts`, `frontend/src/features/feed/hooks/useInfiniteFeed.ts` (the home feed, or one clan's with a slug; deduplicates posts by `id` across page 1 and appended pages), `frontend/src/features/feed/components/FeedPostCard.tsx` (shows the `"Discovered in The Apex"` label when `isBoosted`), `frontend/src/features/feed/components/PostClanLabel.tsx` (`[TAG] Name` and the "Members only" lock), `frontend/src/features/feed/components/PostBadges.tsx` (the badge row both screens share: `ApexGalleryBadge`, `ApexChampionBadge`, Verified OC, "Repost · Source" with `rel="nofollow noopener ugc"`, and "AI"), `frontend/src/features/post-detail/containers/PostDetailContainer.tsx` (same badge row; both screens open the report dialog, see Step 17, and the proof dialog, see Step 19), `frontend/src/features/hall-of-fame/components/ApexGalleryBadge.tsx`, `frontend/src/features/hall-of-fame/components/ApexChampionBadge.tsx`, `frontend/src/features/comments/`
* **How it works & Security (Interview-Grade):**
  * **Cursor Pagination & Zero N+1:** `list_feed_posts` paginates by `(created_at, id)` instead of `OFFSET` so deep scrolling stays fast and new posts never shift pages. It uses `select_related("author", "category")` + `prefetch_related("poll_options")`, batch-queries `SoulShard`, `PostBookmark`, and `PollVote` for the viewer in 3 flat `IN` queries, and batch-queries `HallOfFameEntry` once per page via `champion_summaries_for_posts` for `apex_champion`.
  * **Apex Gallery Badge & Discovery Boost:** Each `FeedPostOut` sets `is_apex_gallery = include_in_gallery and category.is_gallery_eligible` (zero extra queries). On the **unfiltered first page only** (`cursor`, `category_slug`, `clan`, and `author_username` all `None`), `list_feed_posts` reads the top `APEX_BOOST_POOL_SIZE` (20) ids from Valkey `apex:gallery:all:trending`, drops ids already on the page, posts authored by the viewer, and posts the viewer has already sharded (checking live Valkey shard state and DB `SoulShard`), then loads the highest-ranked remaining candidate that passes `_visibility_q(viewer)`, `apex_allowed_q()`, `provenance_apex_q()`, and gallery eligibility in at most 2 extra queries and inserts it at `min(APEX_BOOST_SLOT_INDEX, len(items))` (`3`, 4th card) with `is_boosted: true`. `next_cursor` is still computed from the last organic item only; any Valkey outage or empty pool silently skips the boost without breaking the feed. Because the boosted post is not removed from later organic pages, it may appear again organically on a later page — the frontend deduplicates by `public_id` in `useInfiniteFeed`.
  * **Who Sees a Post:** `selectors._visibility_q(viewer)` is the only copy of the rule, and every read and interaction filters with it: feeds, detail, comments, shards, bookmarks, votes, views, reports, the gallery and notifications. Authors see their own posts. Public posts are for everyone, except a private account's. Members-only posts are for the clan's **current** members, so access ends the moment someone leaves or is kicked. Everybody else gets `404`. A members-only post that was taken out of its clan is visible to its author alone.
  * **Clan on a Post:** `clan` is `null` for the public feed and for clans that are suspended or disbanded. The post itself stays visible as before.
  * **Private Account Visibility:** Posts from `author.is_private=True` are filtered out for anonymous users and non-followers on every read and interaction, including comment shards (returning `404` instead of `403` to avoid leaking existence).
  * **Soul Shards: Valkey Write-Behind:** Shard toggles never lock PostgreSQL rows. Each post/comment has a Valkey set `shards:post:<id>:users` / `shards:comment:<id>:users` holding the ids of users who sharded it plus a `seeded` sentinel member (the sentinel keeps the set alive when the last user unshards, so it is never re-seeded from a not-yet-flushed DB). The first toggle seeds the set from PostgreSQL; the toggle uses `SREM`'s return value to flip membership and returns `SCARD - 1`. The id is added to `shards:dirty_posts` / `shards:dirty_comments`. Feed, post detail, and comment lists overlay the live set (count + viewer flag, one pipelined round trip per page) for any seeded id, so responses never lag behind toggles. Without Valkey (tests), toggles fall back to `get_or_create` + `F()` updates in `transaction.atomic()`.
  * **Flush to PostgreSQL (Celery beat):** `flush-soul-shards` (posts, every 10 s), `flush-comment-soul-shards` (every 10 s), and `flush-post-views` (every 30 s) are defined in `CELERY_BEAT_SCHEDULE` alongside `purge-discarded-banners`. Each run drains up to 1000 dirty ids in batches of 100. Each id syncs in its own transaction (`SoulShard`/`CommentSoulShard` rows + `likes_count`/`like_count`), so one bad id can't drop the batch: ids whose post/comment was deleted have their set removed, shards from deleted users are skipped, and any id that fails is re-queued after the run.
  * **Shard Event Log (`shards:log:<post_id>`):** On the Valkey path, every post shard toggle is appended to a per-post stream with `XADD shards:log:<post_id> MAXLEN ~ 5000 * user <id> ip <hash> op add|remove`, then `EXPIRE` 30 days (2,592,000 s), so it is capped and short-lived. The endpoint passes `hash_ip(<client IP>)` (the same proxy-aware IP rule as the view endpoint); the raw IP is never stored. A logging error is logged and ignored and never changes the toggle response. The sync (no Valkey) path skips the log. `selectors.shard_events(post_id, since)` reads it for anomaly checks on Hall of Fame finalists (#65). A shared IP hash is evidence only: carrier-grade NAT puts many real users behind one IP.
  * **Apex Eligibility Switch (`Post.apex_status`):** `eligible` (default) / `held` / `excluded`, plus `apex_status_reason` and `apex_status_changed_at`. Admin and integrity only: it isn't exposed in any API response, and held or excluded posts stay in the feed and on their detail page. It changes only through `apps/posts/services.py` (`hold_post`: eligible → held; `release_post`: held → eligible, never un-excludes; `exclude_post`: any → excluded; each locks the row, and a post deleted meanwhile is a no-op) or the matching Post admin actions, which record `admin <username>` as the reason. Post admin edits save only the fields the form changed, so an open edit form can't undo a concurrent status change (or counter flush). `apex_allowed_q(prefix="")` in `apps/posts/apex_status.py` is what the Gallery, feed boost, and Hall of Fame queries filter on. When a post becomes held or excluded, `services._remove_from_gallery_sets` also removes it (`ZREM`, after commit) from `apex:gallery:{all|slug}:{trending|top}`, so it leaves the Gallery before the next rebuild; a missing or failing Valkey is logged and ignored. It also bumps `apex:gallery:ver`, because removing a post shifts the offsets behind cached first-page cursors. A released post returns at the next rebuild.
  * **Trust-Gated Apex Shards (`SoulShard.counts_for_apex`, `Post.apex_shards_count`):** Anyone can shard a post and every shard raises `likes_count`. A shard counts for The Apex only if the sharder isn't the author and their `trust_level` is at least `APEX_MIN_SHARDER_TRUST_LEVEL` (env var, default `1`; see Step 15). `apex_status.shard_counts_for_apex` decides this once, when the shard row is written (by `flush_soul_shards_task`, or by the synchronous fallback in `toggle_soul_shard`), and the answer is stored on the row. Later trust changes don't alter it: un-sharding and sharding again is judged anew. Doing both within one 10-second flush leaves the row, and so its answer, as it was. `apex_shards_count` is the number of the post's rows with `counts_for_apex=True` and isn't exposed in any API response. Shards given before the gate existed were grandfathered in (migration `0014`), unless they were the author's own. Trust levels refresh nightly, so an account that reaches level 1 starts to count after the next 03:00 UTC run.
  * **Post Views:** `record_post_view` dedups per viewer for 24 h (`view:<post_id>:u:<user_id>` or `view:<post_id>:ip:<hash_ip(ip)>`, `SET NX EX 86400`), increments `views:post:<id>:delta`, and marks `views:dirty_posts`. The client IP comes from Ninja's `get_ident`: `X-Forwarded-For` is read only `NINJA_NUM_PROXIES` hops deep (env `TRUSTED_PROXY_COUNT`; 0 by default, 1 in production behind Dokploy), so clients cannot pick their own IP. The endpoint is throttled to 60/min per user or IP.
  * **Keyed IP Hashing:** Anonymous viewers are keyed by `common.ip_hash.hash_ip(ip)`: the first 32 hex characters of `HMAC-SHA256(IP_HASH_SECRET, ip)` (an empty IP is hashed as `"anon"`). A plain SHA-256 of an IPv4 address can be reversed by hashing all ~4.3 billion addresses; an HMAC can't be without the server secret. `IP_HASH_SECRET` is an optional env var; when unset it is derived from `DJANGO_SECRET_KEY` (`sha256("ip-hash:<SECRET_KEY>")`). Changing it (or the secret key it is derived from) resets IP-based view dedup. The same helper hashes the IP in the shard event log.
  * **Comment Cache:** A page of comments is the same for every viewer, so it is cached for 15 s under `post_comments:<post_id>:v<ver>:<cursor>:<limit>` without any viewer-specific fields. `is_sharded` and live like counts are overlaid per request. Every comment write, edit, delete, or shard bumps `post_comments_ver:<post_id>`, which invalidates all cached pages of that post.
  * **Polls:** `PollVote` has `UniqueConstraint(post, user)`. `vote_poll` locks the viewer's existing vote (`select_for_update()`), switches it, and moves `votes_count` with `F()` updates. A concurrent first vote that loses the insert race is caught (`IntegrityError` inside a savepoint) and treated as a switch instead of a `500`. Votes are rejected with `409` once `created_at + poll_duration` has passed.
  * **Comments:** `add_comment` enforces a 10-per-60 s rate limit (`comment_rl:<user_id>`) and, after the reply parent is validated, a 60 s duplicate-text block (`comment_dup:<user_id>:<post_id>:<sha256>`). `comments_count` and `reply_count` use `F()` updates in the same transaction. Deletes are tombstones (content cleared, `is_deleted=True`). Admin "Soft-delete selected comments" goes through the same counter and cache-version updates; there is no restore action because tombstoning wipes the content.


## Step 13: Feature Flags
- **Endpoint:** `GET /api/flags/`
- **Auth:** Public (no auth required)
- **Response (`200 OK`):**
  ```json
  {
    "flags": {
      "clans": true,
      "clans.wars": false,
      "feed": true
    }
  }
  ```
- **Caching:** Stored in Valkey under key `flags:all` (TTL `300` seconds). Automatically invalidated on `FeatureFlag` save/delete or Django Admin bulk actions.
- **Hierarchy:** If a parent flag (e.g. `clans`) is disabled, all child flags (`clans.*`) evaluate to `false`.
- **Defaults:** `python manage.py seed_flags` creates every missing flag and leaves existing ones alone. All start **on**, except `clans.chat`, `clans.vaults`, `clans.wars` and `notifications.push`, which start **off**. Before turning on `notifications.push`, see "Running push" in Step 25. Before turning on `clans.wars`, see "Running it" in Step 33. The `flags.0002` migration also turns those three off where an earlier seed created them.
- **Missing flags count as on:** `is_feature_enabled` returns `true` for a key with no row, so run `seed_flags` on **every** environment after deploying.
- **On the server:** a route behind `@require_feature(key)` answers `400` with code `FEATURE_DISABLED` while the flag is off.


## Step 14: The Apex — Hall of Fame & Art Gallery

**Frontend:** `frontend/src/features/hall-of-fame/` has the data layer for every endpoint in this step. Both tabs of `/apex` use it.
- `containers/ApexContainer.tsx` owns the category and lane, calls the hooks, and keeps the open tab in the URL (`?tab=gallery|hall-of-fame`). `components/ArtGallerySection.tsx` is presentational: `GalleryFilters` (lane and category toggle groups), the Category of the Week card, the grid, and the loading, empty and error states. `components/PinterestArtCard.tsx` renders one feed `PostItem`, blurs spoiler posts, and shards through the feed's `usePostActions`.
- `containers/HallOfFameContainer.tsx` keeps the Hall of Fame view in the URL: `?tab=hall-of-fame&period=weekly|monthly|yearly&key=<period_key>&scope=<slug>` (`model/hof-view.ts`, the format champion badges link to). `key` is left out for the latest closed period and `scope` for all categories; malformed values fall back to those. `components/HallOfFameSection.tsx` shows the podium (`HofPodium`, ranks 1–3), the other ranks (`HofRankList`) and separate loading, error, unfinished-period and empty states. An empty period may still be in review, so the text doesn't claim there was no winner, and a button opens the newest earlier period from `/periods`. Entries with `post: null` are drawn from the snapshot, without links or a shard button. If `snapshot.is_spoiler` is set their image is blurred like a live spoiler, with a Reveal button because there is no post page to open.
- `api/apex-api.ts`: `fetchApexGallery`, `fetchHallOfFame`, `fetchHofPeriods` and `fetchGalleryCategories` (`GET /api/posts/categories`, gallery-eligible ones only). They use the typed `apiClient` and throw `ApiRequestError` with the API's `code` and `message`. `api/apex-mappers.ts` turns the generated snake_case types into `model/apex-types.ts`; posts go through the feed's `mapApiPostToPostItem`, so shard and bookmark actions work on them.
- `hooks/`: `useApexGallery` (infinite scroll through `sentinelRef`, duplicates dropped), `useHallOfFame`, `useHofPeriods` and `useGalleryCategories`. They use React Query with one key per category/lane or period/scope, so a late response for an earlier selection is never shown. After a shard on a gallery card, a feed card, the post page or a profile, `useRecordApexShard` writes the server's count into every cached gallery and Hall of Fame page, so neither shows the old state. Nothing is requested for the gallery while the Hall of Fame tab is open.

### Hall of Fame
- **Overview:** At each UTC period boundary (`weekly`, `monthly`, `yearly`), SenkaiHub snapshots the top 10 qualifying posts into `HallOfFameEntry` rows — one set overall (`scope="all"`) and one set per active, gallery-eligible `PostCategory` (`scope=<slug>`). They stay **provisional** for `APEX_HOF_REVIEW_HOURS` (default `24`) so admins can review them, then publish on their own. Two public endpoints read the published ones.
- **Endpoints** (public, read-only, no auth or CSRF; `apps/posts/api.py` → `apps/posts/apex_selectors.py`):
  - **`GET /api/posts/apex/hall-of-fame`** (`get_hall_of_fame`): one closed period's winners.
    - `period_type` (`weekly` (default) | `monthly` | `yearly`), `period_key` (default: the latest closed period), `scope` (`all` (default) or any existing `PostCategory.slug`, including inactive ones, so old scopes stay readable).
    - `200 OK` (`HallOfFameOut`), published `entries` sorted by `rank`. An empty list is not an error: for the first 24 hours after a period closes, the default request returns no entries (or only manually curated ones), because the new winners are still in review. A missing rank means that entry is held, or was revoked after publishing:
      ```json
      {
        "period_type": "weekly", "period_key": "2026-W50", "scope": "all",
        "entries": [{
          "rank": 1, "score": 41.0, "shards": 11, "comments": 4,
          "post": { "...": "FeedPostOut, or null" },
          "snapshot": { "post_public_id": "...", "title": "...", "thumbnail_url": "...", "image_url": "...", "blur_data_url": "...", "is_spoiler": false, "category_slug": "...", "category_name": "...", "author_username": "...", "author_display_name": "...", "author_avatar_url": "..." },
          "post_removed": false, "private_creator": false,
          "clan": { "slug": "...", "name": "...", "tag": "...", "crest_url": "..." },
          "awarded_at": "2026-12-14T00:15:03Z"
        }]
      }
      ```
    - Errors: `422` `validation_error` (unknown `period_type`), `422` `invalid_period_key` "Invalid period key." (bad format or wrong type), `404` `period_not_closed` "Period not closed yet.", `404` `unknown_scope` "Unknown scope."
  - **`GET /api/posts/apex/hall-of-fame/periods`** (`list_hof_periods`): periods that have published winners, newest first, for the archive picker. A period in review isn't listed.
    - `period_type`, `scope` (as above), `cursor` (the previous page's last `period_key`), `limit` (default `20`, clamped to `1..52`).
    - `200 OK`: `{ "items": [{ "period_key": "2026-W50", "entry_count": 10 }], "next_cursor": "2026-W31" | null }`. Errors: `422` `validation_error`, `404` `unknown_scope`, `400` `invalid_cursor`.
  - **Deletion and privacy** (checked on every request, never cached, so they apply at once):
    - Post deleted: `post: null`, `post_removed: true`, snapshot intact.
    - Author now private: `post: null`, `private_creator: true`, and the snapshot's `author_username` and `author_avatar_url` are `""` and `author_display_name` is `"Private creator"`. This also covers deleted posts, through `HallOfFameEntry.author`.
    - Spoilers: `snapshot.is_spoiler` is the post's current flag while the post exists (also for a private author). Deleting a post, by any route, first writes its final flag into its entries' snapshots (`keep_spoiler_of_deleted_post`, a `pre_delete` signal) and clears their cache. A snapshot with neither a post nor a flag returns `true`, so an unknown image is blurred.
  - **Clan credit:** `clan` is the clan the author was in when the entry was made, or `null`; it needn't be the one they posted to. Its name and tag are kept on the entry, so the credit stays when the author leaves or the clan disbands (`slug` is `null` then). It is `null` for a private creator and while the clan is suspended. Renaming a clan for breaking the rules (Step 27) renames it here too. Rows cached before the field existed simply have no clan.
  - **Caching:** Raw entry rows live under `apex:hof:{type}:{key}:{scope}` and the first page of periods under `apex:hof:periods:{type}:{scope}`, both with no TTL and cleared by `invalidate_hof_cache`. Each value is stored with the `apex:hof:ver` read before its query and ignored once that version changes, so a slow request can't bring back rows a write has just replaced. Empty results are not cached. A cache hit costs 3 queries (posts with viewer state, poll options, champion badges), or 4 if a winning post was deleted. A cache outage falls back to Postgres.
- **Periods & Keys (UTC):**
  - `weekly`: `YYYY-WNN` (ISO week, Monday `00:00 UTC` to next Monday `00:00 UTC`)
  - `monthly`: `YYYY-MM` (1st of month `00:00 UTC` to 1st of next month `00:00 UTC`)
  - `yearly`: `YYYY` (Jan 1 `00:00 UTC` to next Jan 1 `00:00 UTC`)
  - Half-open interval `[start, end)` from `apps.posts.periods.period_bounds()`.
- **Scoring & Tie-Breaks:**
  - `S_period`: distinct `SoulShard.user_id` on the post with `created_at ∈ [start, end)` and `counts_for_apex=True` (not the author, and trust level 1 or higher when the shard was given; see Step 12).
  - `C_period`: `PostComment` rows on the post with `created_at ∈ [start, end)`, `is_deleted=False`, and `author_id != post.author_id`.
  - `score = 3 * S_period + 2 * C_period` (views are not used).
  - Tie-breaks in order: higher `S_period`, earlier `post.created_at`, lower `post.id`.
- **Eligibility Gates:**
  - `S_period >= APEX_HOF_MIN_UNIQUE_SHARDERS` (default `5`).
  - Author passes `eligible_author_q(now)` (`date_joined <= now - APEX_MIN_ACCOUNT_AGE_DAYS`, `shards_earned >= APEX_MIN_SHARDS_EARNED`, `is_private=False`, `is_active=True`).
  - `apex_status="eligible"` (`apex_allowed_q()`) and a provenance that may compete (`provenance_apex_q()`: AI work only in `is_ai_category` categories, reposts never). Both are checked when a period is computed, and `apex_status` again before an entry is published. Published entries don't change.
  - Post's category has `is_active=True`. `scope="all"` includes non-gallery categories and public clan posts. Members-only posts (`audience="clan"`) never count, and an admin can't add one by hand (`post_not_public`); category scopes include only active, gallery-eligible categories.
  - Quiet periods write fewer than 10 rows (or 0) without lowering thresholds.
- **Celery Beat Schedule (`CELERY_BEAT_SCHEDULE` in `config/settings/base.py`):**
  - `apex-hof-weekly`: `apps.posts.tasks.compute_hall_of_fame_task("weekly")` — Mondays `00:15 UTC`
  - `apex-hof-monthly`: `apps.posts.tasks.compute_hall_of_fame_task("monthly")` — 1st of month `00:20 UTC`
  - `apex-hof-yearly`: `apps.posts.tasks.compute_hall_of_fame_task("yearly")` — Jan 1 `00:30 UTC`
  - `apex-hof-publish`: `apps.posts.tasks.publish_provisional_hof_task` — hourly at `:35`
  - `apex-hof-finalist-checks`: `apps.moderation.tasks.check_hof_finalists_task` — hourly at `:50`, and after every compute
- **Review Window (`apps/posts/apex_hof_review.py`):**
  - `HallOfFameEntry.status`: `provisional` (admins only), `published` (with `published_at`) or `revoked` (with `revoked_reason`). Champion badges and both endpoints read only `published`.
  - `publish_provisional_hof()` handles each scope in its own transaction, so one that fails is retried next hour without stopping the rest. It publishes provisional entries older than `APEX_HOF_REVIEW_HOURS` whose post is `eligible`. Entries whose post is `excluded` or deleted are revoked at once. If the author is banned from The Apex or deactivated, the entry is revoked when its window ends, so a strike undone before then costs nothing. Entries whose post is `held` stay provisional until an admin decides. Periods that are still open are skipped. Entries computed before their period closed (`allow_open`) are never published: they are rebuilt first and get a full review window.
  - `revoke_hof_entry(entry, by=, reason=)` marks the entry revoked, moves later provisional entries up, and gives the freed rank at the bottom to the next candidate from `rank_hall_of_fame`, if there is one. The newcomer starts its own review window. A scope's revoked posts are never placed there again, except by manual curation. The exception is an entry the review revoked over its author's ban or deactivation: once that is lifted, a recompute with `force` can place the post again, in ranks that aren't published yet.
  - Published entries never move: revoking one that has published entries below it leaves its rank empty. Manual entries keep their rank and are stepped over.
  - Compute, publish, revoke and manual curation take the same per-scope lock.
- **Automatic Checks of Finalists (`apps/moderation/finalist_checks.py`):**
  - `check_hof_finalists_task` looks for provisional entries of closed periods, so entries that replaced a revoked one are checked too, within the hour. A post is checked once per period, however many scopes it is in. Publishing never waits for a check, and a check that fails holds nothing.
  - **Shard anomalies (`shard_anomalies.py`, `check_shard_anomalies_task(period_type, period_key)`)** read the period's counted shards (`counts_for_apex=True`). Times and IP hashes come from the shard log (Step 12). Shards older than its 30 days only have `SoulShard.created_at`, and no IP check. If the log can't be read, the finalist waits for the next hourly run; only in the last 3 hours of its review is it checked without the log.
    - `spike`: at least `ANOMALY_SPIKE_MIN_SHARDS` (`10`) shards, and `ANOMALY_SPIKE_SHARE` (`0.5`) of them inside 60 minutes.
    - `ip_cluster`: at least `ANOMALY_IP_CLUSTER_MIN` (`3`) sharders behind one IP hash. The hash itself is not stored in the evidence.
    - `young_accounts`: `ANOMALY_YOUNG_SHARE` (`0.5`) of the sharders were onboarded less than `ANOMALY_YOUNG_ACCOUNT_DAYS` (`30`) before the period ended. If that share of the whole site is as new (`usual_for_site`), as in the first weeks after launch, it is recorded but doesn't count towards a hold.
    - `ring`: at least `ANOMALY_RING_MIN` (`3`) sharders who got shards from the author and gave the author `ANOMALY_RING_SHARE` (`0.5`) of all their own, and at least `ANOMALY_RING_MIN_GIVEN` (`3`) shards in total, in the last `ANOMALY_RING_DAYS` (`30`) of the period.
    - Everything found goes into one MEDIUM `shard_anomaly` signal per post and period (`dedupe_key="anomaly:<period_key>"`). Two or more checks also hold the post (`holds: true` in the details). A re-run never adds to or reopens a signal, and checks an admin already dismissed on a post don't hold it again in another period.
  - **Reverse image search (`saucenao.py`, `check_reverse_image_task(post_id)`)** sends the post's public image URL to SauceNAO (`GET https://saucenao.com/search.php`), only for finalists whose author is public. Results at or above `SAUCENAO_MIN_SIMILARITY` (`85`) are compared with the author's **verified** artist links (Step 18):
    - Only the author's own accounts, or repost sites next to one of them: nothing is recorded.
    - Someone else's account (Pixiv member, X handle, or the `source` link of a repost site): HIGH `reverse_image_match` signal, and the post is held.
    - Someone else's account and the author's too, or only a repost site that names no known account: MEDIUM signal, no hold.
    - `author_has_verified_links: false` in the details means the author has no verified link, so the match may be their own account.
    - A post is searched once, whatever scopes and periods it is in, and remembered for 30 days. There is one signal per post, so a later search never reopens a dismissed one.
    - Budget: `SAUCENAO_DAILY_LIMIT` (`90`) searches per 24 hours, counted in Valkey, and used up early if SauceNAO reports none left. The best ranks of all periods go first. One Valkey key (`integrity:saucenao:slot`) keeps searches of every run `SAUCENAO_MIN_INTERVAL_SECONDS` (`8`) apart. A `429` or a taken slot is retried after 1, 2 and 4 minutes and doesn't count against the budget. Other errors are logged and tried again after 6 hours.
    - `SAUCENAO_API_KEY` is empty by default, which turns the search off. The key is part of the request URL, so `httpx` request logging is off and errors are logged by type only.
- **Idempotency & `force`:**
  - Computing an open period (`end > now`) raises `ValueError` unless `allow_open=True`.
  - Per scope (inside `transaction.atomic()` with `select_for_update()`), running with `force=False` skips scopes that already have rows, unless the period has closed since they were computed; then they are rebuilt as with `force=True`.
  - Running with `force=True` rebuilds only the provisional rows below the last published rank. Published and `is_manual=True` rows keep their exact ranks, and posts in kept or revoked rows are skipped. A fully published scope writes `0` rows.
- **Management Command:**
  - `python manage.py compute_hall_of_fame --period-type {weekly,monthly,yearly} [--period-key <key>] [--force] [--allow-open]`
  - Defaults `--period-key` to `latest_closed_period_key(period_type, now)` and prints rows written per scope.
- **Cache Invalidation (post-commit):**
  - `invalidate_hof_cache(period_type, period_key, scopes, author_ids)` writes a new `apex:hof:ver`, then deletes `apex:hof:{type}:{key}:{scope}`, `apex:hof:periods:{type}:{scope}`, and `profile:{username}` for every affected author after commit (logging errors safely without crashing).
- **Admin Override (`HallOfFameEntryAdmin`):**
  - **Permissions:** Standard Django model permissions (`posts.*_halloffameentry`); staff without `change_halloffameentry` receive `403` on the recompute view.
  - **Manual curation:** Admins can add/edit `period_type`, `period_key`, `scope`, `rank`, and `post` (validated against period key format, `"all"` or existing category slug, rank `1..10`, and both slot/post uniqueness constraints as form errors). Saving publishes the entry immediately and sets `is_manual=True`, `curated_by`, `author`, `snapshot`, `shards`, `comments`, and `score`, and invalidates affected caches on commit. Deleting entries (`delete_model` / `delete_queryset`) also invalidates affected caches on commit.
  - **Recompute action & view:** Changelist action *"Recompute selected periods"* and custom view `/admin/posts/halloffameentry/hall-of-fame/recompute/` (with optional `allow_open`) run `compute_hall_of_fame(..., force=True)`, which keeps published, manual and revoked entries (see `force` above).
  - **Revoke action:** Changelist action *"Revoke selected entries"* needs a reason and `change_halloffameentry`. Revoked entries are read-only. Deleting one also deletes the record that keeps its post out, so a later recompute could place it again.

### Art Gallery (Ranking, API & Category of the Week)
- **Overview:** The Art Gallery maintains two ranking lanes (`trending` and `top`) as Valkey sorted sets (ZSETs), rebuilt periodically from PostgreSQL by Celery Beat, and serves them via `GET /api/posts/apex/gallery` with a Postgres fallback and weekly spotlight. Valkey is treated as a rebuildable cache.
- **Public Read Endpoint:** `GET /api/posts/apex/gallery` (public, no auth or CSRF required; `apps/posts/api.py` → `apps/posts/apex_selectors.py`).
  - **Query Parameters:**
    - `category` (`str`, default `"all"`): `"all"` or the `slug` of an active, gallery-eligible `PostCategory`. Unknown, inactive, or non-eligible slugs return `404` (`"Unknown gallery category."`).
    - `lane` (`"trending" | "top"`, default `"trending"`): invalid values return `422`.
    - `cursor` (`str | null`, default `null`): opaque urlsafe-base64 of `o:<offset>`. Malformed values return `400` (`"Invalid cursor."`).
    - `limit` (`int`, default `20`): clamped to `1..30`.
  - **Response `200` (`ApexGalleryOut`):**
    ```json
    {
      "spotlight": {
        "week_key": "2026-W25",
        "category": { "id": 1, "name": "Fan Art", "slug": "fan-art", "is_gallery_eligible": true },
        "headline": ""
      },
      "items": [ /* FeedPostOut[] with per-viewer is_sharded, is_bookmarked, user_vote_option_id */ ],
      "next_cursor": "bzoyMA=="
    }
    ```
    (`spotlight` is `null` when no active, gallery-eligible spotlight exists for the current ISO week; `next_cursor` is `null` on the final page.)
  - **Serving & Fallback (`apps.posts.apex_selectors.list_gallery`):**
    - **Valkey path** (client available and `apex:gallery:meta:built:{lane}` exists): reads `ZREVRANGE apex:gallery:{category}:{lane} offset offset+limit` (`limit + 1` members to detect `next_cursor`). A missing ZSET key means the category is empty.
    - **Postgres fallback** (Valkey client is `None`, raises, or `meta:built:{lane}` is missing): queries `gallery_candidates(lane, ...)` capped at `500` (ordered by `-created_at` for `trending`, `-apex_shards_count` for `top`), scores in Python with `score_trending` / `score_top`, and slices by offset. When a Valkey client is present without a built marker, enqueues `refresh_apex_gallery_scores_task.delay(lane)` guarded by `cache.add("apex:gallery:rebuild_lock:{lane}", 1, 60)`.
    - **Post loading & privacy:** Loads posts with `author__is_private=False, author__is_active=True, include_in_gallery=True, category__is_active=True, category__is_gallery_eligible=True, image_url != "", apex_status="eligible"` (`apex_allowed_q()`) and an allowed provenance (`provenance_apex_q()`), and preserves ranked order; invalid/private/deleted/held posts are dropped immediately while `next_cursor` advances by the raw offset.
    - **First-page cache & viewer overlay:** When `cursor is None`, caches the viewer-independent page payload under `apex:gallery:page1:{category}:{lane}:{limit}:v{ver}` for `APEX_GALLERY_PAGE_CACHE_TTL` (`60` s), where `ver = cache.get("apex:gallery:ver", 1)` (bumped by `PostCategoryAdmin`, `ApexSpotlightAdmin`, and holding or excluding a post). On warm cache hits, cached post IDs are rechecked against the live visibility/eligibility predicate before overlaying per-viewer state (`_viewer_state` + live Valkey post shards). All cache reads/writes are guarded so a Valkey outage degrades cleanly to Postgres.
- **Category of the Week (Spotlight):**
  - **Model:** `ApexSpotlight(week_key, category, headline, is_auto)` keyed by ISO UTC week (`period_key_for("weekly", now)`).
  - **Auto-pick (`apps.posts.apex_services.pick_apex_spotlight`):** If a row already exists for `week_key` (manual or auto), returns it unchanged. Otherwise picks the active, gallery-eligible `PostCategory` with the most posts where `include_in_gallery=True`, `image_url != ""`, and `created_at ∈ [now - 7d, now)`, breaking ties by lower `order` then `name`. Returns `None` without creating a row if every count is `0`. Uses `get_or_create` with `IntegrityError` handling so concurrent admin saves win.
  - **Celery Beat:** `apex-spotlight` → `apps.posts.tasks.pick_apex_spotlight_task` every Monday at `00:05 UTC`.
  - **Caching & Invalidation (`apps.posts.apex_selectors.get_current_spotlight`):** Cached under `apex:spotlight:{week_key}:v{ver}` (`ver` from `apex:spotlight:ver`) for `300` s (including a sentinel for `None`), attached to every gallery page. `ApexSpotlightAdmin`, `PostCategoryAdmin`, and `pick_apex_spotlight` advance `apex:spotlight:ver` on commit so in-flight readers cannot restore stale values.
- **Eligibility Gates (`apps.posts.apex_services.gallery_candidates`):**
  - `include_in_gallery=True`
  - `apex_status="eligible"` (`apex_allowed_q()`)
  - Provenance may compete (`provenance_apex_q()`): `original` in any category, `ai_assisted`/`ai_generated` only in `is_ai_category` categories, `repost` never. Both are also enforced at opt-in (`422` `gallery_repost`, `gallery_ai_category`).
  - `category.is_gallery_eligible=True` and `category.is_active=True`
  - `image_url != ""`
  - Author passes `eligible_author_q(now)` (`date_joined <= now - APEX_MIN_ACCOUNT_AGE_DAYS`, `shards_earned >= APEX_MIN_SHARDS_EARNED`, `is_private=False`, `is_active=True`)
  - `trending` lane only: `created_at >= now - APEX_TRENDING_WINDOW_DAYS` (default `14` days); `top` includes all ages.
- **Scoring Formulas (self-engagement excluded):**
  - `S = post.apex_shards_count`, `C` = count of `PostComment` rows with `is_deleted=False` and `author_id != post.author_id`, `V = post.views_count`, `h = max(0, (now - post.created_at) / 3600s)`.
  - `score_trending`: `(3*S + 2*C + 0.1*min(V, 50*S + 500)) / (h + 2) ** 1.5`
  - `score_top`: `S * 1_000_000 + 2*C`
- **Valkey Keys & Refresh Cadence (`CELERY_BEAT_SCHEDULE` in `config/settings/base.py`):**
  - `apex:gallery:{category_slug}:{lane}`: one ZSET per active, gallery-eligible category (members = post IDs as strings).
  - `apex:gallery:all:{lane}`: union ZSET across all eligible categories.
  - `apex:gallery:meta:built:{lane}`: ISO UTC timestamp string of the last successful rebuild (no expiry; disjoint `meta:` namespace so a category slug like `built` cannot collide).
  - `apex:gallery:meta:lock:{lane}`: per-lane rebuild mutex (`SET NX EX 240`, released via token-checked Lua delete) so overlapping refreshes cannot overwrite newer state or collide on `:tmp` keys.
  - `apex:gallery:rebuild_lock:{lane}`: `60` s stampede lock (`cache.add`) guarding fallback-triggered rebuilds.
  - `apex:gallery:page1:{category}:{lane}:{limit}:v{ver}`: `60` s viewer-independent first-page cache.
  - `apex:spotlight:{week_key}:v{ver}`: `300` s versioned Category of the Week cache (generation key `apex:spotlight:ver`, including `None` sentinel).
  - `apex-gallery-trending`: `apps.posts.tasks.refresh_apex_gallery_scores_task("trending")` — every `300` s (5 min).
  - `apex-gallery-top`: `apps.posts.tasks.refresh_apex_gallery_scores_task("top")` — every `1800` s (30 min).
  - `apex-spotlight`: `apps.posts.tasks.pick_apex_spotlight_task` — Mondays `00:05 UTC`.
- **Atomic Rebuild-and-Rename (`apps.posts.apex_services.rebuild_gallery_sets`):**
  - Returns `0` gracefully if Valkey is unavailable (`shard_store.get_client() is None`), if another rebuild already holds `apex:gallery:meta:lock:{lane}`, or if the pipeline raises (error logged; lock released in `finally`).
  - In a single Valkey pipeline across `all` and every active, gallery-eligible category: non-empty sets run `DEL key:tmp` → chunked `ZADD key:tmp` (chunks of 1000) → `RENAME key:tmp key`; empty categories run `DEL key:tmp key` so removed candidates never linger (the `meta:built` marker distinguishes an empty category from an unbuilt cache); finally `SET apex:gallery:meta:built:{lane} <iso now>`. After publishing, it removes any post that was held or excluded while it ran, so the rename can't bring one back.
- **Apex Champion Badge (`ApexChampionOut`):**
  - Derived directly from published `HallOfFameEntry` rows (no separate boolean flag to keep in sync): `{ "count": int, "best_rank": int, "latest_period_type": "weekly"|"monthly"|"yearly", "latest_period_key": str } | null`, where `latest_*` is the entry with the newest `awarded_at`.
  - Batched in one query per page via `champion_summaries_for_posts(post_ids)` and `champion_summaries_for_users(user_ids)` (`apps/posts/apex_champions.py`, re-exported from `apps/posts/apex_selectors.py`; empty input returns `{}` with zero queries).
  - Wired into `FeedPostOut` (`list_feed_posts`, `get_post_detail`, `list_gallery`) and `ProfileOut` (`public_profile`, cached 300 s and invalidated by `invalidate_hof_cache`). Entries whose post was deleted (`post=None`) still count toward the author's profile badge via `author_id`.
  - Rendered on the frontend by the pure presentational `ApexChampionBadge` (`frontend/src/features/hall-of-fame/components/ApexChampionBadge.tsx`) on `FeedPostCard`, `PostDetailContainer`, and `ProfileHeaderCard`, linking to `/apex?tab=hall-of-fame&period=<latest_period_type>&key=<latest_period_key>`.


## Step 15: Integrity — Signals & Trust Levels
- **Overview:** Foundation for content integrity (#37). Detectors only record evidence as `IntegritySignal` rows; admins confirm or dismiss them. Every account has a `trust_level` (0–3) that later rules check as `trust_level >= N`. Neither is exposed in any API response; `is_verified_artist` is public on profiles (Step 7).
- **Integrity Signals (`backend/apps/moderation/`):**
  - `IntegritySignal`: `kind` (`duplicate_image`, `ai_metadata`, `provenance_conflict`, `nsfw`, `report`, `reverse_image_match`, `shard_anomaly`, and `strike_limit`, which is about a user and has no post), `severity` (`low`/`medium`/`high`), `status` (`open`/`confirmed`/`dismissed`), optional `post`, `upload` and `subject_user` (all `SET_NULL`, so deleting a post keeps its evidence), `details` JSON, `dedupe_key`, `created_by` (null = system), `resolved_by`/`resolved_at`/`resolution_note`.
  - `services.record_signal(...)`: with a `dedupe_key` it is idempotent per `(kind, post, dedupe_key)` and per `(kind, upload, dedupe_key)` (partial unique constraints; a racing insert is caught and merged) and merges `details` into the existing row. When both a post and an upload are given, an existing post row wins; otherwise an upload-only row is reused and gets the post attached.
  - `services.attach_upload_signals(upload, post)`: moves an upload's signals onto the post created from it. If the post already has a signal with the same `(kind, dedupe_key)`, the upload's row is still attached as a separate row with its key moved to `details["dedupe_key"]`, so no evidence is dropped.
  - `services.resolve_signal(signal, by=, confirmed=, note=)`: open → confirmed/dismissed, then sends the Django signal `apps.moderation.signals.integrity_signal_resolved` once (kwarg `integrity_signal`) in the same transaction. A receiver that raises rolls the resolution back (the signal stays open and can be retried). Resolving twice raises `signal_already_resolved` (409); a deleted signal raises `not_found` (404). Django's `send()` reserves the `signal` kwarg, hence `integrity_signal`.
  - Selectors: `open_signals_for_post(post)`, `open_signal_counts()` (open signals per kind).
  - Admin: Unfold "Moderation → Integrity signals". Everything is read-only except `resolution_note`, which saves through `services.update_resolution_note` (that column only, so a stale form can't reopen a resolved signal); filters on kind/severity/status; search by post `public_id` or subject username; "Confirm" / "Dismiss" actions call `decide_signal`. Dismissing the last open signal also releases a post that reports or a detector (AI tags, finalist checks) were holding, unless one of them was confirmed. No add or delete.
  - Admin integrity queue: `/admin/moderation/queue/` ("Moderation → Integrity queue"; `queue_admin.py`, `selectors.review_queue`, `queue_services.decide_post`). Lists posts with open signals or a pending Verified OC proof (Step 19), highest severity first, then the longest wait, 25 per page, with filters on kind (including `proof`), severity and `apex_status`. Posts with only a proof come last. Staff with `moderation.view_integritysignal` can look; decisions need `moderation.change_integritysignal`. Each decision runs in one transaction with an optional note: **Dismiss** resolves every open signal as dismissed and calls `release_post`; **Confirm** resolves them as confirmed and calls `exclude_post`; **Confirm + strike** does what Confirm does and gives the author one strike for the chosen reason (preselected from the evidence, never `undisclosed_ai` for a post that isn't declared `original`; needs `moderation.add_strike`); **Hold** calls `hold_post` and leaves them open. If evidence arrived or changed after the page loaded (the form carries an `evidence_token` per signal, covering its kind, severity and details), the decision is refused and the admin is asked to review the post again. A second report for the same reason counts as changed evidence. Report signals link to their reports for staff with `moderation.view_report`.
- **Strikes & Apex Ban (`backend/apps/moderation/strike_services.py`):**
  - `Strike`: `user`, `reason` (`stolen_art`, `undisclosed_ai`, `nsfw`, `other`), `signal` (unique, so a signal leads to one strike at most), `issued_by`, `created_at`, `expires_at`, `revoked_at`, `revoked_by`. Active means not revoked and not expired (`Strike.objects.active()`).
  - `issue_strike(user, reason, *, by, signal=None)` locks the user row. For `stolen_art` and `undisclosed_ai` it sets `User.apex_banned_until` to `APEX_BAN_DAYS` from now, unless the current ban already ends later. When the user has `STRIKE_REVIEW_THRESHOLD` or more active strikes it records a HIGH `strike_limit` signal, if none is open. Nobody is suspended automatically. The user's trust level is recomputed at once; expired strikes are picked up by the nightly task.
  - `revoke_strike(strike, by)` undoes a mistake: the ban is recomputed from the strikes that still stand, and so is trust. Deleting a strike in the admin does the same.
  - While banned, an author's posts stay in the feed but leave The Apex: `eligible_author_q` / `is_author_apex_eligible` (ranking), live checks on every gallery read and on the feed boost, the review of provisional Hall of Fame entries, and `403` `apex_banned` on opting in (Steps 11 and 12). Hall of Fame entries that are already published stay until an admin revokes them. The ban isn't exposed in any API response.
  - **Double clicks:** the strike goes through `decide_post`, which locks the post and needs open signals the admin has seen. A second click finds none (`already_reviewed`, 409).
  - Admin: "Moderation → Strikes" adds a strike by hand or revokes one; strikes can't be edited. The signals list has a "Confirm + strike author" action, which gives one strike per post and needs all of that post's open signals selected. It skips posts whose only evidence is AI use they didn't hide. The queue shows each author's active strikes and links to users who reached the limit.
  - **Deleted accounts:** Active strikes, an Apex ban and a lock outlive the account as a `KeptRecord` that names nobody, and apply again if the person returns (Step 40).
  - **Env vars:** `STRIKE_DURATION_DAYS` (default `90`), `STRIKE_REVIEW_THRESHOLD` (`3`), `APEX_BAN_DAYS` (`30`).
- **Trust Levels (`backend/apps/users/trust.py`):**
  - `compute_trust_level(...)` is pure. TL0: not onboarded, onboarded fewer than `TRUST_TL1_MIN_DAYS` ago, or no activity (activity = posts + non-deleted comments). TL1 otherwise. TL2: onboarded at least `TRUST_TL2_MIN_DAYS` ago, activity ≥ `TRUST_TL2_MIN_ACTIVITY`, and `reports_rejected <= max(TRUST_TL2_MAX_REJECTED_REPORTS, reports_upheld)`. TL3: `is_verified_artist` and at least TL1. Active strikes are subtracted (floor 0).
  - User fields: `trust_level`, `trust_level_updated_at` (when it last changed), `is_verified_artist` (set by approving an artist link, Step 18), `reports_upheld`, `reports_rejected` (written when a report's signal is resolved, see Step 17).
  - **Env vars** (`config/settings/base.py`): `TRUST_TL1_MIN_DAYS` (default `7`), `TRUST_TL2_MIN_DAYS` (`30`), `TRUST_TL2_MIN_ACTIVITY` (`10`), `TRUST_TL2_MAX_REJECTED_REPORTS` (`3`).
  - **Nightly task:** `recompute-trust-levels` → `apps.users.tasks.recompute_trust_levels_task`, daily `03:00 UTC` in `CELERY_BEAT_SCHEDULE`. It annotates activity in SQL, walks users in primary-key batches of 1000 (one `SELECT ... FOR UPDATE` + at most one `bulk_update` per batch, each batch in its own transaction so an admin's verification change can't be overwritten by a level computed from the old value) and writes only users whose level changed.
  - Admin: the User page shows an "Integrity" section with `trust_level` read-only and `is_verified_artist` editable (saving a change recomputes that user and clears their cached profile), plus a "Recompute trust level" action. User admin edits save only the fields the form changed, so they never restore a stale `trust_level`.

---

## Step 16: Upload a Post Image (R2 presigned + processing)
* **Endpoints** (session + CSRF):
  * Start: `POST /api/media/post-uploads` with `{ "content_type": "image/jpeg" | "image/png" | "image/webp", "size": <bytes> }`
  * Confirm: `POST /api/media/post-uploads/{upload_id}/confirm`
  * Status: `GET /api/media/post-uploads/{upload_id}`
* **Status Codes:**
  * Start and confirm: `403` (`onboarding_required`, see Step 3). So does status.
  * Start: `201 Created` (returns `{ id, upload_url, headers, expires_in }`), `400` (`unsupported_type`, `file_too_large`), `401`, `429` (`too_many_uploads`)
  * Confirm: `202 Accepted` (returns `PostUploadStatusOut`), `401`, `404` (not your upload, or a banner upload)
  * Status: `200 OK` with `PostUploadStatusOut`, `401`, `404`:
    ```json
    { "id": "<uuid>", "status": "ready",
      "image_url": "<R2_PUBLIC_BASE_URL>/posts/<user_id>/<hex>.webp",
      "thumbnail_url": "<R2_PUBLIC_BASE_URL>/posts/<user_id>/<hex>_thumb.webp",
      "blur_data_url": "data:image/webp;base64,...",
      "ai_metadata_detected": false,
      "error_code": null, "error_message": null }
    ```
    `status` is `pending` | `processing` | `ready` | `failed` | `discarded`. The three image values are `null` until `ready`; `ai_metadata_detected` is final once `ready`: `true` means the original carries an AI generator's tags, so the client should ask the user to declare AI. `error_code` and `error_message` are set when `failed`. Codes: `invalid_image`, `image_too_large`, `file_too_large`, `upload_missing`, `timed_out`, `processing_error`, `nsfw_rejected` ("This image isn't allowed on SenkaiHub."), `scan_unavailable` ("We couldn't check this image. Try again.").
* **Where it lives:** `backend/apps/media/` (`services.py` `start_post_upload` / `confirm_upload` / `process_post_upload`, `scanners/__init__.py`, `scanners/nsfw.py`, `scanners/ai_metadata.py`, `scanners/phash.py`, `duplicates.py`, `images.py` `encode_post`, `tasks.py` `process_post_upload_task`). `POST /api/posts/` takes the upload's id as `image_upload_id` (Step 11).
  * **Frontend:** `frontend/src/features/media/` (`api/media-api.ts` `startPostUpload`, `uploadToR2`, `confirmPostUpload`, `fetchPostUploadStatus`; `model/image-file.ts` type and size checks; `model/post-upload-state.ts` state machine and polling delay; `hooks/use-post-image-upload.ts`), used by `CreatePostContainer` (Step 11). The upload starts as soon as an image is chosen and sends the original file unchanged. Status is polled after 1 s, slowing to every 5 s. Choosing another image cancels the current upload. Post stays disabled until the upload is `ready`; a failed one shows `error_message` and must be retried, replaced or removed. If only the status check failed, retrying repeats the check instead of uploading again. `ai_metadata_detected` is kept in the `ready` state: the composer (Step 11) then preselects **AI-generated** and says why.
* **How it works & Security (Interview-Grade):**
  * **The Original Goes to R2:** The browser PUTs the untouched file straight to `uploads/posts/<user_id>/<hex>` with a 5-minute presigned URL signed for that exact type and size. Scanners need the original because AI-generator metadata is lost once an image is re-encoded.
  * **Limits:** `MEDIA_POST_MAX_BYTES` (10 MB) and `POST_UPLOADS_PER_HOUR` (30). The quota is counted under a lock on the user's row, so parallel requests can't overrun it, and separately from banners.
  * **Scanner Hook:** `POST_UPLOAD_SCANNERS` in `apps/media/scanners/__init__.py` is a list of `(upload, data, image) -> None` callables, filled at startup by `MediaConfig.ready()`. The task runs each one on the original bytes before encoding. Raising `UploadRejected(code, message)` marks the upload `failed` with that code and message, and no WebP is written. Raising `ScannerUnavailable` retries the task like an R2 error, then fails the upload with `scan_unavailable`; a scanner that must not be skipped uses it. Any other exception is logged and only that scanner is skipped. A retried task runs the scanners again, so what they record must be idempotent.
  * **NSFW Scan (fails closed):** `apps/media/scanners/nsfw.py` sends the image as it will be published, at most 512 px and as a JPEG data URL, to OpenAI's `POST /v1/moderations` (`omni-moderation-latest`, 10 s timeout). An image more than twice as long as it is wide (and over 1024 px) is sent as overlapping tiles, one request each (about 14 for an 800×16000 strip), because shrinking it whole would hide its content; one flagged tile rejects it. If a category in `MEDIA_NSFW_REJECT_CATEGORIES` (`sexual`, `sexual/minors`) is flagged, it records one `nsfw` signal (HIGH, with all category scores, on the upload and its owner) and rejects the upload with `nsfw_rejected`, even if saving the signal fails. Timeouts, any non-2xx answer (including a bad key) and answers it can't read all raise `ScannerUnavailable`, so an image is never published unscanned. OpenAI scores images for `sexual` but not for `sexual/minors` (text only, always 0), so `sexual` is what catches explicit images of anyone. The scan runs only when `MEDIA_NSFW_SCAN_ENABLED` is true: on by default in production, off locally and in tests. Clan crests and banners go through the same scan (Step 23). Profile banners, avatars and Verified OC proofs (Step 19) aren't scanned.
  * **AI-Metadata Scan (never rejects):** `apps/media/scanners/ai_metadata.py` always runs, after the NSFW scan. It looks for Stable Diffusion WebUI `parameters`, ComfyUI `prompt`/`workflow`, NovelAI `Software` or `Comment`, EXIF `UserComment`/`ImageDescription` with both `Steps:` and `Sampler:`, and the IPTC source types `trainedAlgorithmicMedia` and `compositeWithTrainedAlgorithmicMedia` (`assisted: true`). A C2PA manifest alone is not a sign of AI: cameras and Photoshop write them too. What it finds goes into `MediaUpload.ai_metadata` as `{ generator, evidence, assisted }` and one `ai_metadata` signal (MEDIUM). `evidence` names the tags but never copies the prompt. Files whose metadata was stripped are not caught. Step 11 says what happens to the post.
  * **Copy Detection (never rejects):** `scanners/phash.py` stores a 64-bit difference hash of the image and of its mirror in `MediaUpload.phash` / `phash_mirror`. Empty paper around a drawing is cropped off first, or every small sketch on a white page would look alike. Near-blank images and plain gradients get none, because they would match each other. Once a post uses the upload, `check_duplicate_image_task` (queued after the post commits) compares the hash with every other person's posts. A distance of at most `INTEGRITY_PHASH_MAX_DISTANCE` (`8` of 64 bits) finds copies that were resized, recompressed, mirrored or cropped by about 3%. The closest 5 matches each record a HIGH `duplicate_image` signal on **both** posts (`dedupe_key="dup:<the other upload's id>"`), because the first uploader isn't always the artist. Nothing is held, and a pair an admin dismissed is not reopened. Postgres counts the bits in SQL (`selectors.find_similar_post_uploads`); SQLite in tests falls back to Python. A finished check sets `MediaUpload.duplicates_checked_at`; the task retries database errors, and the hourly `check_missed_duplicates_task` checks posts older than 10 minutes that don't have it, for example after a broker outage. `python manage.py backfill_post_phashes [--batch-size 100]` hashes existing posts, can be run again safely, and records no signals. Run it once after deploying.
  * **Env vars:** `OPENAI_API_KEY` (required in production: without it every post upload fails with `scan_unavailable`), `MEDIA_NSFW_SCAN_ENABLED`.
  * **Processing:** Same decoder guards as banners (JPEG/PNG/WebP only, 48 MP cap, decompression bombs refused, EXIF orientation applied). Writes a WebP at most 1600 px wide (quality 85), a thumbnail at most 480 px wide (quality 80), and a 16 px inline blur placeholder. Images too tall for WebP (over 16383 px) are scaled down to fit. Transparency is kept, color profiles are handled as for banners, and EXIF and XMP are stripped. The original is then deleted.
  * **Retries, Timeouts & Idempotency:** Same rules as banners: R2 errors are retried up to 3 times with backoff, then the upload fails with `processing_error` (scanner outages the same way, with `scan_unavailable`); confirming twice queues one task; an unreachable broker puts the upload back to `pending`; uploads stuck in `pending` for 10 minutes or `processing` for 2 minutes fail with `timed_out` on the next status check, or in the hourly job once they are 1 hour old. The result keys are saved on the row before anything is written, and the files are only deleted once the upload has failed, so one delivery of a task can't delete what another is publishing. If a delete fails, the hourly `purge_discarded_banners_task` retries it.
  * **Cleanup of Unused Uploads:** The hourly `purge_discarded_banners_task` (the name is older than post uploads) marks `ready` post uploads that no post claimed within 24 hours as `discarded` and deletes their image and thumbnail. If an R2 delete fails, the row keeps its keys (`source_key` for the original, `result_key`, `thumb_key`) and the next run retries. An empty `source_key` means the original is gone.

---

## Step 17: Report a Post
* **Endpoint:** `POST /api/moderation/reports` (session + CSRF, onboarding required) with `{ "post_id": "<public_id>", "reason", "source_url"?, "note"? }`. `reason` is one of `stolen_art`, `undisclosed_ai`, `nsfw`, `politics_religion`, `harassment`, `spam`, `other`. `source_url` (link to the original) is required for `stolen_art` and optional otherwise. `note` is at most 500 characters.
* **Status Codes:**
  * `201 Created`: `{ "id": 123 }`
  * `400`: `own_post`, `source_url_required`, `invalid_source_url` (not a public `http`/`https` URL, over 500 characters, contains credentials, or on our own hosts), `note_too_long`
  * `401`, `403` (missing/invalid CSRF, or `onboarding_required`), `404` `not_found` (also for private posts the reporter can't see), `409` `already_reported` (same reporter, post and reason), `422` `validation_error` (unknown `reason`), `429` `too_many_reports`
* **Where it lives:** `backend/apps/moderation/` (`models.py` `Report`, `api.py`, `report_services.py` `report_post`, `receivers.py` `credit_reporters`), `backend/common/external_url.py` (link check shared with post sources, Step 11).
  * **Frontend:** `frontend/src/features/report/` (`api/report-api.ts` `createReport`, `model/report-post.ts` zod schema, reason labels and the message for each error code, `hooks/use-report-post.ts`, `containers/ReportPostDialogContainer.tsx`, `components/ReportPostDialog.tsx`, `components/ReportPostForm.tsx`). Opened by "Report post" in the menu of `FeedPostCard` and of the post page (`features/post-detail/containers/PostMoreMenuContainer.tsx`). It is hidden on your own posts and when signed out. The link field shows only for `stolen_art`; for other reasons the dialog sends `source_url: ""`. A sent report closes the dialog and shows a toast (`components/ui/toast.tsx`, mounted in the root layout).
* **How it works & Security (Interview-Grade):**
  * **Reports Are Evidence:** Each report joins one `IntegritySignal` of kind `report` per post and reason (`dedupe_key="report:<reason>"`, HIGH for `nsfw` and `stolen_art`, MEDIUM otherwise). Its `details` hold the `reason`, the number of `reports` and their `weight`. A report never removes a post from the feed.
  * **Trust-Weighted Hold:** Each reporter weighs `TRUST_REPORT_WEIGHTS[trust_level]` (`0`, `0.5`, `1`, `1` for levels 0 to 3). When everyone with an open report on the post adds up to `INTEGRITY_REPORT_HOLD_WEIGHT` (env var, default `2.0`), the post is held from The Apex with reason `reports` until an admin decides. So two level-2 or four level-1 users are enough, and any number of new accounts isn't. A person counts once per post, however many reasons they report. Someone whose earlier report on the post was dismissed, or was overruled by an admin releasing the post ("Release to Apex"), no longer counts toward a hold on it; their new reports still reach admins.
  * **After a Decision:** A new report never joins a signal an admin already decided. It opens a new one (`report:<reason>:2`, then `:3`), so admins see it, and only undecided reports count toward a hold. Dismissing a signal from its own admin page (`queue_services.decide_signal`) also releases a post held for `reports`, once no report signal is open or was confirmed since the hold. A detector signal that holds a post by itself (a HIGH `reverse_image_match`, a `shard_anomaly` with `holds`, a `provenance_conflict`) counts the same way, whichever is dismissed first.
  * **Reporter Accuracy:** When a report signal is resolved, in the queue or on its own, a receiver of `integrity_signal_resolved` adds 1 to `reports_upheld` (confirmed) or `reports_rejected` (dismissed) for each of its reporters, with `F()` in the resolving transaction. A signal resolves only once, so each report counts once. The nightly trust task reads both counters (Step 15).
  * **Concurrency:** `report_post` locks the post row, as `decide_post` does, so simultaneous reports can't miss each other's weight or land on a signal while it is being decided. Decisions then lock all affected reporters in id order, like the nightly trust job.
  * **Rate Limit:** 20 accepted reports per user per 24 hours (`REPORTS_PER_DAY`), about posts, people and comments together (Step 39), counted in Valkey under `moderation:reports:<user_id>` (24 h TTL). If Valkey is unavailable, the user's `Report` and `MemberReport` rows from the last 24 hours are counted instead.
  * **Admin:** "Moderation → Reports" lists reports read-only with their links and notes. Staff who may delete posts or users can delete the reports that go with them, without `moderation.delete_report`.

---

## Step 18: Artist Links (Verified Artists)
* **What it is:** Users link their art profiles elsewhere and prove they own them with a code in that profile's bio. An admin checks the code and approves the link (#63). SenkaiHub never fetches the linked page.
* **Endpoints** (session + CSRF, onboarded users only):
  * List: `GET /api/users/me/artist-links`
  * Add: `POST /api/users/me/artist-links` with `{ "profile_url": "https://x.com/yourname" }`
  * Delete: `DELETE /api/users/me/artist-links/{link_id}`
* **Status Codes:** every endpoint can return `401`, or `403` (`onboarding_required`, see Step 3).
  * List: `200 OK` with an array of `ArtistLinkOut`, oldest first:
    ```json
    { "id": 7, "platform": "x", "handle": "yourname", "profile_url": "https://x.com/yourname",
      "verification_code": "senkai-k7m2p9qx", "status": "pending", "created_at": "2026-12-25T07:00:00Z" }
    ```
  * Add: `201 Created` with the new `ArtistLinkOut`, `400` (`invalid_profile_url`), `409` (`already_linked`, `too_many_links`, `handle_already_verified`)
  * Delete: `204 No Content`, `404` (missing, or another user's link)
* **Rules (`backend/apps/users/artist_link_services.py`):**
  * **Limit:** At most 5 links per user, rejected ones included. The count runs under a lock on the user's row, so parallel requests can't overrun it.
  * **Retry:** A rejected profile can be added again and gets a new code. A pending or verified one can't (`already_linked`).
  * **Losing verification:** Deleting the last verified link clears `User.is_verified_artist`, recomputes the trust level (Step 15) and drops the cached profile, all in one transaction.
  * **Admin review:** Unfold "Users & Media → Artist links" opens the pending list. The admin opens the profile link, looks for the code in the bio, and runs an action:
    * **Approve** (`approve_link`) works on pending links. It records who approved it and when, sets `User.is_verified_artist`, and recomputes the trust level straight away: TL3 if the user already meets the TL1 rules. If the handle is already verified for someone else, the approval is refused (`handle_already_verified`).
    * **Reject** (`reject_link`) works on pending links, and on verified ones to take an approval back.
    * Deleting a link in the admin follows the same rules as a user deleting it. Links can't be added or edited there.
  * **Private data:** Codes and unverified links are only returned by these endpoints, to their owner. `GET /api/users/{username}/profile` (Step 7) shows `is_verified_artist` and the `platform`, `handle` and `profile_url` of verified links. Private profiles stay hidden (`403`).
* **Frontend (`frontend/src/features/profile/`):** "Art profiles" is the second tab of the Edit Profile dialog: `api/artist-links-api.ts`, `model/artist-links.ts`, `hooks/use-artist-links.ts`, `containers/ArtProfilesContainer.tsx`, `components/ArtProfilesSection.tsx`. It adds and removes links, shows the code with a copy button while a link is pending, and shows each link's status. `ProfileHeaderCard` shows `VerifiedArtistBadge` only when `is_verified_artist` is true.
* **Model (`users.ArtistLink`):** `user`, `platform` (`pixiv` | `x` | `bluesky` | `other`), `profile_url`, `handle`, `verification_code`, `status` (`pending` | `verified` | `rejected`), `verified_by`, `verified_at`, `created_at`. A partial unique constraint on `(platform, handle)` where `status = verified` means one handle can only be verified for one user.
* **URL Parsing (`backend/apps/users/artist_links.py`):**
  * Only plain `http(s)` URLs: no credentials, port, IP address, `localhost`, or non-ASCII characters. The exact host picks the platform, so `x.com.evil.example` is `other`, not X.

  | Platform | Accepted | Stored `handle` |
  |---|---|---|
  | `x` | `x.com/<handle>` and `twitter.com/<handle>`, also with `www.` or `mobile.` | lowercase handle |
  | `pixiv` | `pixiv.net/users/<id>`, also with `www.` or a language prefix (`/en/`) | the number, without leading zeros |
  | `bluesky` | `bsky.app/profile/<handle>` | lowercase handle |
  | `other` | any other site | host without `www.` plus the path, case kept |

  * `profile_url` is rebuilt from the parsed parts, so different spellings of one account are stored the same way.
  * Other URLs on X, Pixiv and Bluesky domains are refused instead of stored as `other`, including Bluesky `did:` links. Otherwise one account could be verified twice under two handles. `other` URLs can't have a query string or fragment.

---

## Step 19: Verified OC Proof (private process images)
* **What it is:** The author of an `original` image post can send 1 to 3 work-in-progress images. If an admin approves them, the post shows a **Verified OC** badge (`is_verified_oc: true` on every feed, gallery and detail post). It is optional and never needed for The Apex.
* **Endpoints** (session + CSRF; writes need onboarding):
  * Upload each image, as in Step 16: `POST /api/media/proof-uploads` with `{ "content_type", "size" }`, PUT the file to `upload_url`, `POST /api/media/proof-uploads/{upload_id}/confirm`, then poll `GET /api/media/proof-uploads/{upload_id}`
  * Submit: `POST /api/posts/{public_id}/proof` with `{ "upload_ids": ["<uuid>"], "note": "" }` (note up to 300 characters)
  * Read: `GET /api/posts/{public_id}/proof`
* **Status Codes:**
  * Start: `201`, `400` (`unsupported_type`, `file_too_large` over 10 MB), `401`, `403` (`onboarding_required`), `429` (`too_many_uploads`, over 12 per hour), `503` (`proofs_unavailable`: no private bucket)
  * Confirm: `202`; status: `200`; both return `{ id, status, error_code, error_message }` and **never a URL**, or `401` / `404`
  * Submit: `201` with `{ "status": "pending", "created_at", "reviewed_at": null }`, `400` (`invalid_proof_upload`: not yours, not ready, not a proof, or already used), `401`, `403`, `404` (`not_found`: missing or someone else's post), `409` (`proof_pending`, `proof_approved`), `422` (`proof_not_allowed`: not `original` or no image; `proof_image_count`; `validation_error`)
  * Read: `200` with `{ "proof": null }` or `{ "proof": { "status": "pending" | "approved" | "rejected", "created_at", "reviewed_at" } }` for the newest proof, `401`, `404` for anyone but the author
* **Where it lives:** `backend/apps/posts/proof_services.py` (`submit_proof`, `latest_proof`, `review_proof`), `posts.OriginalProof`, `Post.is_verified_oc`, `backend/apps/media/` (`Kind.PROOF`, `start_proof_upload`, `process_proof_upload`, `storage.private_bucket`), `backend/apps/moderation/queue_admin.py`.
* **How it works & Security (Interview-Grade):**
  * **Private Storage:** Originals and results live only in `R2_PRIVATE_BUCKET`, a second bucket without public access, under `uploads/proofs/` and `proofs/<user_id>/`. If the setting is empty or names the public bucket, every private storage call raises and new proofs are refused; nothing falls back to the public bucket. Setup: create the bucket with no `r2.dev` or custom domain, give the API token read and write access to it, and add the same CORS rule as on the first bucket (`PUT` from the site's origin).
  * **Processing:** Same decoder guards, WebP conversion and metadata stripping as post images. Proofs skip the NSFW scan and copy detection, so they are never sent to another service or compared with other people's images. AI tags are read locally and shown to the admin.
  * **Review:** The integrity queue (Step 15) shows a pending proof with its own **Approve** / **Reject** form, for staff with `moderation.change_integritysignal`. Only they get image links: presigned GET URLs that expire after 5 minutes. Approving is refused for an excluded post. A review never resolves signals or changes the Apex status.
  * **One at a Time:** A partial unique constraint allows one pending proof per post. After a rejection the author can send another; after an approval they can't.
  * **Losing the Badge:** A hold keeps it. Exclusion (`exclude_post`) removes it for good. The author isn't told about an exclusion. With no approved proof they can still submit; with one, the API (`proof_approved`) and the dialog only say the proof was already reviewed, whether or not the post was excluded later.
  * **Deleting Files:** Rejecting a proof, or deleting its post or its author, deletes the files after the transaction commits. Failed deletes, including those of originals, are retried by the hourly purge while the upload's row exists. The daily task that erases accounts (Step 40) deletes the files before the rows. Only when an admin deletes an account directly is the delete tried once. Uploads never confirmed are deleted after 1 hour, and ready ones never submitted after 24 hours. As a backstop, add an R2 lifecycle rule to the private bucket that deletes `uploads/` after a day. Approved proofs are kept as evidence for disputes.
  * **Frontend:** `frontend/src/features/verified-oc/` (dialog, form, rules in `model/proof.ts`) and `features/media/hooks/use-proof-uploads.ts` (up to 3 uploads side by side, each with its own retry and remove). Authors open **Verify as OC** from the menu on a feed card or the post page. The dialog reads the proof first, so it shows the form, "being reviewed", or that the last one was rejected. Previews are local object URLs.
* **Env vars:** `R2_PRIVATE_BUCKET`.


---

## Step 20: Clans — Create, Browse and Edit
* **What it is:** A clan is a crew of up to `CLAN_MAX_MEMBERS` (50) people. Everyone belongs to at most one. Its page, member list and directory card are public.
* **Endpoints** (writes need session + CSRF + onboarding):
  * `POST /api/clans/` with `{ "name", "tag", "motto"?, "description"?, "focus"?, "join_policy"?, "role_titles"?, "crest_upload_id"?, "banner_upload_id"? }` (images: Step 23). The caller becomes the leader. Also behind the `clans.create` flag.
  * `GET /api/clans/?q=&focus=&sort=newest|members&cursor=&limit=20` (public, `limit` 1 to 50): the directory. `q` matches part of the name or the whole tag, ignoring case.
  * `GET /api/clans/me` (signed in): `{ "clan": ClanDetail | null, "pending_applications": [{ "clan": { slug, name, tag, crest_url }, "created_at" }] }`
  * `GET /api/clans/{slug}` (public)
  * `GET /api/clans/{slug}/members` (public): `[{ username, display_name, avatar_url, role, title, joined_at }]`, leader first, then by role, then by who joined first. `title` is the clan's own title for the role, or the default one.
  * `PATCH /api/clans/{slug}` (permission `edit_clan`): the create fields except `tag`, all optional. `null` for `crest_upload_id` or `banner_upload_id` removes that image. `role_titles` is replaced as a whole. The slug and tag never change.
* **Shapes:**
  * Card (directory): `{ slug, name, tag, crest_url, motto, focus, join_policy, banner_url, member_count, max_members, season_vp | null, season_rank | null }` (the clan's Victory Points and rank in the running war season, Step 36; `null` without a result, and while `clans.wars` is off)
  * Detail: the card plus `{ description, role_titles, created_at, leader: { username, display_name, avatar_url } | null, viewer: { role | null, permissions: string[], has_pending_application }, is_suspended, awards: [{ season, rank }] }`. `awards` are the clan's top three places in finished war seasons (Step 36), newest first. `leader` is `null` only after the leader's account was deleted.
  * `focus`: `art`, `cosplay`, `theory`, `watch_along`, `general`. `join_policy`: `open`, `approval` (default), `invite`. `role_titles`: up to 30 characters for each of `leader`, `co_leader`, `officer`, `member`.
* **Status Codes:**
  * `201` create; `200` everything else
  * `400`: `invalid_name` (3 to 40 characters, at least one letter or number; zero-width and other invisible characters are removed first, so they can't make a copy of a taken name), `invalid_tag` (2 to 5 letters or digits), `not_allowed` (blocked term), `invalid_image_upload` (Step 23), `invalid_cursor`, `FEATURE_DISABLED`
  * `401`; `403`: `onboarding_required`, `cannot_create_clan` (the account is too new; the message never mentions trust levels), `not_a_member`, `insufficient_role`, `clan_suspended`
  * `404` `clan_not_found`: missing, disbanded, or suspended and the caller isn't a member
  * `409`: `already_in_clan`, `name_taken`, `tag_taken`; `429` `create_cooldown` (created another clan within `CLAN_CREATE_COOLDOWN_DAYS`)
  * `422` `validation_error`: wrong type, unknown choice, or text over its limit (motto 160, description 1000, titles 30)
  * Errors about one input also carry `fields`, for example `{ "code": "not_allowed", "message": "…", "fields": { "motto": ["…"] } }`; titles use `role_titles.<role>`.
* **Where it lives:** `backend/apps/clans/`: `api.py`, `services.py` (`create_clan`, `update_clan`), `selectors.py`, `access.py` (who can open a clan, locks), `text.py` (cleaning and limits), `permissions.py`, `events.py`; cursors are in `backend/common/cursors.py`.
* **Frontend:** `frontend/src/features/clans/`: `api/clans-api.ts` (every endpoint in Steps 20 to 22), `model/clan.ts` (types from the schema), `model/clan-labels.ts`, `model/clan-errors.ts`, `hooks/clan-keys.ts`, `hooks/use-clans.ts` (`useClans`, `useClan`, `useMyClan`, `useClanMembers`). The directory is `/clans` (`containers/ClanDirectoryContainer.tsx`), behind the `clans` flag. Search, focus and sort live in its URL (`model/directory-filters.ts`). The old address `/clan-wars` redirects there. Creating is a three-step dialog (`containers/CreateClanButtonContainer.tsx`, `CreateClanContainer.tsx`, `model/create-clan-form.ts`: limits, payload, which input and step an error belongs to), hidden while `clans.create` is off. The page is `/clan/{slug}` (`app/clan/[slug]/page.tsx`): `api/clan-page-api.ts` reads the clan on the server with the visitor's cookies, once for the metadata and the page, and only a `404` shows the not-found page. After that `containers/ClanPageContainer.tsx` uses `useClan`. Editing is the Profile tool (`containers/ClanProfileContainer.tsx`, `model/edit-clan-form.ts`), which sends only the fields that changed. The Chat tab (members only) is Step 32. The Wars tab is behind `clans.wars` (Step 33).
* **How it works & Security (Interview-Grade):**
  * **Permissions come from `viewer`:** The server lists what the caller may do (`permissions.py` is the only table). Clients show controls from that list and never compare usernames. Every write checks again.
  * **Names:** Name and tag are unique ignoring case, enforced by the database. A disbanded clan keeps its name, slug and tag for `CLAN_NAME_RESERVE_DAYS` (90). There is no job for this: creating or renaming a clan first releases matching names whose time is up. Two people taking a name at once get one `201` and one `409` with the right code.
  * **Slug:** The name in Latin letters and digits. When that is empty (a Japanese name), taken or reserved (`me`, `invites`, `new`, `create`, `wars`), the tag is added, then a number.
  * **Text:** Tags are stripped and the result is stored as plain text, so `Tom & Jerry` comes back as typed; clients must render it as text. Name and tag are checked against the blocklist as a whole, the longer texts one word at a time, because the check ignores spaces and would refuse ordinary sentences.
  * **Directory:** Active clans only. Keyset pagination with the id as tie-break, one query per page. A cursor only works with the `sort` it came from.
  * **Suspended clans:** Hidden from outsiders. Members can still read, but `viewer.permissions` is empty and every write answers `403 clan_suspended`, except leaving (Step 27).
* **Env vars (all optional):** `CLAN_MAX_MEMBERS`, `CLAN_MAX_CO_LEADERS`, `CLAN_MAX_OFFICERS`, `CLAN_MIN_CREATE_TRUST_LEVEL`, `CLAN_CREATE_COOLDOWN_DAYS`, `CLAN_NAME_RESERVE_DAYS`, `CLAN_MAX_PENDING_APPLICATIONS`, `CLAN_APPLICATION_TTL_DAYS`, `CLAN_REAPPLY_COOLDOWN_HOURS`, `CLAN_MAX_OPEN_INVITES`, `CLAN_DIRECT_INVITE_DAYS`, `CLAN_REINVITE_COOLDOWN_DAYS`, `CLAN_LEADER_INACTIVE_DAYS`.


---

## Step 21: Clans — Join, Apply and Leave
* **Endpoints** (writes need session + CSRF + onboarding):
  * `POST /api/clans/{slug}/join` with `{ "message"? }` (up to 300 characters, only used by clans that review applicants)
  * `DELETE /api/clans/{slug}/application`: withdraw your own pending application
  * `POST /api/clans/{slug}/leave`
  * `GET /api/clans/{slug}/applications?cursor=` (permission `review_applications`): `{ "items": [{ id, user: { username, display_name, avatar_url }, message, created_at }], "next_cursor" }`, oldest first, 20 per page
  * `POST /api/clans/{slug}/applications/{id}/accept` and `/reject` (permission `review_applications`)
* **Status Codes:**
  * Join: `200` `{ "status": "joined" }` for an open clan, `201` `{ "status": "pending" }` for one that reviews applicants
  * Accept: `200` with the new member (as in Step 20). Cancel, leave and reject: `204`
  * `403`: `invite_only`, `banned_from_clan`, `not_a_member`, `insufficient_role`, `clan_suspended`
  * `404`: `clan_not_found`, `application_not_found`. People outside the clan get the second one for everything under `/applications`.
  * `409`: `already_in_clan`, `already_applied`, `clan_full`, `too_many_applications`, `leader_must_transfer`, `application_closed` (answered, withdrawn or expired)
  * `429` `reapply_too_soon`; `400` `invalid_cursor`; `422` `validation_error`
* **Where it lives:** `backend/apps/clans/application_services.py` (join, apply, cancel, accept, reject, expire), `membership_services.py` (`add_member`, `leave_clan`, `remove_deleted_user`, `disband_clan`), `applications.py`, `tasks.py`.
* **Frontend:** `frontend/src/features/clans/`: `model/join-state.ts` (which button a visitor gets), `containers/ClanMembershipContainer.tsx` (join, apply, cancel, leave; when `GET /api/clans/me` fails, it and `CreateClanButtonContainer` show `components/ClanMembershipError.tsx` with a retry instead of a button), `containers/ClanApplicationsContainer.tsx` (accept, reject), `hooks/use-clan-actions.ts`. Every change, and every refusal, fetches all clan data again (`clanKeys.all`), so a `409` or `404` caused by somebody else is explained and the page catches up.
* **How it works & Security (Interview-Grade):**
  * **One Way In:** `add_member` is the only code that adds someone to an existing clan. It locks the clan row, then checks status, ban, the one-clan rule and the member cap again, inserts the membership, updates `member_count` with `F()` and cancels the person's other applications. Two people taking the last place get one `200` and one `clan_full`.
  * **Lock Order:** Always the clan, then the user, then application rows by id, so requests about the same person in different clans wait for each other and can't deadlock. The user lock also keeps two applications to different clans from both passing the limit.
  * **Applications:** At most `CLAN_MAX_PENDING_APPLICATIONS` (3) open at once. After a rejection you wait `CLAN_REAPPLY_COOLDOWN_HOURS` (24) before applying to that clan again. After `CLAN_APPLICATION_TTL_DAYS` (14) one counts as expired everywhere; the Celery Beat job `clans-expire-applications` (daily, 03:30 UTC) updates its row. Applications to a suspended clan are hidden from the applicant and don't count towards the limit.
  * **Joined Elsewhere:** Accepting someone who meanwhile joined another clan answers `409 already_in_clan` and marks the application cancelled.
  * **Leaving:** A leader with other members has to transfer the clan first. Whoever is the last one there disbands it, leader or not. In a suspended clan everyone but the leader can still leave (Step 27).
  * **Deleted Accounts:** Before a user is deleted, `remove_deleted_user` (connected to `pre_delete` in `backend/apps/clans/apps.py`) locks their clan, takes them out and corrects `member_count`, in the same transaction. If nobody is left, the clan is disbanded; a clan that only lost its leader gets a new one from the daily job (Step 27). In the admin, whoever may delete users may also delete what goes with them, but memberships, applications and bans can't be deleted there on their own.


---

## Step 22: Clans — Roles, Bans and Leadership
* **Roles are fixed.** A clan can rename them (`role_titles`), but not change what they allow:

  | Permission | Leader (1) | Co-leader (max 3) | Officer (max 8) | Member |
  |---|:-:|:-:|:-:|:-:|
  | `review_applications`, `invite`, `moderate_content`, `kick_members`, `view_events` | ✓ | ✓ | ✓ | |
  | `edit_clan`, `manage_roles`, `manage_vaults`, `manage_rooms`, `manage_war` | ✓ | ✓ | | |
  | `transfer_leadership`, `disband` | ✓ | | | |

* **Endpoints** (writes need session + CSRF + onboarding):
  * `PATCH /api/clans/{slug}/members/{username}` with `{ "role": "co_leader" | "officer" | "member" }` (`manage_roles`): `200` with the member
  * `GET /api/clans/{slug}/members`: each member also has `muted_until` (Step 32), which is `null` unless the caller is that member or has `kick_members`
  * `DELETE /api/clans/{slug}/members/{username}` (`kick_members`): `204`
  * `GET /api/clans/{slug}/bans` (`kick_members`): `[{ user: { username, display_name, avatar_url }, reason, banned_by, created_at }]`, newest first
  * `POST /api/clans/{slug}/bans` with `{ "username", "reason"? }` (`kick_members`, reason up to 200 characters): `201` with the ban. Works for non-members too; removes a current member and cancels a pending application.
  * `DELETE /api/clans/{slug}/bans/{username}` (`kick_members`): `204`
  * `POST /api/clans/{slug}/transfer` with `{ "username" }` (`transfer_leadership`): `200` with the clan detail
  * `DELETE /api/clans/{slug}` with `{ "confirm_name" }` (`disband`): `204`
* **Errors:**
  * `400`: `invalid_role` (unknown, or `leader`), `cannot_target_self`, `name_mismatch`
  * `403`: `insufficient_role`, `not_a_member`, `clan_suspended`
  * `404`: `clan_not_found`, `member_not_found` (also for an unknown username, or when unbanning someone who isn't banned)
  * `409`: `role_full`, `already_banned`; `422` `validation_error`
* **Where it lives:** `backend/apps/clans/role_services.py`, `permissions.py`.
* **Frontend:** `frontend/src/features/clans/`: `model/member-actions.ts` (what the viewer may do to a member, from `viewer` only), `containers/ClanMembersContainer.tsx` (role, kick, ban, hand over), `containers/ClanToolsContainer.tsx` (one tab per tool the permissions allow, from `model/clan-tabs.ts`), `ClanBansContainer.tsx`, `ClanDangerContainer.tsx` (hand over, disband by typing the name).
* **How it works & Security (Interview-Grade):**
  * **Rank:** You can only act on someone whose role is strictly below yours, and only give a role below your own. A co-leader can appoint officers but not co-leaders.
  * **Role Limits:** `CLAN_MAX_CO_LEADERS` and `CLAN_MAX_OFFICERS` are counted while the clan row is locked, so two promotions can't share the last seat.
  * **Transfer:** The old leader is demoted before the new one is promoted, because the database allows one leader per clan. They become a co-leader, or a member when those seats are full.
  * **Kick or Ban:** A kicked member can come back. A banned one can neither join nor apply until unbanned.
  * **Disbanding:** Memberships are deleted, so everyone can join another clan at once. The page answers `404`, the crest and banner files are deleted after the commit (Step 23), and the names stay reserved (Step 20).
  * **History:** Every change writes a `ClanEvent` (`role_changed` with `from` and `to`, `kicked`, `banned`, `unbanned`, `leader_changed`, `disbanded`).


---

## Step 23: Upload a Clan Crest or Banner
* **Endpoints** (session + CSRF; start and confirm need onboarding), used like the post image ones in Step 16:
  * Start: `POST /api/media/clan-uploads` with `{ "kind": "crest" | "banner", "content_type", "size" }`, then PUT the file to `upload_url`
  * Confirm: `POST /api/media/clan-uploads/{upload_id}/confirm`
  * Status: `GET /api/media/clan-uploads/{upload_id}`
  * Use it: send the id as `crest_upload_id` or `banner_upload_id` when creating or editing a clan (Step 20)
* **Status Codes:**
  * Start: `201` with `{ id, upload_url, headers, expires_in }`, `400` (`unsupported_type`, `file_too_large` over 10 MB), `401`, `403` (`onboarding_required`), `422`, `429` (`too_many_uploads`, over 20 per hour for each kind)
  * Confirm: `202`; status: `200`; both return `{ id, status, image_url, error_code, error_message }`, or `401` / `404` (not your upload, or not a clan image). `image_url` is `null` until `ready`. Failure codes are the ones in Step 16, plus `image_too_small`: under 256×256 for a crest, 800×200 for a banner.
  * Using it: `400` `invalid_image_upload` when the upload isn't yours, isn't ready, is the wrong kind or was already used
* **Where it lives:** `backend/apps/media/` (`Kind.CLAN_CREST`, `Kind.CLAN_BANNER`, `start_clan_upload`, `process_clan_upload`, `claim_clan_upload`, `discard_clan_uploads`, `images.encode_clan_crest`), `backend/apps/clans/services.py` (`set_image`), `Clan.crest_upload` / `banner_upload`.
* **Frontend:** `frontend/src/features/media/hooks/use-clan-image-upload.ts` (`useClanImageUpload(kind)`), on the hook post images use (`hooks/use-image-upload.ts`), and `frontend/src/features/clans/containers/ClanImagesContainer.tsx`. The file goes up as it is; saving waits until it is `ready`.
* **How it works & Security (Interview-Grade):**
  * **Processing:** Same decoder guards as post images. A crest is cropped to its middle square and written as a 512×512 WebP. A banner gets the profile banner's 4:1 crop, at most 1600 px wide. Both go to `clans/<uploader_id>/<hex>.webp`; EXIF and XMP are stripped and the original is deleted.
  * **NSFW Scan (fails closed):** Both are scanned as in Step 16 while `MEDIA_NSFW_SCAN_ENABLED` is on. The AI-tag and copy checks are for posts and don't run.
  * **Single Use:** The upload is claimed in the transaction that saves the clan. If creating the clan fails (a taken name), it stays usable, so the form can retry without uploading again.
  * **Cleanup:** Replacing or removing an image, or disbanding the clan, deletes the old file after the commit. The hourly purge retries failed deletes and discards images no clan used within 24 hours.
  * **Showing them:** `frontend/next.config.ts` allows `clans/**` on the media host.

---

## Step 24: Clans — Feed, Pins and Removing Posts
* **Endpoints** (writes need session + CSRF + onboarding, and the permission `moderate_content`):
  * Clan feed: `GET /api/posts/?clan=<slug>&cursor=` (Step 12). Outsiders get the public posts, members also the members-only ones.
  * `GET /api/clans/{slug}/pinned` (public): up to three pinned posts the caller may see, newest pin first, in the feed's shape
  * `PUT /api/clans/{slug}/posts/{public_id}/pin` and `DELETE` on the same path: `204`, also when nothing changes
  * `DELETE /api/clans/{slug}/posts/{public_id}`: take a post out of the clan, `204`
* **Errors:** `403` `insufficient_role`, `not_a_member`, `clan_suspended`; `404` `clan_not_found`, `post_not_found` (not in this clan, or not visible to the caller); `409` `too_many_pins`; `400` `vault_post_not_pinnable` (Step 29)
* **Where it lives:** `backend/apps/clans/post_services.py`, `post_selectors.py`.
* **Frontend:** `frontend/src/features/clans/containers/ClanFeedContainer.tsx` (pinned first and not repeated below, officer items in the post's menu), `api/clan-posts-api.ts`, `hooks/use-clan-posts.ts`, `model/clan-feed.ts`.
* **How it works & Security (Interview-Grade):**
  * **Removing isn't deleting:** The post stays its author's. Its audience doesn't change either, so a members-only post becomes visible to its author alone. Removing a post never makes it public.
  * **Three pins:** Counted while the clan row is locked, so two officers can't both take the last place. When all three are taken and the officer can't see one of them (its author went private), the oldest such pin is unpinned to make room, because the officer couldn't pick it themselves.
  * **History:** `post_pinned`, `post_unpinned` and `post_removed` events. They keep the post's id for admins, and the activity log doesn't show it.

---

## Step 25: Notifications
* **Endpoints** (session + onboarding; the `notifications` flag; the caller's own only):
  * `GET /api/notifications/?cursor=&unread=&clans=`: `{ "items": [{ id, kind, actor: { username, display_name, avatar_url } | null, clan: { slug | null, name, tag, crest_url } | null, post: { public_id, title } | null, role, invite_code, is_new_leader, has_bye, war_outcome | null, is_read, created_at }], "next_cursor" }`, newest first, 20 per page. `clans=true` keeps those about clans.
  * `GET /api/notifications/unread-count`: `{ "count" }`
  * `POST /api/notifications/read` with `{ "ids": [..] }` (up to 100) or `{ "all": true }`: `200` with what is left as `{ "count" }`. Ids that aren't the caller's are ignored.
  * `GET /api/notifications/settings`: `{ "groups": [{ group, choice, choices }], "pause": { is_paused, until | null }, "quiet_hours": { is_on, start, end, time_zone }, "hide_details" }`: the caller's choice for each group with the choices it allows, and when popups may appear. Times are `HH:MM`.
  * `PATCH /api/notifications/settings` with any of `{ "groups": { "<group>": "popup" | "bell" | "off" }, "pause": "1h" | "8h" | "until_on" | "off", "quiet_hours": { is_on, start, end, time_zone }, "hide_details": true | false }`: `200` with all settings, as from `GET`. Only what is sent changes; if any of it is invalid, nothing does. `quiet_hours` is sent whole, with an IANA time zone.
  * `GET /api/notifications/{id}`: one of the caller's own, as in the list. `404` for anybody else's, or about a post they can no longer see. Used by popups that hide their details.
  * `GET /api/notifications/push`: `{ "is_available", "public_key" }`, the VAPID public key a browser subscribes with. `false` and `""` while `notifications.push` is off or a key is missing.
  * `POST /api/notifications/push/devices` with `{ "endpoint", "p256dh", "auth" }` from the browser's `PushSubscription`: `204`. Saves this browser, or updates it and moves it to the caller. Needs `notifications.push`; 30 a minute.
  * `POST /api/notifications/push/devices/remove` with `{ "endpoint" }`: `204`, also when it isn't the caller's, which changes nothing. Works while the flags are off. Not a `DELETE`, so that the address, which is a secret, stays out of URLs.
* **Status Codes:** `200`, `204`, `400` (`invalid_cursor`, `FEATURE_DISABLED`, `choice_not_allowed`, `invalid_quiet_hours`, `invalid_time_zone`, `push_unavailable`, `invalid_push_address`, `invalid_push_keys`), `401`, `403` (`onboarding_required`), `404`, `422`, `429`
* **Kinds:**

  | Kind | Who gets it |
  |---|---|
  | `follow` | the followed person, once per follower, ever |
  | `follow_request` | the owner of a private account. One per sender: asking again brings it back, at most once a day |
  | `comment`, `reply` | the post's author, and the author of the comment replied to; only `reply` if they are the same person |
  | `clan_application` | members with `review_applications`, at most once a day per applicant |
  | `clan_accepted`, `clan_rejected` | the applicant |
  | `clan_invited` | the person invited, one per clan, updated by a newer invite (Step 26) |
  | `clan_role_changed`, `clan_kicked` | the member; a ban of a current member counts as a kick |
  | `clan_leader_changed`, `clan_disbanded` | all members |
  | `war_matched` | members of a clan that got an opponent, or none this time (`has_bye`), once per war (Step 33) |
  | `war_cancelled` | members of the registered clans, once per war |
  | `war_result` | members of every clan in the war, once per war, with `war_outcome` (`win`, `loss`, `draw` or `bye`) |
  | `report_decided` | whoever reported a person or a comment, with `about` and `is_upheld` (Step 39) |
  | `content_removed` | whoever wrote a comment or chat message that an admin removed, with `about` and `reason`. Links to `/support` |
  | `export_ready` | whoever asked for a copy of their data, once it can be downloaded (Step 41). Links to `/settings?section=data` |

* **Groups:** What people choose by on the settings page. Every kind is in exactly one (`groups.py`; a test fails otherwise), except `report_decided`, `content_removed` and `export_ready` (`BELL_ONLY`): these always reach the bell, never pop up, and have no row in Settings.

  | Group | Kinds | Default | Can be `off` |
  |---|---|---|---|
  | `comments` | `comment`, `reply` | `popup` | Yes |
  | `followers` | `follow`, `follow_request` | `bell` | Yes |
  | `clan_requests` | `clan_invited`, `clan_application`, `clan_accepted`, `clan_rejected` | `popup` | Yes |
  | `clan_changes` | `clan_role_changed`, `clan_kicked`, `clan_leader_changed`, `clan_disbanded` | `popup` | No |
  | `clan_wars` | `war_matched`, `war_cancelled`, `war_result` | `popup` | Yes |

  `popup` is the bell and a popup, `bell` only the bell, `off` neither. Only choices that were made are stored (`notifications_notificationchoice`); without one the default holds. `notify` reads the choices of all recipients in one query and leaves out those who turned the group off: nothing is created or announced, and an existing notification isn't updated or made unread again. What is already in the bell stays.
* **Where it lives:** `backend/apps/notifications/` (`services.notify`, `selectors.py`, `tasks.py`; for settings `groups.py`, `preferences.py`, `popup_settings.py`; for push `push_devices.py`, `push_text.py`, `push_delivery.py`, `signals.py`).
* **Frontend:** `frontend/src/features/notifications/`: `model/notification-view.ts` (sentence and link for each kind), `hooks/use-notifications.ts` (the unread count: asked again when a `notification.created` event arrives (Step 31), and every 60 seconds while the tab is visible in case none does; never when signed out. A changed count reloads the lists, and opening the bell always does), `containers/NotificationListener.tsx` (in the root layout, listens for the event), `containers/NotificationsContainer.tsx` (the page and the popover), used by `components/layout/top-header.tsx`.
* **Settings page:** `/settings`, from the sidebar or, on phones, the button in the `/notifications` header. `frontend/src/features/settings/` holds the menu (`containers/settings-sections.ts`; a new row is one entry there): a list that opens a section below 1024 px, side by side from there. A row opens a section, leads to a page or an email, or does something, like "Log out". The groups are Account, Privacy and safety, Notifications, Popups, Content, Support and about, Log out, and Danger zone. `/settings?section=<name>` opens a section. Account details (`AccountDetailsContainer`) shows the email and username. "Edit profile" opens `/profile?edit=1`, where `ProfileContainer` shows its dialog. The notification sections come from `features/notifications/`: `NotificationGroupsContainer` ("What you get"), `PopupSettingsContainer` ("Popups": this device, hidden details) and `PopupTimesContainer` ("Pause and quiet hours"). The rows and cards are in `components/settings/`.
  * **Saving:** Each change is saved at once, one after the other (`hooks/use-notification-settings.ts`). Until the answer arrives the page shows the saved settings with the change on top, so when saving fails the old value comes back by itself, with a message.
  * **Times:** A time field is saved when it is left, or a second after the last change. Every change to the quiet hours also saves the browser's time zone. When a timed pause should be over, a timer asks for the settings once more, and the server's clock decides whether it is.
  * The "Notifications" and "Popups" groups are hidden while `notifications` is off, and "Popups" also until the server has said that it can send pushes. The other groups never wait for that.
* **Push (popups, also with every tab closed):**
  * **Running push:** In `backend/`, run `.venv/bin/python scripts/generate_vapid_keys.py` once. Set `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` and `VAPID_SUBJECT` (a `mailto:` or `https:` contact for the push services) on the API and the Celery worker. In production, run a second Celery worker with `-Q push` and give the first `-Q celery`; one without `-Q` takes both queues. Run `seed_flags`, then turn on `notifications.push`. Any of the three empty keeps push off. Keep the keys: with new ones everybody has to turn push on again.
  * **Sending:** After the commit, `_announce` queues `send_pushes_task`, which queues one `send_push_task` per device of each recipient whose group is set to `popup`, on the `push` queue. Right before sending, that task checks again: push is on, the device still belongs to the recipient, the session it was saved in hasn't expired, they are active, the notification is unread, less than a day old and still visible to them, and their settings allow a popup now (next point). It sends `{ id, title, body, url, tag }`, with the same sentences and links as `notification-view.ts` (`push_text.py`; change both together).
  * **Settings:** Checked on every try, so a change counts even between two tries. A popup is sent only if the group is set to `popup`, no pause is active and it isn't quiet hours. One that is held back is dropped, never sent later; it stays in the bell.
    * **Pause:** One hour, eight hours (each ends by itself) or until it is turned off.
    * **Quiet hours:** Compared with the clock in the saved time zone, so daylight saving changes need nothing extra. From the start up to, but not including, the end; an end before the start is on the next day. A popup that was sent before and is still waiting at the push service for an offline device can arrive during them.
    * **Hidden details:** The popup says only "You have a new notification". Links to profiles and clans contain their names, so it links to `/notifications/open/{id}` instead, which looks the notification up and goes on to the real page (`OpenNotificationContainer`).
  * **Grouping:** Comments and replies on one post share a tag and a `Topic` header, so a newer one replaces the last, on the device and while waiting for it.
  * **Delivery:** Kept for 1 day for a device that is offline, or until its session expires if that is sooner; 10 seconds timeout; redirects aren't followed. `404` and `410` delete the device. `429`, `5xx` and network errors are tried again after 30 seconds, 2 minutes and 8 minutes. Anything else is logged with the device's id and the status, never the address or a key.
  * **Devices:** Only HTTPS addresses on `fcm.googleapis.com`, `updates.push.services.mozilla.com`, `*.push.apple.com` and `*.notify.windows.com` are accepted. At most 10 per person; an eleventh drops the one saved longest ago. Signing out removes the devices saved in that session, found by a hash of the session key.
  * **Frontend:** `containers/PushControlContainer.tsx` (the switch, in the bell and on `/notifications`), `model/push-state.ts` (its states), `hooks/use-push-device.ts`, `src/lib/push/this-browser.ts` (the browser's subscription) and `public/sw.js` (shows every push and opens its page, always in a new tab, so that nothing being typed in an open one is lost; no caching). The browser only asks for permission after a click on the switch.
  * **Opened from a popup:** The worker adds `?notification={id}` to the address. `useOpenedNotification` marks it as read and takes the parameter out again.
  * **Shared browsers:** Popups end with the session. The browser remembers who turned push on. Signing out unsubscribes it, and so does the next page load after somebody else has signed in. When a session expires (after two weeks) the server stops sending, and popups come back by themselves once the same person signs in again. On load, the same person's subscription is saved again in case the browser renewed it.
  * **iPhone and iPad:** Push needs iOS 16.4 or later and the site added to the Home Screen (`src/app/manifest.ts`, icons in `public/icons/` and `src/app/apple-icon.png`). In a Safari tab the steps are shown instead of the switch.
* **How it works & Security (Interview-Grade):**
  * **One function:** Any app calls `notify(recipient_ids, kind, actor=, clan=, post=, data=, dedupe_key=, replace=)`. Rows are written after the commit, so a rolled-back action notifies nobody, and a failure is logged without breaking the action. Nobody is told about their own action, or about somebody hidden from them (Step 37).
  * **No duplicates:** `(recipient, dedupe_key)` is unique when the key isn't empty. That is how following, unfollowing and following again notifies once. With `replace=True` the existing one gets the new content instead, and turns unread again at most once a day.
  * **Live:** Each new notification, and a replaced one that turns unread again, sends `notification.created` with its `id` and `kind` to the recipient's event stream. A dropped duplicate sends nothing.
  * **Nothing leaks:** Notifications about a post the reader can no longer see are left out of the list and the count (`_visibility_q`, Step 12). Comment text isn't stored. `clan` is `null` while the clan is suspended, except for its members, and its `slug` is `null` once it is disbanded. Rejections and removals don't name the officer.
  * **Clean-up:** Deleting a user, post or clan deletes its notifications. The daily job `notifications-purge` (03:45 UTC) deletes those older than 90 days.

---

## Step 26: Clan Invites
* **Endpoints** (writes need session + CSRF + onboarding):
  * `GET /api/clans/{slug}/invites` (permission `invite`): open invites, `[{ id, code, invitee | null, created_by, expires_at, max_uses, uses }]`
  * `POST /api/clans/{slug}/invites` (`invite`) with `{ "username" }` for one person, or `{ "expires_in_days": 1 | 7 | 30, "max_uses": 1-50 }` for a link: `201`
  * `DELETE /api/clans/{slug}/invites/{id}` (`invite`): `204`
  * `GET /api/clans/invites/{code}` (public): `{ clan: Card, valid, is_direct, for_you }`. `for_you` is `null` when the invite is for one person and nobody is signed in.
  * `POST /api/clans/invites/{code}/accept`: `200` with the clan detail
  * `POST /api/clans/invites/{code}/decline` (the person invited): `204`
* **Errors:**
  * `403`: `insufficient_role`, `not_a_member`, `banned_from_clan`, `not_your_invite`, `clan_suspended`
  * `404`: `invite_not_found` (unknown, or its clan is disbanded or suspended), `member_not_found` (no such username)
  * `409`: `already_in_clan`, `clan_full`, `already_invited`, `too_many_invites`; `410` `invite_expired` (expired, used up, withdrawn or declined); `429` `reinvite_too_soon` (they declined one recently)
* **Where it lives:** `backend/apps/clans/invite_services.py`, `ClanInvite`.
* **Frontend:** the Invites tool (`frontend/src/features/clans/containers/ClanInvitesContainer.tsx`) and the page `/invite/{code}` (`app/invite/[code]/page.tsx`, `containers/InviteContainer.tsx`, `model/invite-state.ts`). Signed-out visitors go through login and onboarding and come back to it (`?next=`).
* **How it works & Security (Interview-Grade):**
  * **What an invite skips:** the join policy. Joining still goes through `add_member` (Step 21), so bans, the member cap and the one-clan rule apply.
  * **Counting uses:** The use is counted in the same transaction as joining, under the clan lock. Two people on a one-use link get one `200` and one `410`, and a refused attempt uses nothing up.
  * **Direct invites** last `CLAN_DIRECT_INVITE_DAYS` (7), work once, and close when the person joins another way or is banned. Somebody in another clan can be invited, but has to leave it before accepting.
  * **No flooding:** After somebody declines, the clan can't invite them by name for `CLAN_REINVITE_COOLDOWN_DAYS` (7). Revoking and inviting again updates their one `clan_invited` notification with the newest code (Step 25).
  * **Kicked or banned:** The links that person made are withdrawn, so they can't come back with their own. Links of members who leave by themselves stay open.
  * **Limits:** `CLAN_MAX_OPEN_INVITES` (20) per clan. Codes are 96 random bits and never appear in the history.

---

## Step 27: Clans — Reports, Suspension, Activity and Inactive Leaders
* **Endpoints:**
  * `POST /api/moderation/clan-reports` (session + CSRF + onboarding) with `{ "clan_slug", "reason": "offensive" | "impersonation" | "politics_religion" | "harassment" | "spam" | "other", "note"? }`: `201` `{ "id" }`. Errors: `400` `note_too_long` (over 500 characters), `404` `clan_not_found`, `409` `already_reported` (one open report per person and clan), `429` `too_many_reports` (10 per 24 hours)
  * `GET /api/clans/{slug}/events?cursor=` (permission `view_events`): `{ "items": [{ id, kind, actor | null, target | null, role | null, fields: string[], reason | null, was_declined, created_at }], "next_cursor" }`, newest first, 20 per page. `403` without the permission.
* **Admin** (`/admin/`):
  * Clans: **Suspend**, **Lift the suspension**, **Reset the name** and **Clear the crest and banner** (need `clans.change_clan`)
  * Clan reports: **Confirm** or **Dismiss** (need `moderation.change_clanreport`). Neither changes the clan.
* **Where it lives:** `backend/apps/moderation/clan_report_services.py`, `backend/apps/clans/safety_services.py`, `succession_services.py`, `backend/apps/users/activity.py`.
* **Frontend:** "Report clan" in the clan page's menu (`frontend/src/features/report/containers/ReportClanDialogContainer.tsx`, with the fields of the post report form), the Activity tool (`frontend/src/features/clans/containers/ClanActivityContainer.tsx`, `model/clan-event-text.ts`) and `components/ClanSuspendedNotice.tsx`.
* **How it works & Security (Interview-Grade):**
  * **Suspended clans** leave the directory, answer `404` to outsiders, and are read-only for members: every write answers `403 clan_suspended`. The exception is leaving, so that members can join another clan. The leader can't leave.
  * **Resetting a name** sets it to `Clan {id}` (with a number if that is taken). **The slug and tag never change**, so an offensive word in the clan's address stays there. Suspending the clan hides the address too.
  * **History:** Every admin action writes an event and an admin log entry. The API never names the admin.
  * **Last activity:** `User.last_active_at` is set by `GET /api/users/me` and by writes, at most once an hour through the cache key `users:active:<id>`, and skipped while the cache is down. It isn't exposed.
  * **Inactive leaders:** The daily job `clans-replace-inactive-leaders` (04:00 UTC) looks for active clans whose leader hasn't been here for `CLAN_LEADER_INACTIVE_DAYS` (30), was deactivated, or is missing. The longest-serving active co-leader takes over, else officer, else member. The old leader becomes a member. If nobody is active, nothing changes. Each clan has its own transaction and is checked again under its lock, so running twice is harmless and one failure doesn't stop the rest.

---

## Step 28: Series and Progress
* **What it is:** The anime and manga that spoiler vaults are about (Step 29), and how far each person is in them. A unit is an episode for anime and a chapter for manga.
* **Endpoints** (`/api/tracker`):
  * `GET /series?q=&kind=anime|manga|manhwa|manhua&cursor=` (public): `{ "items": [{ id, title, title_native, kind, subtype, status, genres, popularity_rank, poster_url, blur_data_url, accent_color, total_units | null, total_confirmed }], "next_cursor" }`, 20 per page. With `q`, exact titles come first, then prefix matches, then the rest (`x` also finds `×`); without `q`, ordered by `popularity_rank`.
  * `GET /series/{series_id}` (public): `200` with full catalogue record (`SeriesDetailOut`: all `SeriesOut` fields plus `synopsis`, `start_date`, `banner_url`, `youtube_trailer_id`, and `relations: [{ role, series }]`); `404` `series_not_found`.
  * `GET /me/progress` (signed in): `[{ series, unit, source: "self" | "file", updated_at }]`, last changed first.
  * `PUT /me/progress/{series_id}` with `{ "unit" }` (session + CSRF + onboarding): `200` with the saved row. Creates or updates, and may go down. 0 means not started.
  * `DELETE /me/progress/{series_id}` (session + CSRF + onboarding): `204`, also when there was nothing.
* **Status Codes:** `400` `unit_too_high` (above a confirmed total, or above 10,000 without one), `invalid_cursor`; `401`; `403` `onboarding_required`; `404` `series_not_found`; `422` `validation_error`
* **Filling the catalogue:**
  * **Kitsu sync (primary, posters + banners in R2):** run `python manage.py sync_kitsu_catalogue --per-kind 100` (defaults to 100 each of `anime`, `manga`, `manhwa`, `manhua` sorted by `popularityRank`; also scheduled daily via `tracker-sync-kitsu-catalogue` in `CELERY_BEAT_SCHEDULE` using `KitsuSyncState.next_offset`). Converts posters (`480px`) and banners (`1280px`) to WebP via `apps.media.images.encode_series_art`, generates `blur_data_url` + dominant `accent_color`, uploads to R2 under `chronicles/posters/` and `chronicles/banners/`, and skips `is_curated=True` rows.
  * **Wikidata sync:** run `python manage.py import_wikidata_series` by hand (`--limit 400` for local use). Reads `query.wikidata.org` (CC0) and never changes curated series.
  * It reads `query.wikidata.org` with a generic client name and no personal details. Wikidata is public domain (CC0). No AniList or MyAnimeList API is used, and no cover images.
  * It matches on the Wikidata id, so it is safe to run again, also after an error. It never deletes, and never changes a series an admin edited (`is_curated`).
  * Skipped: items without an English label, items with both an anime and a manga ID, and items that changed between the two. An ID that belongs to another series is left out and reported.
  * Totals are hints: `total_confirmed` stays false, so they never limit anyone. Two different counts on Wikidata leave the total empty. Manga have none, because Wikidata has no chapter count here.
  * Afterwards, open **Series** in the admin. The filter "needs checking" finds series without a total, with an unconfirmed one, or with more than one MyAnimeList ID. Saving a series there marks it curated.
* **Where it lives:** `backend/apps/tracker/`: `models.py` (`Series`, `SeriesExternalId`, `UserProgress`), `selectors.py`, `services.py`, `wikidata.py` (queries), `catalogue_services.py` (saving).
* **How it works & Security (Interview-Grade):**
  * **Private:** Only the two `me` endpoints return progress, and only the caller's own.
  * **One change at a time:** Every change of progress locks the user's row first. Two first saves for one series give one row, and the later one wins.
  * **Whole items only:** Wikidata's service returns one row per combination of values. The queries group by item and ask for 200 items at a time, so an item with two IDs is never split across pages.

---

## Step 29: Spoiler Vaults
* **What it is:** A clan's discussion of one series. Every post in it is "safe after" an episode or chapter, and opens for a member once their progress (Step 28) reaches it. All of it is behind the `clans.vaults` flag, which starts off.
* **Endpoints** (for members; writes need session + CSRF + onboarding):
  * `GET /api/clans/{slug}/vaults`: the open vaults by title, `[{ id, series, my_unit, unlocked_count, locked_count }]`. `series` is as in Step 28, `my_unit` is 0 without progress.
  * `POST /api/clans/{slug}/vaults` with `{ "series_id" }` (permission `manage_vaults`): `201` with the vault. One open vault per clan and series.
  * `DELETE /api/clans/{slug}/vaults/{id}` (permission `manage_vaults`): `204`. Archives it for good. The posts are kept, and only their authors can still open them, with a direct link: no list shows them.
  * `GET /api/clans/{slug}/vaults/{id}/posts?cursor=`: `{ "items": FeedPost[], "next_cursor", "locked": [{ "unlock_unit", "count" }] }`. Items are the posts the caller has unlocked and their own, newest first, 20 per page. Of the others there is only a count per episode or chapter.
  * `POST /api/posts/` (Step 11) with `vault_id` and `unlock_unit`. The vault sets the clan and the audience; leave both out, or send matching ones.
* **The locked answer:** `GET /api/posts/{public_id}` for a clan member who is behind:
  ```json
  { "code": "vault_locked", "message": "Locked until you reach episode 12 of Frieren.", "fields": null,
    "vault": { "clan_slug": "alpha", "vault_id": 7, "series_title": "Frieren", "series_kind": "anime", "unlock_unit": 12 } }
  ```
  It contains nothing of the post. `vault` appears in no other error. Everybody else gets the same `404` as for a post that doesn't exist.
* **Status Codes:**
  * `400`: `invalid_unlock_unit` (below 1, above a confirmed total, above 10,000, or sent without a vault), `vault_mismatch` (the request names another clan or a public audience), `clan_only_not_in_gallery`, `vault_post_not_pinnable`, `invalid_cursor`, `FEATURE_DISABLED`
  * `401`; `403`: `vault_locked`, `insufficient_role`, `clan_suspended` (members can still read), `onboarding_required`
  * `404`: `vault_not_found` (also for outsiders and archived vaults), `series_not_found`, `clan_not_found`; `409` `vault_exists`
* **Frontend:** The Vaults tab of `/clan/[slug]` (members only) and `/clan/[slug]/vaults/[id]`, both behind `FeatureGate flag="clans.vaults"`, in `frontend/src/features/clans/`; series search and progress in `frontend/src/features/tracker/`.
  * Going up asks first when it opens posts ("This unlocks posts up to episode 12."). Going down takes the posts and notifications out of the React Query cache before asking for them again, so nothing that is locked again comes back on screen.
  * "Post in vault" opens `/create-post?clan={slug}&vault={id}`. If that vault can't be loaded, the page says so and posts nothing anywhere else.
  * `/post/[id]` turns `vault_locked` into a "Locked until episode N" page that links to the vault. Its title and description are the same for every locked post and name neither the series nor the episode.
* **Where it lives:** `backend/apps/clans/`: `vault_services.py`, `vault_selectors.py`, `vault_access.py`, `ClanVault`. `Post.vault` and `Post.unlock_unit` in `backend/apps/posts/models.py`. The rule is in `_visibility_q` (`backend/apps/posts/selectors.py`).
* **How it works & Security (Interview-Grade):**
  * **Locked means not sent:** The rule is one clause of `_visibility_q`, the only copy, which the detail page, comments, shards, votes, bookmarks, reports, views and notifications all filter with. Officers who are behind are locked out too. Reports still reach the admins.
  * **Counts use the same rule:** The locked counts are the posts `_visibility_q` refuses, grouped in one query, so a count can't disagree with what opens. The number of queries doesn't grow with the vault.
  * **A total confirmed later:** When an admin confirms a total below a post's `unlock_unit`, nobody could reach that unit any more. Reaching the total is then enough, and the locked counts and the `vault_locked` answer name the total. The post keeps its own `unlock_unit`, so raising the total undoes it.
  * **Progress may go down:** Then posts lock again at once. Nothing is cached per viewer.
  * **Officers:** Vault posts can't be pinned. Taking one out of the clan takes it out of the vault too, and the activity log doesn't name its author, because officers who are behind read the log.
  * **Nothing is deleted by accident:** A series with vaults can't be deleted, and the admin offers no way to delete a vault, because its posts would go with it.

---

## Step 30: Import a List File
* **What it is:** Sets progress (Step 28) in many series at once from a list kept elsewhere. Today it reads spreadsheets saved as CSV, from any site or program. Every source goes through the same matching and the same rules; only the reader differs.
* **Endpoints** (session + CSRF + onboarding):
  * `POST /api/tracker/me/import/read` (`multipart/form-data`): says what the file would change and saves nothing.
    * `file`: the list. Optional `title`, `unit`, `kind`: the positions of those columns, counted from 0. Without them the usual names are recognised ("Title", "Progress", "Episodes watched"). "Episodes" and "Chapters" are not, because they usually say how many a series has. `default_kind` (`anime` or `manga`, default `anime`) is for rows that don't say.
    * `200`:
      ```json
      { "column_names": ["Title", "Progress"], "columns": { "title": 0, "unit": 1, "kind": null },
        "matches": [{ "series": { "...": "as in Step 28" }, "unit": 12, "current_unit": 5 }],
        "already_count": 3, "unmatched_count": 1, "unmatched": [{ "title": "Some Show", "reason": "not_found" }] }
      ```
      `matches` has only what would raise progress. `columns.title` or `columns.unit` is null when it wasn't recognised: ask the user and send the file again. `unmatched` has the first 50; `reason` is `not_found`, `several_series`, `repeated` (one series with different progress in several rows) or `unclear_progress` (not a plain number, such as "S2 E5").
  * `POST /api/tracker/me/import` with `{ "entries": [{ "series_id", "unit" }], "dry_run" }`: raises progress to what the user picked and answers `{ "updated", "unchanged", "unlocks" }`. `unlocks` is the number of vault posts (Step 29) it opens, 0 while `clans.vaults` is off. With `dry_run: true` nothing is saved.
* **Limits:** 5 MB, 5,000 rows, 50 columns, and 30 requests per hour and user for both endpoints together (Valkey key `list_import:{user_id}`, 1 hour).
* **Status Codes:** `400` `invalid_file` (empty, not UTF-8 or UTF-16 text, or no row of column names), `unsupported_file` (another format, such as `.xlsx`, XML or JSON), `too_many_entries`, `invalid_columns`, `duplicate_series`; `401`; `403` `onboarding_required`; `404` `series_not_found`; `413` `file_too_large`; `422` `validation_error`; `429` `too_many_imports`
* **Adding a source:** write a reader in `list_files.py` that returns a `ListFile`, and recognise the format by its contents in `read_list`. MyAnimeList and AniList exports have no reader yet.
* **Frontend:** "Import a list" on a vault's page opens `ImportListContainer` in `frontend/src/features/tracker/`. The user ticks the matches, sees what changes (the dry run), then confirms. The template is `frontend/public/senkaihub-list-template.csv`.
* **Where it lives:** `backend/apps/tracker/`: `list_files.py` (formats), `import_services.py` (matching and saving). The unlock count is `open_vault_post_count` in `backend/apps/clans/vault_selectors.py`.
* **How it works & Security (Interview-Grade):**
  * **The user decides:** Titles are compared without case, spaces and punctuation, and that can still be the wrong series. So a match is only a suggestion, and none is ticked at first.
  * **Progress only goes up:** An import never lowers anything, so an old file can't lock posts again. Units above a series' limit are cut to it.
  * **The dry run is the real thing:** It runs the same code in a transaction and rolls it back, so its numbers can't come from different rules.
  * **One change at a time:** It locks the user's row first, as every change of progress does, so an import and a change by hand can't overwrite each other.
  * **Files are hostile:** The format is recognised by its contents, not its name. The file is never stored, and nothing from it is logged or repeated in an error.

---

## Step 31: Realtime Stream
* **What it is:** One open connection per browser tab on which the server sends events as they happen. The browser never sends anything over it: writing goes through the ordinary endpoints.
* **Endpoint:** `GET /api/realtime/stream` (session + onboarding; Server-Sent Events, `text/event-stream`). Not part of the OpenAPI schema. It starts with the comment `: connected`.
* **Status Codes:** `200`; `401` `not_authenticated`; `403` `onboarding_required`; `503` `service_unavailable` (Valkey can't be reached)
* **Events:**

  | Event | Data | Sent to |
  |---|---|---|
  | `notification.created` | `{ "id", "kind" }` | the recipient |
  | `chat.message` | the message, as in Step 32 | everyone who can open the room |
  | `chat.deleted` | `{ "id", "room_id" }` | the same people |
  | `access_changed` | `{}` | somebody who joined or left a clan, signed out, or whose account was deactivated. The server ends the stream after it, and the next one is checked again: who is asking, and which clan they are in. |
  | `replaced` | `{}` | the oldest tab, when the same person opens a fourth. Its stream ends. |
  | `ping` | `{}` | every stream that had nothing to send for 20 seconds |

* **What it doesn't promise:** An event can be lost, for example while the connection is down. Nothing may depend on one arriving: after every (re)connect the page asks the ordinary endpoints for what it missed.
* **Running it:**
  * uvicorn with 2 workers, `--timeout-graceful-shutdown 10` (see `backend/Dockerfile`). `runserver` doesn't work for this.
  * **The proxy in front must speak HTTP/2 to browsers.** With HTTP/1.1 a browser opens about 6 connections per site, and every tab's stream keeps one of them.
  * The proxy must not buffer or compress this path, and must allow a response to stay silent for more than 20 seconds. The response asks for that with `X-Accel-Buffering: no` and `Cache-Control: no-cache`.
  * Settings (`REALTIME_*` in `backend/config/settings/base.py`): 3 streams per person, a stream ends by itself after 30 ± 5 minutes, and a browser that stops reading is disconnected.
* **Valkey:** pub/sub channels `rt:user:{id}` and `rt:clan:{id}`; sorted set `rt:streams:{user_id}` with a person's open streams (expires by itself).
* **Load test:** `backend/scripts/stream_load.py` opens 500 streams against a running server and reports memory per worker, database connections, delivery delay and how fast ordinary requests stay. Use it before changing the number of workers.
* **Frontend:** `frontend/src/features/realtime/`. `RealtimeProvider` is in the root layout, so there is one stream per tab and it stays open from page to page. It opens only for somebody who is signed in and has finished onboarding, and closes on sign-out or when the account changes.
  * `useRealtimeEvent(type, handler)` listens. `useRealtimeCatchUp(handler)` runs after every connect. `useRealtimeConnection()` is `live`, `down` (no stream has held for a minute) or `replaced`; in the last two, a feature asks for itself every 15 seconds.
  * `model/realtime-client.ts` closes the browser's `EventSource` on every error, because on its own it reconnects at once and can't say that the session ended. It waits 1 to 30 seconds, longer after each failure and partly random (`model/backoff.ts`), checks the session, then connects. Silence for 65 seconds counts as a dead connection.
  * A replaced tab connects again when it next comes to the front.
* **Where it lives:** `backend/apps/realtime/`: `views.py`, `hub.py` (a worker's streams), `link.py` (its one Valkey connection), `registry.py` (streams per person), `publisher.py`.
* **How it works & Security (Interview-Grade):**
  * **One function:** Other apps call `publish(channel, type, data)` and it is sent after the commit, so a rolled-back change tells nobody. If Valkey is down the change still succeeds and the event is dropped.
  * **No database while idle:** The session and the clan are read while the stream opens, and the connection is given back before the first event. Otherwise 500 open tabs would use 500 database connections. Only 10 streams per worker open at the same time.
  * **Losing access is immediate:** Kicking somebody sends `access_changed` before anything else, and the worker stops passing them the clan's events at that point, without waiting for the browser.
  * **Signing out ends every stream:** All of the person's streams close, also in other tabs and on other devices; where they are still signed in, the page connects again. Deactivating an account does the same. A stream that is opening at that moment checks the session and the account once more after it starts listening (`signals.py`, `views.py`).
  * **One subscription per worker:** However many tabs are open, a worker has a single Valkey connection and subscribes to a channel once.

---

## Step 32: Clan Chat
* **What it is:** Rooms for a clan's members, live through Step 31. All of it is behind the `clans.chat` flag, which starts off. Every clan has a main room, `general`, that is open to all its members and can't be closed.
* **Endpoints** (for members; writes need session + CSRF + onboarding):
  * `GET /api/chat/clans/{slug}/rooms`: `{ "rooms": [{ id, name, description, min_role, is_main, unread_count, last_message | null }], "muted_until" | null }`, the main room first. Only rooms the caller can open. `unread_count` stops at 99.
  * `POST /api/chat/clans/{slug}/rooms` with `{ "name", "description"?, "min_role"? }` (permission `manage_rooms`): `201` with the room. Up to 5 besides the main one.
  * `PATCH /api/chat/rooms/{id}` with any of the same fields (`manage_rooms`): `200`. `DELETE /api/chat/rooms/{id}` (`manage_rooms`): `204`, closes it for good.
  * `GET /api/chat/rooms/{id}/messages?before=&after=&limit=`: `{ "items", "has_more" }`, oldest first, up to 50. Without `before` or `after` it is the newest page; both together are a `422`.
  * `POST /api/chat/rooms/{id}/messages` with `{ "body", "client_id", "reply_to"? }`: `200` with the message. `body` is up to 1,000 characters of plain text. `client_id` is a UUID the client makes once per message: sending it again returns the message that is already there.
  * `DELETE /api/chat/messages/{id}`: `204`. Your own, or one by somebody below you with `moderate_content`.
  * `POST /api/chat/rooms/{id}/read` with `{ "message_id" }`: `204`. Never moves backwards.
  * `POST /api/chat/messages/{id}/report` with `{ "reason": "harassment" | "offensive" | "politics_religion" | "spam" | "other" }`: `204`
  * `PUT /api/chat/clans/{slug}/mutes/{username}` with `{ "hours": 1 | 24 | 168 }` (`kick_members`, towards lower roles): `200` `{ "username", "muted_until" }`. `DELETE` on the same address ends it: `204`.
* **A message:** `{ id, room_id, client_id, author: { username, display_name, avatar_url }, body | null, reply_to: { id, author, body | null, deleted } | null, created_at, deleted }`. A deleted message has no `body`, also where it is quoted.
* **Status Codes:**
  * `400`: `invalid_name`, `not_allowed`, `main_room`, `FEATURE_DISABLED`; `401`
  * `403`: `muted`, `clan_suspended` (members can still read), `insufficient_role`, `onboarding_required`
  * `404`: `room_not_found`, `message_not_found`, also for everything the caller may not open; `member_not_found`
  * `409`: `room_exists`, `too_many_rooms`, `client_id_used` (for another room), `already_reported`
  * `422` `validation_error`; `429`: `slow_down` (10 messages in 10 seconds), `too_many_reports` (20 a day)
* **Frontend:** The Chat tab of `/clan/[slug]` (members only, `?tab=chat&room={id}`), behind `FeatureGate flag="clans.chat"`, in `frontend/src/features/clans/`.
  * `model/message-list.ts` merges pages, answers and events: sorted by id, each message once, a deleted one never comes back. `model/room-sync.ts` catches up after a reconnect or when the tab comes to the front: everything after the last known message, page by page, then the loaded messages again to find deletions and lost events.
  * A sent message shows at once and is replaced by the server's copy, whichever of answer and event comes first. Without an answer in 15 seconds it offers Retry, with the same `client_id`.
  * No event says that a room was made, renamed, restricted or closed. The list of rooms is asked for again after a connect, when the tab comes to the front, on a message from an unknown room, on a `404`, and when the viewer's role changes.
  * After leaving or being kicked, `containers/ClanRealtimeListener.tsx` (in the root layout) removes the clan's messages from the React Query cache. An open chat closes and says why.
* **Where it lives:** `backend/apps/chat/`: `access.py` (who can open what), `room_services.py`, `message_services.py`, `mute_services.py`, `report_services.py`, `selectors.py`, `events.py`, `tasks.py`, `admin.py`.
* **How it works & Security (Interview-Grade):**
  * **Who gets an event is decided after the commit:** An open room's messages go to the clan's channel, a restricted room's to the personal channels of those who can open it. Both the audience and the text are read again at that moment, so a room restricted or a message deleted meanwhile leaks nothing.
  * **No message is skipped:** Sending locks the room, so messages become visible in the order of their ids. Otherwise somebody asking `after=` could see number 12 before 11 exists and never ask for 11 again.
  * **No message is stored twice:** `(author, client_id)` is unique in the database, so two attempts at the same moment give one message.
  * **Muting** is on the membership. Somebody who leaves and joins again is free of it: ban them to keep them out. A leader can't be muted.
  * **Reports** keep a copy of the text and go to the SenkaiHub admin, where a message can be deleted too. Clan officers don't see them.
  * **Deleted text** is kept 30 days for reports and then erased by the daily job `chat-erase-deleted` (04:15 UTC), unless a report on it is open.

---

## Step 33: Clan Wars — Schedule and Registration
* **What it is:** Every week clans are paired for a drawing contest: register, submit in secret, vote blind, publish. A season is eight wars. All of it (Steps 33 to 36) is behind the `clans.wars` flag, which starts off. Nobody has to start anything: one task moves every war forward.
* **Phases** (UTC; a war is a week from Monday `00:00`):

  | Status | Until | What happens when it ends |
  |---|---|---|
  | `registration` | Tuesday 00:00 | Clans are paired. With fewer than two the war is `cancelled`. |
  | `submission` | Friday 00:00 | Lineups become final and get anonymous copies (Step 34). |
  | `voting` | Sunday 00:00 | Votes are no longer taken. |
  | `review` | Monday 00:00 | Results are counted and everything becomes public (Step 36). Until then admins can void votes. |
  | `published` | | The next war opens at the same moment. |

* **Endpoints:**
  * `GET /api/wars/schedule` (public): `{ server_time, next_opens_at, last_results_war_id | null }`. `next_opens_at` is in the past for the few minutes until the task has opened a war that is due.
  * `GET /api/wars/current` (public): `{ id, season, number, theme: { title, description }, status, starts_at, registration_closes_at, submissions_close_at, voting_closes_at, results_at, server_time, matches: [{ id, clan_a | null, clan_b | null, is_bye, result | null }], viewer | null }`. This week's war, or the last one until a week after its results. `result` is `null` until the war is published.
    * `viewer` is `null` for somebody without a clan: `{ clan_slug, registered, match_id | null, has_bye, can_manage, can_register, can_withdraw, can_submit, can_set_lineup }`. It is the only source for which controls to show.
  * `GET /api/wars/{war_id}` (public): any war, in the same shape.
  * `POST /api/wars/current/registration` (session + CSRF + onboarding, permission `manage_war`): `204`. The clan needs `WAR_MIN_MEMBERS` (5) members.
  * `DELETE /api/wars/current/registration` (the same): `204`, also if the clan wasn't registered.
* **Status Codes:**
  * `400` `FEATURE_DISABLED` (every endpoint of Steps 33 to 36); `401`
  * `403`: `insufficient_role`, `clan_suspended`, `onboarding_required`; `404` `no_current_war`
  * `409`: `registration_closed`, `already_registered`, `not_enough_members`
* **Pairing** (`matching.py`): clans are ranked by their points this season, in random order among equals, and neighbours fight each other. Last week's match isn't repeated unless there is no choice. With an odd number, the lowest clan that hasn't sat out this season has no opponent (`is_bye`) and gets a point.
* **Running it:**
  * Migrate, `python manage.py seed_flags`, `python manage.py seed_war_themes`, tick **war eligible** on the post categories that are for drawings, then turn on `clans.wars`. Without an active theme no war opens, and the log says so.
  * The Celery job `wars-advance` runs every `WAR_TASK_SECONDS` (300), so a page can be up to five minutes behind the clock. The deadlines themselves are exact: the API compares the time, not the status.
  * To run a whole war in minutes, set `WAR_REGISTRATION_MINUTES`, `WAR_SUBMISSION_MINUTES`, `WAR_VOTING_MINUTES`, `WAR_REVIEW_MINUTES`, `WAR_TASK_SECONDS` and `WAR_MIN_DUEL_VOTES`. Never change the lengths while a season is running.
  * Turning the flag off hides everything and opens no new war, but a running one still ends properly.
  * In the admin: **War themes** has "Use for the next war", **Wars** has "Cancel" and "Recalculate the results".
* **Frontend:** `frontend/src/features/wars/`. `containers/WarFrontContainer.tsx` is the Wars tab of `/clan/[slug]`. `hooks/use-war-front.ts` asks for the war and the schedule together, counts down by `server_time` (`model/war-clock.ts`), and when a phase has ended shows "Updating…" and asks every 30 seconds until the status changes. It also asks again on `notification.created` of a war kind (Step 31). When `last_results_war_id` changes, it refreshes everything about clans: history, leaderboard, rank and points. `model/war-view.ts` decides what the tab says and shows.
* **Where it lives:** `backend/apps/wars/`: `calendar.py` (the grid of weeks), `schedule.py` (every step), `matching.py`, `registration_services.py`, `selectors.py`, `access.py`, `notices.py`, `tasks.py`.
* **How it works & Security (Interview-Grade):**
  * **Each step happens once:** A step locks the war, checks that its status and time are right, and changes the status in the same transaction. Two workers, or a task delivered twice, therefore do nothing the second time. Opening a war has no row to lock yet, so it takes a Postgres advisory lock, and `starts_at` is unique.
  * **Catching up:** After a break the task goes through every missed step in order. A war whose registration would already be over isn't opened.
  * **Locks** are always taken in the order war, season, clans by id, posts by id, entries.

---

## Step 34: Clan Wars — Entries and Lineup
* **Flow:** While `submission` runs, each member of a clan with an opponent can send one drawing. The leader or a co-leader picks up to three and puts them in order. Duel 1 is the first drawing of one clan against the first of the other, and so on.
* **Endpoints** (session + onboarding; writes also need CSRF):
  * `POST /api/wars/current/entries` with `{ "title", "caption"?, "category_slug", "image_upload_id" }` (the image first goes through Step 16): `204`. The category must be `is_war_eligible` (Step 11).
  * `DELETE /api/wars/current/entries/mine`: `204`, also without an entry. The artist may enter again.
  * `GET /api/wars/current/entries`: `[{ id, artist, is_mine, post_id, title, caption, image_url, thumbnail_url, blur_data_url, slot | null, created_at }]`. The caller's own entry; for those with `manage_war`, all of their clan's. Only they are told the `slot`.
  * `PUT /api/wars/current/lineup` with `{ "entry_ids": [..] }` (permission `manage_war`): `204`. One to three ids in the order of the duels, replacing the lineup so far.
* **Status Codes:**
  * `400`: `category_not_allowed`, `invalid_lineup`, and everything Step 11 answers about a title or an image
  * `403`: `not_eligible` (no clan, joined after registration closed, or banned from The Apex), `insufficient_role`, `clan_suspended`; `404` `no_current_war`
  * `409`: `submissions_closed`, `clan_not_in_war`, `already_entered`
* **When submissions close:** Empty places in a lineup are filled with the clan's earliest other entries. A drawing that was held or excluded, or whose artist is banned or deactivated, can't take one. Where a clan has no drawing for a duel, the other side wins it.
* **After the results:** Drawings that fought become public posts of the clan. The others become members-only ones. A withdrawn entry, or one whose artist left the clan during `submission`, is visible to its author alone.
* **Frontend:** `containers/WarEntriesContainer.tsx`, `EnterWarContainer.tsx` (with the image upload of `features/media`) and `LineupContainer.tsx` (`model/lineup.ts`; buttons only, no dragging). A sealed post has its own label on its page.
* **Where it lives:** `entry_services.py`, `lineups.py`, `withdrawals.py`, `blind_copies.py`.
* **How it works & Security (Interview-Grade):**
  * **Sealed posts:** An entry is an ordinary post with the audience `sealed`, so it gets the same scans and copy checks. `_visibility_q` (Step 12) shows it only to its artist and to members with `manage_war`. No list of posts contains it, not even the artist's own, and for everybody else its address answers `404`.
  * **Anonymous copies:** A post's image address contains its owner's id. So every chosen drawing is downloaded, encoded again without metadata and uploaded as `wars/{random}.webp`. Copies are made in random order, because storage shows when a file was made. They are deleted when the war is over.
  * **Storage down:** The war waits in `submission` with its lineups final, and the next run makes the copies that are missing.

---

## Step 35: Clan Wars — Voting
* **Flow:** While `voting` runs, anyone outside the two clans judges duels one at a time: two drawings and the theme, nothing else.
* **Endpoints** (session + onboarding):
  * `GET /api/wars/current/ballot?skip=<id>,<id>` (at most 50 ids, `Cache-Control: no-store`): `{ "duel": { "id", "theme", "left": { "image_url" }, "right": { "image_url" } } | null, "remaining" }`. `remaining` counts skipped duels too: with `duel: null` and some remaining, ask again without `skip`.
  * `POST /api/wars/duels/{id}/vote` with `{ "choice": "left" | "right" }` (CSRF; 60 a minute): `201` without a body. A vote can't be changed.
* **Status Codes:**
  * `400` `invalid_skip`; `401`; `403`: `cannot_vote` (a new account, or a duel of the caller's own clan), `onboarding_required`
  * `404`: `no_current_war`, `duel_not_found`; `409`: `voting_closed`, `already_voted`; `422`; `429`
* **Who can't vote on a duel:** Members of either clan, now or when registration closed. Leaving a clan to vote for it doesn't work. Accounts below trust level `WAR_MIN_VOTER_TRUST_LEVEL` (1) can't vote at all; the message doesn't mention trust levels.
* **Void votes:** In the admin, **War votes** lists them with "same address" and has the action "Void votes", which needs a reason. A voided vote is kept, stops counting, and can't be cast again.
* **Frontend:** `/wars` (`app/wars/page.tsx`), tab Vote, linked from `/clans` and the Wars tab.
  * `hooks/use-ballot.ts` loads the duel after this one while the voter chooses. That works because voting and skipping lead to the same next request (`model/ballot.ts`). Skipped duels come back once the others are done.
  * `containers/VoteContainer.tsx` handles signed out and closed (with the next opening time); `BallotContainer.tsx` can't vote, nothing left and failures. A vote is never shown before the server has accepted it. `voting_closed` and `already_voted` are explained and the page moves on.
  * `components/BallotDuel.tsx` shows both drawings only when both have loaded. Arrow keys pick a side and Enter votes. The second half of a double click is ignored.
* **Where it lives:** `ballot.py`, `vote_services.py`.
* **How it works & Security (Interview-Grade):**
  * **Nothing says whose a drawing is or who is ahead:** The answer has no clan, artist, post, title or count, and a vote's answer is empty. Which drawing is on the left depends on a keyed hash of voter and duel (`WAR_BALLOT_SECRET`, by default derived from `DJANGO_SECRET_KEY`): a reload changes nothing, and two voters can't compare sides.
  * **Fair:** Duels with the fewest votes come first, in random order among equals.
  * **One vote each:** `(duel, voter)` is unique in the database.

---

## Step 36: Clan Wars — Results, Season and Leaderboard
* **Endpoints** (public, no auth or CSRF):
  * `GET /api/wars/{war_id}/results`: `{ war_id, season, number, theme, results_at, matches: [{ id, clan_a, clan_b, is_bye, result, duels: [{ slot, entry_a | null, entry_b | null, result, is_walkover }] }] }`. An entry is `{ votes, artist | null, private_creator, post: { public_id, title, image_url, thumbnail_url, blur_data_url, is_spoiler } | null }`. `404` `results_not_found` until the war is published.
  * `GET /api/wars/leaderboard?season=` (default: the newest): `{ season: { number, status, starts_at, ends_at } | null, seasons: [..], items: [{ rank, clan | null, vp, wins, draws, losses, byes, duels_won }], mine | null }`. The first 100 clans; `mine` is the caller's clan, wherever it stands. `404` `season_not_found`.
  * `GET /api/clans/{slug}/wars?cursor=`: `{ record: { wins, draws, losses, byes }, season | null, items: [{ war_id, season, number, theme, results_at, opponent | null, outcome, duels_won, duels_lost, vp }], next_cursor }`. `season` is the clan's place in the last season it has a result in. `404` `clan_not_found`.
* **Rules:**
  * **Duel:** More votes win. Equal votes, or fewer than `WAR_MIN_DUEL_VOTES` (10), are a draw. A drawing that is missing, deleted, held or excluded loses to one that counts.
  * **Match:** The clan with more duels wins. A clan that disbanded after the pairing loses.
  * **Victory Points:** win 3, draw 1, loss 0, no opponent 1. Equal points are ordered by duels won, then wins, then who registered first in the season.
  * **Season:** When its last war is over, the top three clans get an award, shown on their page (`awards` in Step 20).
* **Frontend:** `/wars?tab=leaderboard`: `containers/LeaderboardContainer.tsx` (a picker for past seasons; the viewer's clan is highlighted, and pinned to the bottom while its row is off screen, `model/leaderboard.ts`) and `LatestResultsContainer.tsx`. On a clan's page: `ClanResultContainer.tsx` (its last match, also while the next war is open) and `WarHistoryContainer.tsx`.
* **Where it lives:** `results.py`, `standings.py`, `result_selectors.py`.
* **How it works & Security (Interview-Grade):**
  * **Counting again changes nothing:** Results are counted from the votes and the table is rebuilt from the matches, never added up. After voiding votes or excluding a post of a published war, "Recalculate the results" in the admin corrects the war, the season and its awards. Deleting a post or disbanding a clan later changes no result.
  * **Privacy** is checked on each request: a private artist is `null` with `private_creator: true`, a hidden or disbanded clan is `null`.

---

## Step 37: Block Somebody
* **Endpoints** (session + onboarding; writes also need CSRF):
  * `POST /api/users/{username}/block`: `204`, also when they are blocked already. Ends the follows in both directions.
  * `DELETE /api/users/{username}/block`: `204`, also when they aren't blocked. The follows don't come back.
  * `GET /api/users/me/blocks`: `[{ username, display_name, avatar_url }]`, the people the caller blocked, latest first. Nobody can ask who blocked them.
* **Status Codes:** `400` `invalid` (oneself), `401`, `403` `onboarding_required`, `404` `not_found`
* **What a block does**, whichever of the two did it:
  * Neither sees the other's profile, posts or comments while signed in. Posts are missing from every list and answer `404`. A reply to a hidden comment stays, without the quote. Comment and reply counts leave hidden ones out.
  * Neither can follow or ask to follow, comment on, reply to or directly invite the other.
  * Neither gets notifications about what the other does, and older ones disappear. The exception is the group `clan_changes` (Step 25), which nobody can turn off: it arrives with `actor: null`.
  * In the Hall of Fame and in war results the other is a "private creator", as a private account is.
  * Clan membership, clan chat and wars stay as they are. Whoever chooses a lineup still sees every sealed entry.
* **Nobody is told:** For the blocked person every endpoint answers as it does for a name or id that doesn't exist. The one who blocked gets `403` `blocked_by_you` for the profile, so that the page can offer to unblock.
* **Clan chat:** The one part that happens in the browser. Messages are sent to the whole clan as before, and `ChatMessageRow` keeps those of blocked people closed behind "Show".
* **Where it lives:** `backend/apps/users/visibility.py` (the rule), `block_services.py`, `models.Block`. **Frontend:** `features/privacy/` (requests), `features/profile/containers/ProfileMenuContainer.tsx`, `features/settings/containers/BlockedAccountsContainer.tsx`.
* **How it works & Security (Interview-Grade):**
  * **One rule:** `not_hidden_q(viewer, field)` filters any query by a link to a user, without a query of its own. `_visibility_q` (Step 12) contains it, so everything that reads posts follows it.
  * **Shared caches hold nothing of it:** The comment page, the first gallery page, Hall of Fame rows and the public profile are cached once for everybody and filtered afterwards (`hidden_user_ids`). If somebody hidden is on a cached comment page, the viewer gets one loaded for them, so pages stay full and the cursors work. The gallery skips pages that end up empty.
  * **Races:** Following and blocking lock both users' rows, in the order of their ids. A follow can't slip in beside a block, and two people who block each other at once can't deadlock.

---

## Step 38: Private Accounts and Follow Requests
* **Endpoints** (session + onboarding, writes also CSRF; only the card is public):
  * `PATCH /api/users/me/profile` with `{ "is_private": bool }`: the switch (Step 8).
  * `GET /api/users/{username}/card`: `{ username, display_name, avatar_url, is_private, is_requested }`. All that somebody who isn't accepted gets of a private account.
  * `POST /api/users/{username}/follow`: asks, if the account is private. `DELETE` withdraws (Step 9).
  * `GET /api/users/me/follow-requests?cursor=` and `GET /api/users/me/followers?cursor=`: `{ items: [{ username, display_name, avatar_url }], next_cursor }`, 20 per page, latest first. Only ever the caller's own.
  * `POST /api/users/me/follow-requests/{username}/accept`, `DELETE /api/users/me/follow-requests/{username}` (decline), `DELETE /api/users/me/followers/{username}` (remove): `204`. Nobody is told of a decline or a removal.
* **Status Codes:** `400` `invalid_cursor`, `401`, `403` `onboarding_required`, `404` `not_found` or `follow_request_not_found` (withdrawn, or answered already)
* **Rules:**
  * Posts and the profile of a private account are for its owner and accepted followers. Its comments on other people's posts stay visible. The Apex and clan war rules for private accounts are unchanged.
  * Going public accepts everybody who waits, in the same transaction. Going private keeps the followers.
  * A block deletes requests in both directions.
* **Where it lives:** `backend/apps/users/follow_services.py`, `models.FollowRequest`, `selectors.py` (lists). **Frontend:** `features/settings/containers/PrivateAccountContainer.tsx`, `features/privacy/hooks/use-followers.ts`, `features/profile/containers/ProfileContainer.tsx`. The notification opens `/settings?section=private`.
* **How it works & Security (Interview-Grade):**
  * **Races:** Asking, answering and blocking lock both users' rows, and the switch writes the owner's. So a request at the moment the account goes public is either accepted with the others or becomes a follow, and two requests at once create one.

---

## Step 39: Report a Person or a Comment
* **Endpoints** (session + CSRF, onboarding required):
  * `POST /api/moderation/person-reports` with `{ "username", "reason", "note"? }`. `reason`: `offensive`, `impersonation`, `politics_religion`, `harassment`, `spam`, `other`.
  * `POST /api/moderation/comment-reports` with `{ "comment_id", "reason", "note"? }`. `reason`: the same without `impersonation`.
* **Status Codes:** `201` `{ "id" }`, `400` `own_report` or `note_too_long` (500 characters), `401`, `403`, `404` `not_found` or `comment_not_found` (also when the reporter can't see it), `409` `already_reported` (an open report of the same), `422`, `429` `too_many_reports` (the limit of Step 17, shared)
* **How it works & Security (Interview-Grade):**
  * **Evidence:** `MemberReport` keeps the comment's text as it was reported (`comment_snapshot`). Editing, deleting or erasing the comment doesn't change it.
  * **Who can be reported:** Only what the reporter can see. Somebody they blocked can still be reported as a person. Somebody who blocked them answers like a name that doesn't exist.
  * **Deciding:** "Moderation → Member reports" in the admin: confirm, dismiss, or confirm and remove the comment, which also confirms the other open reports about it. Nothing happens automatically: no strike, no hold, no change to the trust level.
  * **Who is told:** The reporter gets `report_decided`, without a name. Whoever wrote a removed comment gets `content_removed` with the reason and the way to appeal (`/support`), never that or by whom it was reported. That also holds for comments removed from the comment list in the admin, and for chat messages removed by an admin (Step 32).
* **Where it lives:** `backend/apps/moderation/` (`member_report_services.py`, `models.MemberReport`, `admin.MemberReportAdmin`). **Frontend:** `features/report/` (`ReportSimpleDialogContainer` is shared with clan reports), opened from `ProfileMenuContainer` and `CommentThreadContainer`.

---

## Step 40: Delete an Account
* **Endpoints** (session + CSRF):
  * `POST /api/users/me/deletion` (onboarding required) with `{ "confirm_username" }`: `204`. Hides the account now, to be erased after 30 days, and signs its owner out everywhere.
  * `DELETE /api/users/me/deletion`: `200` with the same body as `GET /api/users/me`. Keeps the account. Works without onboarding, because that is how the account answers meanwhile.
  * `GET /api/users/me` has `erased_from`: the time after which it can't be kept any more, or `null`.
* **Flag:** `account.deletion`, on by default. While it is off, `POST` answers `400` `FEATURE_DISABLED` and Settings has no "Delete account". `DELETE` and the daily task always work, so nobody is stuck.
* **Status Codes:** `400` `username_mismatch`, `401`, `403`, `409` `leads_a_clan` (hand over or disband an active clan first) or `deletion_final` (the 30 days are over), `422`
* **Meanwhile** (`User.deletion_requested_at` is set):
  * Nobody sees the profile, posts, comments, quotes, chat messages, clan seat or name, and comment counts leave it out. Wins in the Hall of Fame and war results stay, without the name. `users/visibility.py` holds the rule, next to the one for blocks, and is applied after reading shared caches.
  * Every session, open tab and popup device of the account ends. `needs_onboarding` is `true`, so each endpoint treats the owner like a visitor, and the website sends them to `/onboarding`, which offers to keep the account.
  * They keep their seat in the clan, can't be made leader and aren't picked for a war. The username stays taken.
* **After the 30 days:** Signing in with Google is refused with `account_deleted` until the daily task has erased the account. After that the same Google account can sign up again.
* **Erasing** (`erase_deleted_accounts_task`, daily at 02:30 UTC; `users/erase_services.py`), in this order:
  1. **Files.** Everything the person uploaded, in both buckets, and every data download. A crest or banner that a clan uses is copied first, to an address without the person's id, and the clan keeps the copy.
  2. **What they did elsewhere.** Soul Shards, poll votes and comments on other people's posts, one post at a time. Each counter is counted again from the rows that are left, and the author's Soul Shards with it. Replies to their comments stay. They also leave the shard sets and logs in Valkey.
  3. **Sessions**, which hold Google's id for them.
  4. **The account**, in one transaction: their clan seat, posts, messages, reports and evidence about them with the copied text, the lines about them in the admin's history, and everything else that hangs on the row.
* **What stays:** Places in the Hall of Fame (rank, numbers and category, without the name, title and picture), war results and votes without the voter, and reports they made about others, without their name.
* **Record of a strike, ban or lock** (`moderation/kept_records.py`, `KeptRecord`): Kept only when the account has an active strike, an Apex ban or is locked by an admin. It holds a keyed hash of the Google account's id, the reasons and dates of the strikes, the end of the ban, and whether it was locked. No name, email or content.
  * **Coming back** with the same Google account: strikes and ban apply to the new account again. A locked person is refused with `account_locked`.
  * **Until:** the last strike or ban runs out, or 2 years (`LOCKED_RECORD_DAYS`) after erasing a locked account. `purge_kept_records_task` (daily at 02:15 UTC) deletes it then.
  * It is written whenever a user row is deleted, in the admin too. An account locked only because its owner is too young leaves none.
* **How it works & Security (Interview-Grade):**
  * **Not `is_active`:** That field means "locked by an admin, or too young". Keeping an account never changes it, so nobody unlocks themselves by deleting and coming back.
  * **Signing out everywhere:** `User.session_version` is part of the hash that Django compares with each session. Raising it refuses all of them at once, without reading the sessions of others.
  * **Races:** Asking locks the clan before the user, like every change of a clan's leader. So nobody is handed a clan while their account goes. Keeping an account is refused from the same moment that the task may take it, and both lock the user.
  * **Going on after a failure:** Steps 1 to 3 can be repeated. An upload's row keeps its keys until the files are gone, and the account goes only after them, so no file is forgotten. An account that fails is logged and tried again the next day, and the others don't wait for it.
  * **Keyed hash:** Google's ids are numbers, so a plain hash could be reversed by trying them. `HMAC-SHA256(ACCOUNT_HASH_SECRET, ...)` can't be without the secret.
* **Env vars:** `ACCOUNT_HASH_SECRET`, by default derived from `DJANGO_SECRET_KEY`. Set a long random value in production before the first account is erased. Changing it makes the existing records useless.
* **Where it lives:** `backend/apps/users/deletion_services.py`, `erase_services.py`, `session_services.py`, `visibility.py`, `adapters.py`; `erase_services.py` in `posts`, `clans`, `wars` and `moderation`; `moderation/kept_records.py`. **Frontend:** `features/settings/containers/SettingsContainer.tsx` ("Danger zone"), `features/auth/components/KeepAccountCard.tsx`.

---

## Step 41: Download My Data
* **Endpoints** (session + onboarding; only ever the caller's own):
  * `POST /api/exports/` (CSRF): `201` with an export. A Celery task builds the ZIP.
  * `GET /api/exports/latest`: the newest export, or `null` before the first one and after it was deleted.
  * `GET /api/exports/{id}/link`: `{ "url" }`, a presigned link to the file that works for 5 minutes. `Cache-Control: no-store`.
  * An export is `{ status: "pending" | "ready" | "failed", created_at, next_request_at, file: { id, size, expires_at } | null }`. `status` is about the newest one. `file` can be downloaded, and may be an earlier one while the newest is being built or after it failed.
* **Status Codes:** `401`, `403`, `404` `export_not_found` (somebody else's, not ready, or gone), `409` `export_in_progress`, `429` `export_too_soon` (one per day; a failed one doesn't count), `503` `export_unavailable` (no private bucket)
* **The ZIP:** `data.json` and `images/`, with every processed image the person uploaded, proofs included. An image whose file is gone is listed in `missing_images`.
* **How it works & Security (Interview-Grade):**
  * **Nothing private of others:** `exports/contents.py` reads only what the person wrote, chose or did. Posts of others are public ids, and people are usernames that the person sees on the website too. Quoted messages, who reported them, report outcomes, strikes and the trust level are left out. So is the slot of a war entry until its war is published (Step 34).
  * **New models:** Every link from a model to a user is in a section or in `LEFT_OUT`, with the reason. A test walks Django's model registry and fails when one is in neither. The same goes for the columns of the account.
  * **Storage:** Only in `R2_PRIVATE_BUCKET`, as `exports/{random id}.zip`. Without that bucket the request fails; the public one is never used.
  * **Failing:** The task is tried four times, then the export is `failed` and can be asked for again. Running it twice writes the same file and tells once.
  * **Deleting:** After `DATA_EXPORT_DAYS` (7), or when a newer one is ready. `purge_exports_task` (hourly) deletes the file first and the row after it, so a failed delete is tried again. Deleting a person only takes their name off the row (`SET_NULL`), so the file's key is never lost.
* **Env vars:** `R2_PRIVATE_BUCKET`.
* **Where it lives:** `backend/apps/exports/`. **Frontend:** `features/settings/containers/DataExportContainer.tsx`, `features/privacy/hooks/use-data-export.ts`.
