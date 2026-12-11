# Trenchbook friends-beta release readiness

Release candidate: December 11, 2026. The earlier December 7 audit below is historical and is superseded by this status.

The account-scoped X-login → public sources → generation → saved edition → player → media-export flow is implemented. It preserves frozen card selections and sharing preferences, serves each account's own library, and never defaults a new user to seeded examples. Local verification includes 200 Python tests, the clean-checkout Cloudflare check, Worker authentication/policy tests and a real-provider 20-submission HTTP load test. Four wrap workers share eight CoinGecko request slots and a 500-starts/minute gate; at most 20 unfinished submissions are admitted. The load test completed all 20 curated ten-card editions in 212.7 seconds, with no upstream rate-limit errors. Test accounts and outputs are isolated and excluded from the image.

This release still needs production receipts for: native X login; a fresh private wrap from Pump/Fomo inputs; PNG and adaptive-music MP4 export; saved selections/privacy; and byte-identical data/media recovery after an idle container restart. Production credentials already use native Worker secrets and private R2 enrollment; deployment must preserve them instead of rerunning initial bootstrap. A Git push alone does not prove that the correct container image is running.

Release artifacts and receipts belong under `outputs/trenchbook-release-2026-12-11/` locally, outside Git and the image. Public view-only wrap links remain separate from the friends beta's downloadable images/videos.

---

## Historical December 7 audit

Audited December 7, 2026. Updated with the protected Cloudflare deployment and live verification receipts below.

## Current state

The local reader, direct collectors, generic generation pipeline, Perplexity editing, cached artwork, adaptive soundtrack and portrait MP4 exports work. New generations accept public Pump/Fomo links and an optional Solana wallet; they do not require the Aryan fixture configuration. Generation stages and outcomes are available through the existing ingestion-job API. The graphical creation form is not built.

The local default is `ThreadingHTTPServer` bound to `127.0.0.1:8766`. A password-protected preview is deployed at https://baglore.agarwalaryan139.workers.dev, using the configuration under `deploy/cloudflare/`. It has an explicit HTTPS public origin and private container proxy header. Public self-service is not released. No files are committed and no Git remote is configured at the time of this audit.

## Cloudflare packaging update — December 7, 2026

Workers Paid, Containers access, CLI authentication and R2 account activation were
verified through `cf`. A clean `linux/amd64` image includes Python 3.11, Node 22,
HTTP/2 curl, Chromium, FFmpeg, fonts and timezone data; it runs as UID 1000 and
contains no `.env.local` or enrolled provider session files. The Worker compiles,
generated binding types pass TypeScript checks, and `cf deploy --dry-run` builds
the Worker and container without publishing them.

The preview configuration uses a fixed Durable Object for the dedicated
credential owner, an idle timeout and alarms to keep active jobs alive. A private
R2 binding gateway reached only through a container outbound intercept persists
credential rotation, sources, calculated wraps, artwork, job records and completed
exports. Job IDs survive restarts; interrupted work reports an explicit retry
outcome. This does not claim automatic retry/resumption or high-volume admission.
Public creation, immutable redacted share snapshots and per-visitor quotas remain
release work. See `deploy/cloudflare/README.md` for the implementation boundaries.

**Verified protected deployment:** the user explicitly approved the credential
transfer and preview deployment, and requested static secrets use Cloudflare's
environment rather than an R2 environment file. CoinGecko and Perplexity API keys,
Pump/Fomo bootstrap cookies, their user agents and the preview password are seven
`secret_text` Worker bindings. The Worker passes provider values into the
container environment; diagnostic processes receive them explicitly too.
R2 contains no `.env.local` object and the gateway rejects environment files.
Fomo's rotating session jar persists privately in R2, while its current data
cookie updates process memory. Pump's stored header profile has Cookie and
Authorization values removed, preserving the header order for environment
injection. Future deploys must preserve the newer remote Fomo session.

