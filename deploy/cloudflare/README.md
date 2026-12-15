# Trenchbook on Cloudflare

This friends-beta release uses the existing Python collectors, account-scoped
creation flow and a resvg, Skia and FFmpeg renderer with Chromium fallback. Use `cf` for this project.

Site: https://trenchbook.fun. The earlier operator preview verified
fresh Pump/Fomo/CoinGecko ingestion, two Perplexity calls, a ten-card animated
69.4-second export with music, and byte-identical video recovery after destroying
and restarting the VM. Production uses Clerk X login. This release enables
authenticated profile/wallet submission, private saved editions and media export.
Verify these paths and persistence on the deployed version before inviting users.

## Runtime and state

- A Worker terminates HTTPS and validates Clerk production session tokens for
  API requests. The sign-in shell is public. Shared Basic credentials cannot
  authenticate. Ingestion and `/__ops/*` require an explicit admin user ID.
- The Worker serves the public cover and class HTML and the versioned social
  image directly. Link previews can load while the Python container is asleep.
  Other HTML, JavaScript, CSS, artwork and audio are served from the container
  alongside the app APIs. Keep the image import and path in `src/index.ts`
  aligned with the image URLs in `web/index.html` when changing the preview.
- One fixed Durable Object coordinates the dedicated credential owner's backend.
  Visitors cannot select instance IDs or create extra containers. It starts a
  Linux container with 4 vCPUs, 6 GiB of RAM and 12 GB of disk on demand
  and stops it after two idle minutes.
- Durable Object alarms check active jobs every 30 seconds so closing a browser
  does not terminate collection or rendering.
- Container labels include a compact fingerprint of the invoking Worker's version
  ID, passed through the trusted proxy from the native version metadata binding.
  Label names stay within 16 bytes. An idle VM from another release is replaced even when runtime
  image aliases match. Active or unknown job state defers replacement. `/health`
  reports the version received by the running Python process, so a successful
  Worker build can be checked against the actual backend release.
- R2 bucket `baglore-state` is private. The container reaches its Worker binding
  through `http://baglore.storage`, an outbound intercept with no public route or
  Cloudflare API credential inside the image.
- The R2 `state/v1/` prefix holds enrolled provider state, calculated wraps,
  provider/editorial caches, artwork, job records and finished exports. Writes
  acknowledge R2 before publishing replacement JSON locally. Fomo's rotating
  cookie jar persists. Its current data cookie updates process memory.
- Static API keys and bootstrap cookies are encrypted Worker secrets passed into
  the container environment at startup. No `.env.local` object is stored in R2;
  the file gateway rejects that path. Pump's persisted header profile excludes
  Cookie and Authorization values, which are supplied by the environment.
- Startup checks each page of R2 paths before downloading up to eight files
  at a time. The server waits for all pages to finish, and restored files
  retain owner-only permissions. Films and posters load on demand.
  An interrupted job keeps its ID and an explicit
  retry outcome; collection can reuse persisted source pages. Retries are
  operator initiated, not an automatic replay of potentially costly requests.
- An export becomes complete only after its film and poster have reached R2.
  Partial frames and render logs are not uploaded or publicly served.
- When a signed-in reader reaches chapter three, the app can prepare a private
  MP4 if one of four video workers is idle. Up to 20 videos can be active or
  queued, with waiting slots reserved for manual requests. Chromium fallbacks
  run one at a time to limit peak memory. An automatic render counts toward the daily
  limit of five and leaves the last slot for manual use. The server deduplicates
  matching requests and allows one automatic attempt per saved edition and
  renderer revision. Changing the selection or sound settings keeps the manual
  export available for the new version.
- The native renderer preserves animation timestamps at 30 fps and uses variable
  frame duration for stills. The backend checks the final tracks with ffprobe.
  Unsupported scenes, render errors or invalid timing retry with Chromium under
  the same job ID. The completed job records the engine used.

## Trenchbook analytics

