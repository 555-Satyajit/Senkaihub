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
  * **Onboarding Gate:** If `200 OK` returns `onboarding_completed: false`, `OnboardingGuard` redirects to `/onboarding` so no user can bypass username/terms setup by typing `/feed` in the URL bar.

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
* **Endpoint:** `POST /api/v1/users/me/onboarding`
* **Payload (`OnboardingIn`):** `{ "username": "...", "avatar_url": "...", "accept_terms": true }`
* **Status Codes:**
  * `200 OK` (saved, returns updated `MeOut`)
  * `400 Bad Request` (invalid input / terms not accepted / blocked term)
  * `401 Unauthorized` (missing/expired `sessionid` or invalid `X-CSRFToken`)
  * `409 Conflict` (username already taken)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`complete_onboarding`), `backend/apps/users/services.py` (`complete_onboarding`), `backend/apps/users/migrations/0002_onboarding_fields.py`
  * **Frontend:** `frontend/src/app/onboarding/page.tsx`, `frontend/src/features/auth/containers/OnboardingContainer.tsx`, `frontend/src/features/auth/components/OnboardingForm.tsx`, `frontend/src/features/auth/model/onboarding-schema.ts` (Zod validation), `frontend/src/features/auth/hooks/use-complete-onboarding.ts`
* **How it works & Security (Interview-Grade):**
  * **Never trust client validation:** Frontend validates with Zod (`onboarding-schema.ts`) for instant UX, **and** Django re-validates everything in `services.complete_onboarding` (because an attacker can bypass the UI and send raw `curl` requests).
  * **Race condition & `409 Conflict`:** Even if `username-availability` returned `available: true` 1 second ago, two users might submit the same username at the exact same millisecond. PostgreSQL's `UNIQUE` constraint catches this, and Django returns **`409 Conflict`** (resource already exists) instead of `400 Bad Request` (malformed input).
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
backend\.venv\Scripts\python.exe backend\manage.py runserver 0.0.0.0:8000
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
  * `200 OK` (returns `ProfileOut`: `username`, `display_name`, `bio`, `avatar_url`, `banner_url`, `is_private`, `shards_earned`, `followers_count`, `following_count`, `is_following`, `date_joined`)
  * `403 Forbidden` (profile has `is_private=True` and viewer is not the owner)
  * `404 Not Found` (username does not exist)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`get_profile`, `auth=None`), `backend/apps/users/schemas.py` (`ProfileOut`), `backend/apps/users/models.py` (`User`, `Follow`)
  * **Frontend:** `frontend/src/app/profile/[username]/page.tsx`, `frontend/src/features/profile/api/profile-api.ts` (`fetchProfile`), `frontend/src/features/profile/hooks/use-profile.ts` (`useProfile`), `frontend/src/features/profile/containers/ProfileContainer.tsx`
* **How it works & Security (Interview-Grade):**
  * **Cache-Aside with Valkey (`TTL = 300s`):** `get_profile` checks `cache.get("profile:{username}")` first. On cache miss, it queries PostgreSQL and stores the profile in Valkey with a 5-minute TTL (required because Valkey runs `volatile-lru`).
  * **Why `email` is never in `ProfileOut`:** Public profile endpoints must never leak private PII like `email`. Only `/api/users/me` (`MeOut`) returns `email` to the authenticated owner.
  * **Privacy Gate (`403`):** Even when cached, `get_profile` checks `profile["is_private"]` against `request.user.id` so private profiles are blocked for everyone except the owner.

---

## Step 8: Update Own Profile
* **Endpoint:** `PATCH /api/users/me/profile`
* **Payload (`ProfileUpdateIn`):** `{ "display_name"?: "...", "bio"?: "...", "avatar_url"?: "...", "banner_url"?: "...", "is_private"?: bool }`
* **Status Codes:**
  * `200 OK` (returns updated `ProfileOut`)
  * `401 Unauthorized` (missing/expired `sessionid` or invalid `X-CSRFToken`)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`update_profile`, `auth=django_auth`), `backend/apps/users/schemas.py` (`ProfileUpdateIn`), `backend/apps/users/migrations/0003_profile_fields.py`, `0004_shards_earned.py`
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
  * `204 No Content` (followed / unfollowed)
  * `400 Bad Request` (cannot follow yourself)
  * `401 Unauthorized` (not logged in)
  * `404 Not Found` (target username does not exist)
* **Where it lives:**
  * **Backend:** `backend/apps/users/api.py` (`follow_user`, `unfollow_user`), `backend/apps/users/models.py` (`Follow` with `UniqueConstraint(fields=["follower", "following"])`), `backend/apps/users/migrations/0005_follow_model.py`
  * **Frontend:** `frontend/src/features/profile/api/profile-api.ts` (`followUser`, `unfollowUser`), `frontend/src/features/profile/hooks/use-profile.ts` (`useFollowUser`, `useUnfollowUser`), `frontend/src/features/profile/components/ProfileHeaderCard.tsx`
