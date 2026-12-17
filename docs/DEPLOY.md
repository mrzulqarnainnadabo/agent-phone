# Deploy Agent Phone

This guide describes the existing hosting layout. **Do not deploy this development branch until the owner has explicitly approved the deployment and configured the new session secrets.**

## Security pre-flight

The personal-operations branch replaces the permanent browser-visible bearer token with password login and short-lived signed sessions.

Required backend environment variables:

- `APP_LOGIN_PASSWORD`: a unique owner password of at least 12 characters.
- `SESSION_SECRET`: at least 32 random bytes, generated with `openssl rand -hex 32`.
- `SESSION_TTL_SECONDS`: optional; defaults to 28,800 seconds (8 hours).
- `MODEL_API_KEY`: optional for non-AI workspace features; required for real model replies.
- `MODEL_API_BASE_URL`: defaults to `https://api.openai.com/v1`.
- `DEFAULT_MODEL`: defaults to `gpt-4o-mini`.
- `MODEL_MAX_TOKENS`: defaults to 1,024 output tokens per model call.
- `MODEL_DAILY_CALL_LIMIT`: defaults to 60 model calls per UTC day, including tool-call rounds.
- `APP_ENV=production`.
- `CORS_ORIGINS`: exact trusted frontend origin(s), for example `https://agent-phone.netlify.app`; production startup fails if this is empty.
- `DATA_DIR`: persistent SQLite directory.
- `GITHUB_TOKEN`: optional fine-grained GitHub token with read-only repository metadata, contents, pull requests, and Actions permissions.
- `GITHUB_ALLOWED_REPOS`: comma-separated exact `owner/repository` allowlist. Leave empty to disable GitHub inspection.

Never put `APP_LOGIN_PASSWORD`, `SESSION_SECRET`, `GITHUB_TOKEN`, or a model API key in a `NEXT_PUBLIC_*` variable or frontend build argument. Give the GitHub token read-only scopes and restrict it to the exact repositories in the allowlist.

Frontend environment:

- `NEXT_PUBLIC_API_URL`: public HTTPS URL of the FastAPI service.

There is no frontend authentication-token environment variable. The owner signs in through the app; the browser receives an expiring session token and stores it in the current browser session.

## Existing Railway + Netlify layout

### 1. Backend API

If/when deployment is approved:

1. Use the existing API service; do not provision a new hosting product.
2. Keep the persistent volume mounted at `/data` and set `DATA_DIR=/data`.
3. Set `APP_LOGIN_PASSWORD` and `SESSION_SECRET` in the hosting provider's server-side environment settings.
4. Set `SESSION_TTL_SECONDS=28800` unless a different session duration is deliberately chosen.
5. Keep `MODEL_API_KEY` server-side only.
6. Confirm HTTPS is enabled.
7. Verify `/health` and `/ready`.

### 2. Frontend PWA

The frontend needs only:

```text
NEXT_PUBLIC_API_URL=https://YOUR-API-URL
```

Do not add an API bearer token to Netlify or any `NEXT_PUBLIC_*` variable. Rebuild the frontend after changing the API URL because Next.js public environment variables are baked in at build time.

### 3. Phone sign-in

1. Open the PWA URL.
2. Enter the owner password configured on the API service.
3. The API issues an expiring signed session.
4. Sign out when finished; sessions also expire automatically.

## Local Docker Compose

1. Copy `.env.example` to `.env`.
2. Set a unique `APP_LOGIN_PASSWORD`.
3. Generate `SESSION_SECRET` with `openssl rand -hex 32`.
4. Optionally set `MODEL_API_KEY` for real AI replies.
5. Set `NEXT_PUBLIC_API_URL=http://localhost:8000`.
6. Run:

```bash
docker compose up --build
```

The default placeholder values intentionally do not permit login. Configure real secrets before use.

## Smoke-test checklist

- Owner login succeeds with the configured password.
- Incorrect passwords are rejected and repeated failures are rate-limited.
- Protected API routes reject missing, malformed, and expired sessions.
- Session tokens are not embedded in the frontend bundle.
- Create a project, create a task, save a checkpoint, reload, and confirm records persist.
- Restart the API and confirm SQLite data remains on the persistent volume.
- Confirm no deployment or external write action is enabled by CI.

## Existing deployment compatibility