Open [Workers Observability](https://dash.cloudflare.com/?to=/:account/workers-and-pages/observability)
and choose Queries. The saved views are **Trenchbook · Activity**, **Trenchbook · Traffic sources**
and **Trenchbook · Screen sizes**. The domain Traffic tab covers network requests separately.

- Activity counts events. A page view is one visible browser document load, excluding
  authentication callbacks. Reloads count again. Browser events may be blocked.
- The Worker counts saved creation jobs at queued and terminal status writes. This
  includes jobs that finish after a visitor leaves. Polling adds no events.
- A recap view counts a visible entry into the summary. Share clicks measure intent.
  A download counts after the browser receives the full file and initiates the save.
  Previews and automatic rendering are excluded.
- To rebuild a query, filter Workers Logs by `$workers.scriptName = baglore` and
  `tbAnalytics = v1`. Count by `tbEvent`. For source or screen breakdowns filter by
  `tbEvent = page_view` and group by `tbSource` or `tbScreen` instead.
  The screen cutoff is 760 CSS pixels. The events use only fixed labels and have
  no user or wallet identifiers. Structured logs are retained without head sampling.
  Automatic invocation logs are off and tracing stays at 5%.

## Build and deploy

Docker must be running to build the image; the deployed service runs entirely on
Cloudflare. The image targets `linux/amd64` and excludes `.env.local`, credential
state, raw outputs, research prototypes and local caches.

```sh
npm ci
cf workers types
npm run check
npm test
cf deploy --dry-run
cf deploy
```

Run these commands in this directory with a Node version supported by the pinned
`cf` release. Provision the six provider secrets and `CLERK_SECRET_KEY` on the
Worker before an initial deployment. The Clerk secret must belong to the production
instance whose publishable key is declared in the config; local development uses
a separate key in `.dev.vars`. Ordinary deploys preserve the current Worker secrets.
Fomo's rotating renewal jar is private R2 state;
future deployments must preserve it instead of replacing it with an older local
enrollment. Never upload `.env.local` as a build asset or bake it into an image.

Before the initial transfer, `python3 bootstrap.py --plan` prints the exact private
R2 object keys and Worker secret names, without printing any values or changing
cloud resources. `--initial` creates the new bucket and transfers that enrollment;
it requires explicit authorization for these credential payloads and destination.
The legacy bootstrap preview password is no longer used by the authentication gateway.

## Git-triggered deployment

The existing `baglore` Worker is connected to `thearyanag/trench-book`, with
production branch `main`. Workers Builds triggers on pushes to that branch.
Local commits must be pushed before Cloudflare receives them. The build runs on
Cloudflare, including the Docker image build.

Use repository root `/` so both `deploy/cloudflare/cloudflare.config.ts` and the
root Dockerfile/build context remain inside the checkout. The root `.node-version`
pins the Node release needed by the `cf` CLI.

- Build command: `npm ci && npm --prefix deploy/cloudflare ci && npm run check:cloudflare`
- Deploy command: `npm run deploy:cloudflare`
- Non-production branch deployments: disabled for this container-backed Worker.
- Build caching: enabled.

The check script validates Python syntax, self-contained cloud/runtime tests,
JavaScript syntax, Worker binding types and Worker policy tests. The full local
suite also uses ignored historical datasets, so it is not the clean-checkout CI
command. Build credentials authorize deployment; provider and Clerk
runtime secrets stay on the existing Worker. Do not upload `.env.local`, run the
initial bootstrap, or pass `--secrets-file` during Git-triggered deployments.

## Host verification

Confirm `/api/auth/config` names the production Clerk origin and reports
`development: false`; signed-out API requests must return 401 without a Basic
challenge. Through Clerk-authenticated requests, verify
health, a source-backed reader, fresh Pump/Fomo/CoinGecko collection and a full
animated export with adaptive audio. Verify video byte ranges and downloads.
`POST /__ops/restart` (same-origin, Clerk admin, no active jobs) stops
the VM; the next request must restore wraps and job results from R2.

The release adds account-scoped creation, frozen private editions and
per-account quotas through `USER_GENERATION_ENABLED=1`.
Public redacted share snapshots remain separate release work. Read
`DEPLOYMENT_READINESS.md` at the repository root for the earlier deployment
boundaries. A successful build is not a live receipt.

## Clerk X login in development

The selected Clerk application is `trench book` (`app_3N9NZufuG7EFnkDunWiJQR4LOq6`).
Its development and production instances have X OAuth enabled. The default
Cloudflare mode uses production keys; `auth-development` uses the development
instance and a loopback backend.

From the repository root, start the existing Python reader:

```sh
python3 -m baglore.ui --port 8766
```

In a second terminal, run:

```sh
cd deploy/cloudflare
npx -y clerk@latest env pull --app app_3N9NZufuG7EFnkDunWiJQR4LOq6 --instance dev --file .dev.vars
chmod 600 .dev.vars
npm run dev:auth
```

Open `http://localhost:8787`. The Worker serves the sign-in shell, validates Clerk
session tokens, and proxies authenticated APIs to the loopback Python reader.
This mode does not start Docker or use production collector credentials. Keep
the reader bound to its default `127.0.0.1`; it is not an authenticated public
server. `.dev.vars` is Git-ignored and contains the server-side Clerk secret;
the browser receives only the publishable key. The CLI's root `doctor` may warn
about `.env.local` because it does not discover this Worker's `.dev.vars` file.

Signed-in users land on the source form, submit public Fomo/Pump profiles or a
Solana wallet, and follow their own generation job into a private saved edition.
**My Trenchbook** shows only that Clerk account's saved editions and exports.
Legacy operator ingestion and `/__ops/*` remain admin-only; consumer generation
does not grant admin access. The local loopback proxy strips authentication
credentials and overwrites requester headers before forwarding to Python.

Port 8766 redirects browser entry to `http://localhost:8787` by default. For an
explicit developer-only review of the shared seeded library, start Python with
`--standalone-preview` instead. Never expose that mode as the public app.

On December 11, the rejected local X authorization was traced to custom OAuth
credentials on the development connection. Clearing only its `client_id` and
`client_secret` overrides restored Clerk's built-in shared development credentials
and callback. The normal X consent screen now opens. The user must still accept
that consent before the complete callback and signed-in creation flow can be
verified. Production keeps its separate X client and callback unchanged.

`trenchbook.fun` is now attached to the existing `baglore` Worker as a Custom
Domain. The domain serves HTTPS through the Clerk authentication gateway. The
mapping is also declared in `cloudflare.config.ts` for subsequent deployments.
It was applied separately with `cf workers triggers deploy --prebuilt`, without
replacing Worker code or rebuilding the container.

Clerk's production instance (`ins_3N9elHoZdOyqvO1KzULijKmxeiN`) uses this domain.
Its frontend, accounts and email DNS records are configured in Cloudflare;
Clerk CNAMEs must remain DNS-only. Check production verification with
`npx -y clerk@latest deploy status --mode agent`.

`CLERK_SECRET_KEY` is an encrypted Cloudflare Worker secret. The production
publishable key and authorized origin are declared in the config. Nobody is an
admin by default: after the owner signs up in production, enroll the verified
production user ID in `CLERK_ADMIN_USER_IDS`. Development and production user IDs
are separate. Production keys must not replace local development keys.