* **How it works & Security (Interview-Grade):**
  * **Idempotency & Race Conditions:** `Follow.objects.get_or_create(...)` paired with PostgreSQL's `UniqueConstraint(follower, following)` prevents duplicate follow rows even if a user double-clicks.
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
  * Start: `201 Created` (returns `{ id, upload_url, headers, expires_in }`), `400` (`unsupported_type`, `file_too_large`), `401`, `429` (`too_many_uploads`, 20 per hour)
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
  * **Cleanup:** Replacing an uploaded banner deletes its file after the transaction commits. Unsaved ready uploads are deleted when the user starts a new upload. If an R2 delete of a `banners/` file fails, the row stays `discarded` with its `result_key` set and Celery beat's hourly `purge_discarded_banners_task` retries it (`CELERY_BEAT_SCHEDULE`, so beat must be running). Uploads stuck in `pending` for 10 minutes after starting, or in `processing` for 2 minutes after confirming (e.g. no worker running), are marked `failed` (`timed_out`) on the next status check and their original is deleted. An R2 lifecycle rule on the `uploads/` prefix removes abandoned originals after a day. Media uploads can't be deleted from the Django admin, since that would leave their R2 files behind.
  * **Retries & Idempotency:** The task retries R2 network errors up to 3 times with backoff, then marks the upload `failed`. Confirming twice queues one task. If the broker is unreachable when queueing, the upload goes back to `pending`; the frontend's status poll sees that and confirms again. A task delivered twice never deletes the banner the other delivery made ready.
  * **Image Handling:** Malformed EXIF is reported as `invalid_image`. CMYK images with an ICC profile are converted to sRGB through it and saved with an sRGB profile; RGB profiles are kept, and profiles that don't describe RGB output are dropped.
  * **Media Base URL:** `NEXT_PUBLIC_MEDIA_BASE_URL` may include a path (e.g. `https://cdn.example.com/media`); the Next.js image allowlist becomes `<path>/banners/**`.

---

## Step 11: Create Post, Media Upload & Categories
* **Endpoints:**
  * Categories: `GET /api/posts/categories`
  * Upload post image: `POST /api/media/post-image` (`multipart/form-data` with `file`)
  * Create post: `POST /api/posts/` with `{ "title", "caption", "category_slug", "clan_name", "image_url", "is_spoiler", "spoiler_threshold", "poll_options", "poll_duration" }` (optional `Idempotency-Key` header)
* **Status Codes:**
  * Categories: `200 OK` (returns `list[PostCategoryOut]`)
  * Upload post image: `201 Created` (`{ "url": "<R2_PUBLIC_BASE_URL>/posts/<user_id>/<uuid>.webp" }`), `400` (empty/oversized >10 MB or unsupported image), `401`
  * Create post: `201 Created` (returns `PostOut` with `public_id` `uuid.uuid4`, `poll_options`, `created_at`), `400` (invalid/inactive category or non-R2 `image_url`), `401`, `403` (missing/invalid CSRF), `422` (empty title, >2000 char caption, missing `spoiler_threshold` when `is_spoiler=true`, or invalid poll options)
* **Where it lives:**
  * **Backend:** `backend/apps/posts/` (`models.py` defines `PostCategory`, `Post`, `PollOption`; `admin.py` registers `PostCategory` & `Post` in Unfold; `selectors.py` caches active categories; `services.py` runs `create_post` inside `transaction.atomic()`; `api.py` handles `Idempotency-Key`), `backend/apps/media/api.py` (`upload_post_image`)
  * **Frontend:** `frontend/src/features/create-post/api/create-post-api.ts` (`fetchPostCategories`, `uploadPostImage`, `createPost`), `frontend/src/features/create-post/containers/CreatePostContainer.tsx`