Worker version: `825c7aea-bf5e-4acf-ada2-94a47bfdc56d`. The live generic run produced
`wrap-71b337c407829ee36360d69986b7484a` with 6 Pump, 17 Fomo and 65 CoinGecko fresh
requests and no source cache hits. Perplexity made two fresh calls and selected
ten chapters. Fomo renewal advanced its stored renewal timestamp and retained
the enrolled account owner. A complete animated 69.4-second, 1080×1920 H.264/AAC
export with adaptive music passed playback range and attachment checks.

The VM was then destroyed through the protected restart operation. Its next
startup restored the wrap, completed ingestion/video job IDs, matching snapshot
and byte-identical exported video from R2. All three providers passed fresh reads
again after restart; Fomo used the restored session in one data request. A fresh
headless browser loaded the actual hosted reader with ten chapters, all three
music arrangements, no script errors and no failed assets.

Receipts are under `outputs/baglore-cloudflare-2026-12-07/`: `deployment.json`,
`hosted-verification.json`, `session-renewal-verification.json`,
`environment-verification.json` and `ui-verification.json`. The fetched film is
`cloud-full-wrap.mp4`. Preview login information stays in owner-only ignored
`.cache/cloudflare/preview-access.txt`; no password or API value is in this report.

The original launch checklist below records the remaining public-launch work;
its process-local job and localhost-only descriptions reflect the earlier audit.
The new runtime changes have focused restart, failed-publication, file-boundary
and public-origin regressions in `tests/test_cloud_storage.py`.

Validation: 158 Python tests and all 11 JavaScript tests pass. The clean Linux
image serves the real wrap and completed a credential-free 12.1-second portrait
H.264/AAC video smoke test with adaptive music, byte-range playback and attachment
download. The smoke container was removed afterward. This short still-card test
is supplemented by the full animated hosted export verified above. Evidence:
`outputs/baglore-cloudflare-2026-12-07/local-smoke.json`.

## Checks performed during this audit

- A fresh generic run resolved the public Pump URL and used six Pump-side requests (including resolution), 18 Fomo-side requests and 65 CoinGecko requests. It used no Codex browser session. Cached replays then generated the same source-backed combination through the HTTP job API with zero new provider requests.
- The final combined candidate pool contains 30 candidates; Perplexity selected ten cards through its two-stage flow. Original demos remain cached and readable.
- Local credential files were checked for existence, owner-only mode and Git exclusion without printing values. `.env.example` was added.
- The runtime dependency audit initially reported one [high-severity Zod advisory](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5), propagated through three dependency entries. The pinned Puppeteer dependency was updated from 25.10.0 to 25.19.0; the subsequent production-dependency audit reported zero vulnerabilities. This is not a claim that an exploit path was demonstrated in Baglore.
- The upgraded renderer completed a full 10-card export from a generically generated wrap, preserving the adaptive soundtrack and animations.
- All 150 regression tests pass. Repeating the completed generic HTTP job reused provider responses and its Perplexity plan with zero new provider/model requests.

## Required before a public self-serve launch