The current `main` branch still uses the previous bearer-token contract. This branch changes the API authentication contract. Do not merge or deploy it until the new backend environment variables are configured and the frontend/API pair are deployed together under an approved change window.

Production deployment, credential changes, and merging to `main` remain separate approval decisions.

### Coordinated cutover sequence

The old and new authentication contracts do not run side by side. The old frontend cannot sign in to the new API, and the new frontend cannot sign in to the old API. Expect a short sign-in outage during the switch and do it when the owner does not need the app.

1. Confirm the backup from the previous section exists and is readable.
2. Set the backend variables on the existing API service: `APP_LOGIN_PASSWORD`, `SESSION_SECRET`, `SESSION_TTL_SECONDS`, `APP_ENV=production`, `CORS_ORIGINS`, and `DATA_DIR`. Keep `CORS_ORIGINS` exact. It must contain the production PWA origin, for example `https://agent-phone.netlify.app`. If a second Netlify site serves the same repo, list only the origin(s) that must stay trusted.
3. Deploy the API and wait for `/health` and `/ready` to return 200. Startup runs `init_db()` and changes legacy pending approvals to `expired`.
4. Immediately deploy the frontend build from the same release commit. Confirm the build uses the intended `NEXT_PUBLIC_API_URL`; changing it later needs another build.
5. Sign in, create one test project and task, reload to confirm persistence, then check logout and session expiry.

Netlify deploy previews are not covered by the production `CORS_ORIGINS` list. They also bake the site-level `NEXT_PUBLIC_API_URL` at build time. Do not point deploy previews at the production API; use an isolated preview API and a preview-scoped `NEXT_PUBLIC_API_URL` value for any preview that needs sign-in or data tests.

### Rollback

If sign-in, data access, or the API health check fails after the cutover:

1. Stop the API service.
2. Restore the previous API deploy and the previous frontend deploy, or roll the frontend back after the API rollback so the old pair is active again.
3. If the database must return to its pre-cutover state, restore the backup files into `DATA_DIR` as described below. This also restores legacy pending approvals that the new startup migration marked `expired`.
4. Start the API and confirm `/ready`, then test sign-in on the previous frontend contract.

The new tables and columns are additive, but the legacy pending-approval status change is not reversible without the backup. Keep the backup until the new pair has been verified.

## Database migration, backup, and recovery

`init_db()` runs at API startup and is safe to run repeatedly. It adds missing columns, creates missing tables and indexes, and enables SQLite WAL mode once. WAL mode is a persistent database setting; connections use a 5-second busy timeout for concurrent writes.

Before deploying this branch over an existing database:

1. Stop API writes or wait for an idle time.
2. Back up the whole `DATA_DIR`: copy `agent_phone.db`, plus `agent_phone.db-wal` and `agent_phone.db-shm` if they exist, or use `sqlite3 agent_phone.db ".backup 'agent_phone.backup.db'"`.
3. Keep the backup until sign-in, approvals, workspace records, and chat history have been checked.

Legacy approval behaviour:

- Existing approval rows get new payload-hash and expiry columns.
- A legacy `pending` approval has no verifiable payload hash. Migration marks it `expired` with a note that asks the owner to create a new proposal. It cannot be approved.
- Already-decided legacy approvals keep their decision and receive a computed hash and expiry.
- New approvals bind an immutable JSON payload hash and expire after the configured TTL (24 hours by default). Approval consumption stays single-use and atomic.

Recovery:

1. Stop the API service.
2. Restore the backed-up database files into `DATA_DIR`.
3. Remove leftover `-wal` and `-shm` files only when they are not part of the backup.
4. Start the API and check `/ready`, sign-in, and read access.

## Residual session-storage risk

The browser stores the signed session token in `sessionStorage`. This is not risk-free. A script injection that runs in the page origin could read the token until it expires or the owner signs out. The nonce Content Security Policy, strict URL validation, and lack of raw HTML rendering reduce this exposure, but they do not eliminate it.

An HttpOnly cookie would stop page scripts from reading the token. It is not a small change for the current separate Netlify frontend and API origin: it needs `SameSite=None; Secure` cross-site cookies, credentialed CORS with an exact origin (no wildcard), CSRF tokens or origin checks on state-changing routes, and a compatible logout flow. Do not switch authentication to cookies without that migration plan and a paired frontend/API release. Keep `SESSION_TTL_SECONDS` short until then.