* **How it works & Security (Interview-Grade):**
  * **Admin-Configured Categories & Valkey Cache:** `PostCategory` rows are managed in Django Admin (Unfold) with `is_active` and `order`, and served via `GET /api/posts/categories`. Results are cached in Valkey (`posts:active_categories`, 5 min TTL); saving or deleting a category in Admin immediately deletes the cache key so changes appear without waiting for expiry.
  * **Image Compression & R2 Storage:** `POST /api/media/post-image` reads the uploaded file (capped at 10 MB), opens it with Pillow, applies EXIF orientation (`ImageOps.exif_transpose`), converts non-RGB/RGBA modes to RGB, downscales images wider than 1600 px using Lanczos resampling, and encodes to WebP (quality 85). The result is stored in Cloudflare R2 at `posts/<user_id>/<uuid>.webp` with `Cache-Control: public, max-age=31536000, immutable`. `create_post` validates that any non-empty `image_url` starts with `R2_PUBLIC_BASE_URL`, rejecting arbitrary external URLs.
  * **ACID Atomicity & Idempotency:** `create_post` wraps `Post.objects.create` and `PollOption.objects.bulk_create` inside `transaction.atomic()` so a post and its poll options never partially save. Clients send a per-submit `Idempotency-Key` header (`crypto.randomUUID()`), which `create_post_endpoint` caches in Valkey (`posts:idem:<user_id>:<key>`, 60s TTL) so double-clicks or network retries return the original `201` response without creating duplicate rows.
  * **Validation & Edge Cases:** `title` is required (trimmed, 1–120 chars) and `public_id` is generated via `uuid.uuid4`. At least one of `caption` (<= 2000 chars), `image_url`, or `poll_options` must be non-empty. `clan_name` is nullable (`""` = Public Feed). Polls require 2–4 unique non-empty options (<= 80 chars each) and a duration in `{"1 day", "3 days", "7 days"}`. When `is_spoiler=true`, `spoiler_threshold` is required (<= 60 chars); otherwise it is cleared to `""`.


---

## Step 12: Feed, Soul Shards, Polls & Comments
* **Endpoints:**
  * Feed: `GET /api/posts/?cursor=<ts|id>&category_slug=<slug>&clan_name=<name>&limit=10`
  * Post detail: `GET /api/posts/{public_id}`
  * Toggle Soul Shard: `POST /api/posts/{public_id}/shard`
  * Vote on poll: `POST /api/posts/{public_id}/vote` with `{ "option_id": <int> }`
  * Toggle bookmark: `POST /api/posts/{public_id}/bookmark`
  * List comments (cursor-paginated): `GET /api/posts/{public_id}/comments?cursor=<token>&limit=20`
  * Add comment / WhatsApp-style reply: `POST /api/posts/{public_id}/comments` (optional `Idempotency-Key: <uuid>` header) with `{ "content": "<1..1000 chars>", "reply_to_id": <int|null> }`
  * Edit comment: `PATCH /api/posts/comments/{comment_id}` with `{ "content": "<1..1000 chars>" }`
  * Soft-delete comment (tombstone): `DELETE /api/posts/comments/{comment_id}` -> `204 No Content`
  * Toggle comment Soul Shard: `POST /api/posts/comments/{comment_id}/shard` -> `{ "sharded": bool, "likes_count": int }`
  * Record post view (24h deduplicated): `POST /api/posts/{public_id}/view` -> `204 No Content`
  * Edit post (author-only): `PATCH /api/posts/{public_id}` with `{ "title"?: str, "caption"?: str, "is_spoiler"?: bool }`
  * Delete post (author-only): `DELETE /api/posts/{public_id}` -> `204 No Content`
* **Status Codes:**
  * Feed: `200 OK` (`{ items, next_cursor }`), `400` (invalid cursor)
  * Post detail: `200 OK` (`PostDetailOut`), `404` (not found or private-account post viewed by non-follower)
  * Interactions (`shard`, `vote`, `bookmark`, `comments`): `200 OK` (`201 Created` for comments), `401` (unauthenticated), `404` (hidden/missing post or poll option), `422` (empty or >1000 char comment)
* **Where it lives:**
  * **Backend:** `backend/apps/posts/` (`models.py` adds `SoulShard`, `PollVote`, `PostBookmark`, `PostComment`; `selectors.py` handles cursor pagination, zero-N+1 queries, and private-account filtering; `services.py` handles atomic `F()` counter updates; `api.py` exposes the endpoints)
  * **Frontend:** `frontend/src/features/feed/api/feed-api.ts`, `frontend/src/features/feed/hooks/useInfiniteFeed.ts`, `frontend/src/features/feed/components/FeedPostCard.tsx`
* **How it works & Security (Interview-Grade):**
  * **Cursor Pagination & Zero N+1:** `list_feed_posts` paginates by `(created_at, id)` instead of `OFFSET` so deep scrolling stays fast and new posts never shift pages. It uses `select_related("author", "category")` + `prefetch_related("poll_options")` and batch-queries `SoulShard`, `PostBookmark`, and `PollVote` for the viewer in 3 flat `IN` queries.
  * **Private Account Visibility:** Posts from `author.is_private=True` are filtered out for anonymous users and non-followers on both `GET /api/posts/` and `GET /api/posts/{public_id}` (returning `404` instead of `403` to avoid leaking existence).
  * **ACID Counters & Concurrency:** `SoulShard`, `PollVote`, and `PostBookmark` enforce `UniqueConstraint(post, user)` at the database level. `toggle_soul_shard`, `vote_poll` (`select_for_update()`), and `add_comment` update `likes_count`, `votes_count`, and `comments_count` atomically with `F() + 1` / `F() - 1` inside `transaction.atomic()`.
