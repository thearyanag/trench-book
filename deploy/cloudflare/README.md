# Baglore on Cloudflare

This is a bounded preview deployment of the existing Python collector, card reader
and Node/Chromium/FFmpeg renderer. Use `cf`; no Wrangler configuration is needed.

Deployed preview: https://baglore.agarwalaryan139.workers.dev. The live run verified
fresh Pump/Fomo/CoinGecko ingestion, two Perplexity calls, a ten-card animated
69.4-second export with music, and byte-identical video recovery after destroying
and restarting the VM. Preview access is in ignored owner-only
`.cache/cloudflare/preview-access.txt` at the repository root. The public creation
and sharing flow remains unreleased.

## Runtime and state

- A Worker terminates HTTPS and requires HTTP Basic preview access (`baglore` plus
  the privately provisioned password). This is an operator preview until public
  admission limits and the creation/share flow are complete.
- One fixed Durable Object coordinates the dedicated credential owner's backend.
  Visitors cannot select instance IDs or create extra containers. It starts a
  `standard-2` Linux container on demand and stops it after two idle minutes.
- Durable Object alarms check active jobs every 30 seconds so closing a browser
  does not terminate collection or rendering.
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
- Startup restores saved state with owner-only file permissions. Large video
  files load when requested. An interrupted job keeps its ID and an explicit
  retry outcome; collection can reuse persisted source pages. Retries are
  operator initiated, not an automatic replay of potentially costly requests.
- An export becomes complete only after its film and poster have reached R2.
  Partial frames and render logs are not uploaded or publicly served.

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
cf deploy --secrets-file ../../.cache/cloudflare/worker-secrets.json
```

Run these commands in this directory with a Node version supported by the pinned
`cf` release. The preview password is declared as a Worker secret and must stay
out of source control. The initial `worker-secrets.json` contains `PREVIEW_PASSWORD`
and the six provider environment keys listed by the bootstrap plan. Upload it as
secrets on the first deploy. Later deploys should omit `--secrets-file` to preserve
the server's current secrets. Fomo's rotating renewal jar is private R2 state;
future deployments must preserve it instead of replacing it with an older local
enrollment. Never upload `.env.local` as a build asset or bake it into an image.

Before the initial transfer, `python3 bootstrap.py --plan` prints the exact private
R2 object keys and Worker secret names, without printing any values or changing
cloud resources. `--initial` creates the new bucket and transfers that enrollment;
it requires explicit authorization for these credential payloads and destination.
The preview password is separate from all provider credentials.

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
command. Build credentials authorize deployment; the seven provider/preview
runtime secrets stay on the existing Worker. Do not upload `.env.local`, run the
initial bootstrap, or pass `--secrets-file` during Git-triggered deployments.

## Host verification

Confirm unauthorized requests return 401. Through authenticated requests, verify
health, a source-backed reader, fresh Pump/Fomo/CoinGecko collection and a full
animated export with adaptive audio. Verify video byte ranges and downloads.
`POST /__ops/restart` (same-origin, preview-authenticated, no active jobs) stops
the VM; the next request must restore wraps and job results from R2.

Public creation, immutable redacted share snapshots, per-visitor quotas and a
custom domain are separate release work. Read `DEPLOYMENT_READINESS.md` at the
repository root for those boundaries. A successful build is not a live receipt.