| Area | Evidence in this project | Concrete next step |
| --- | --- | --- |
| Public HTTP runtime | `baglore/ui.py` binds to loopback and uses localhost-only origins. | Package the API behind a production HTTPS server/proxy. Configure one canonical public origin explicitly and preserve origin/Host checks and media Range headers. Add health/readiness endpoints. |
| Runtime dependencies | Python 3.11+, Node 22.19+, pinned Puppeteer, FFmpeg, HTTP/2 curl and Chromium are used. | Build and smoke-test a reproducible runtime with timezone data, fonts and a configured Chromium executable. The music loops are prebuilt assets; separation/model-generation tools are not required in production. |
| Durable generation jobs | `IngestionJobs.jobs` and its executor are process-local. Source caches and completed wrap files persist independently. | Persist job states and retry/resume information, and run a supervised worker. Restarting a server must produce a recoverable outcome for waiting clients instead of losing their job IDs. A single-host persistent job store is sufficient for an initial bounded beta. |
| Persistent data and media | Generated models are under `.cache/wraps`, sources under `.cache/generated-sources`, provider/editorial caches under `.cache`, video results under `.cache/video-exports`, and newly fetched images under `web/assets`. | Mount private persistent storage for state and snapshots; use persistent/public media storage for approved images and exports. Define quotas, cleanup/retention and backups. Keep credential state separate from public media. |
| Server credentials | Local secret and enrolled credential files were verified as `0600`. Fomo renewal persists a rotating cookie jar under `.cache/credentials`. Pump uses a separately enrolled request-header profile. | Provision initial secrets through the host's secret manager and the enrolled files through private storage. Preserve write access for Fomo rotation and its file lock. Test renewal and auth-failure recovery on the deployed host; establish Pump re-enrollment/expiry handling. Do not bake local session files into an image. |
| Public request admission | Per-request provider/page budgets exist and only one collector runs at a time. There is no per-visitor admission or quota system. | Add per-visitor/IP limits, repeated-request coalescing, global provider budgets and bounded queue admission for generation and video jobs. These are cost controls; reading public profiles need not require a wallet signature. |
| Share snapshots | PNG/MP4 export applies amount/handle choices during rendering. Reader selection/privacy preferences are local browser state, and the reader API returns the canonical public model. | Build persistent share views that freeze chosen cards and privacy settings, plus a Make yours entry point. Do not represent a canonical model URL as a redacted share snapshot. |
| Entry flow | The reader currently selects already generated wraps. CLI and backend generation work; missing demo files no longer prevent discovering generated wraps. | Build the input/progress/result screen for public users, including invalid profile, insufficient data, upstream cooldown and credential-unavailable states. A demo deployment can instead expose pre-generated examples while keeping generation operator-only. |
| Release packaging | `.env.example` is now present; secrets and `.cache` are ignored. Public release/remote publication is not done. | Select intentional runtime files and public fixtures/assets, verify no credential/session material is included, commit the project, and add CI for the current regression suite and a reproducible fresh startup. |

## Verification required on the deployed host

1. Generate from real wallet/profile inputs through HTTP, including a profile not present in local fixtures. Confirm owner IDs, explicit wallet scope, canonical dates and no guessed ticker/logo matches.
2. Exercise a sparse/empty account, a losing account, a normal wallet that differs from Pump's wallet, partial follower lists and provider count discrepancies. Unsupported moments must stay absent.
3. Exercise upstream rate limiting, expired access, Fomo renewal, request-budget exhaustion, worker restart and repeated submission. Verify the previous successful wrap remains readable.
4. Run a full video export and a selected-card, hidden-handle/hidden-amount, silent export. Test playback, seeking, attachment download and private/public storage boundaries through the actual HTTPS origin.
5. Measure provider requests, stage latency, model usage, queue wait and render time. Alert on credential failure, throttling, failed jobs, disk growth and export failure; logs must omit secrets.
6. Verify source attribution and the public demo/README against the final hackathon entry. Publish the final submission assets only when requested.

## Known data boundaries to preserve

- CoinGecko wallet-ledger ingestion is validated for one selected Solana wallet. Fomo-native positions can span the supported networks, but they are not a reconciled cross-chain wallet ledger.
- An explicit wallet may differ from the supplied Pump profile's wallet. The generator labels those sources separately, shows wallet-specific identity on wallet cards, and does not merge their inventories or infer a shared human owner.
- Fomo-reported results are never added to calculated wallet profit. Historical Pump call peaks are price observations, not realized earnings.
- Follow lists remain capped/partial. Missing IDs do not prove the absence of a relationship.
- Pump link resolution uses JSON embedded in its public profile page, and both social collectors use verified first-party web contracts. Keep contract monitoring and a clear unavailable state; they are not assumed to be permanent public API guarantees.

## Recommended launch order

Choose the host/public origin and persistent storage layout; package the runtime; add durable jobs and admission limits; provision and test credentials; finish the input/share flow; run the deployed smoke tests; then open the public beta. No cloud resource, domain, deployment, message or social post was created by this audit.
