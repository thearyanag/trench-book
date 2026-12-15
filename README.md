# Trenchbook

Trenchbook is hosted at [trenchbook.fun](https://trenchbook.fun/) on Cloudflare. See [Cloudflare setup](deploy/cloudflare/README.md) and [release readiness](DEPLOYMENT_READINESS.md) for runtime, secret handling and verification boundaries. Static provider keys and bootstrap cookies use Cloudflare Worker secrets; rotating Fomo state and generated media use private R2 storage.

Trading stories from public wallet data, with a responsive card reader, image export, and evidence-gated calculations. The backend uses Python 3.11+ and the standard library, plus system curl with HTTP/2 and gzip support for the Pump web API. Editorial generation also requires Node.js 18+ to read wording from the production card renderer. The frontend has no build step or package dependencies.

## Card UI

```sh
python3 -m baglore.ui --port 8766
```

Also start `npm run dev:auth` in `deploy/cloudflare`, then open [the local app](http://localhost:8787/). The home page opens the Class of 2026 yearbook. Visitors can browse `/class` and individual `/class/:handle` portraits before signing in. **Create my card** leads to X sign-in and `/create`, where a single paste accepts one Fomo profile, one Pump profile and one Solana address. The first slot in the book shows real job progress and changes to **Play my year** once a saved edition is ready. **My Trenchbook** lists private editions and downloads. Port 8766 redirects browser entry to the Clerk gateway and requires a forwarded verified identity for personal APIs.

For an intentionally unauthenticated developer review, use `python3 -m baglore.ui --port 8766 --standalone-preview`. Only that explicit mode uses the shared `local-preview` account and its seeded examples. Keep it bound to loopback; it is not the consumer entry point.

### Local friends-beta flow

The story in `web/journey.js` ends on the selected recap at `/watch/:edition#summary`. Earlier `/finale/:edition`, `/share/:edition` and image export links lead there too. `/my` opens saved editions and downloads, and `/export/:job` returns to the recap for that saved video. Progress is read from backend stages; no result cards appear while queued. Invalid sources, insufficient history, interrupted jobs, provider access failures, editorial rejection and export failure have recovery paths.

Desktop layout is centralized in `web/desktop.css`: every primary screen fits the available viewport, including the library, player, finale and export views. Full edition/download history opens through **All editions & downloads**; long receipts and chapter selections use bounded dialogs. Phone layouts retain their vertical composition. The browser layout matrix and screenshots are described in `design-qa.md`.

The Worker serves `GET /api/yearbook` from published library indexes and verified Clerk X identities. Each entry contains only the public X handle, Clerk-hosted portrait, class number and a fixed edition title. The latest edition determines the title and an existing hidden-handle preference excludes the entry. The directory caches public rows for 30 seconds. Standalone previews have no production Clerk directory.

The directory, reader and new exports use the same rules in `web/edition-title.js`. They weigh the selected chapters and cover statistics, including supported fallback editions. A 180-day hold qualifies for The Lifer, and 30–179 days qualifies for The Believer. Other candidates include The Caller (2× or higher reported call-to-peak), The Voice (a thesis with likes), The Regular (two or more distinct positions or full exit cycles in one token), The Loyalist (five trading days in one token), The Connector (five observed mutuals), The Night Owl (at least 60% of ten or more swaps between 10 pm and 6 am in the edition timezone), and The Explorer (ten distinct tokens on one source). The Comeback Kid requires the backend’s verified recovery after a flow-adjusted drawdown. Older books without that verification cannot earn it from unrelated wins and losses. On Record is reserved for editions without a qualifying signal. Existing exported files stay as rendered.

The `/api/me` APIs scope the library, jobs, saved selections, sharing choices and exports to the verified requester. Frozen editions live under private `.cache/library/`; they preserve the completed editorial selection and source data. A requester is the account saving the story, not proof of ownership of a public profile or wallet. Existing operator ingestion remains admin-only. The Worker overwrites identity/capability headers before forwarding, and same-origin JSON is required for mutations.

Creation allows one active story per account, three submissions per UTC day and 20 queued/running stories globally. Four story workers can run concurrently, leaving 16 waiting when all four are busy. A 21st unfinished submission is rejected without being queued. Profile checks are capped at 30 per account/day. Videos allow one active export per account and five per day, within the existing two-export global bound. Idempotent retries do not consume another submission. A restarted worker preserves inputs and marks unfinished work as recoverable. A failed editorial review cannot become a completed edition. Authenticated creation refreshes provider data; standalone local review replays cached source pages when available, with the actual covered dates retained.

The Worker configuration enables this bounded consumer capability separately from admin access through `USER_GENERATION_ENABLED=1`. A release must verify the running Worker and container, account-scoped creation, exports and R2 recovery on the production domain. Downloads and captions let users share media; public view-only wrap URLs remain separate work.

The personal preview covers indexed Pump-wallet Solana activity from Jan 1 to Dec 5, 2026. Its Fomo thesis result is explicitly platform-reported and is not added to calculated wallet profit. CoinGecko returned no trade/transfer rows for either the public Fomo profile address or the separate wallet observed in its public trade records. This is a coverage limitation, not a finding of no Fomo activity. EVM trades are outside the wallet calculation. Public follows are a dated, incomplete observed subset; reciprocal follows do not imply friendship or trading influence. The backend refresh uses `pump-backend-source.json` and `fomo-backend-source.json` in `outputs/baglore-aryan-2026-12-05/`, with strict profile and wallet ownership checks. Its December 6 refresh returned 24 Pump calls and 33 Fomo positions (32 closed inside the wallet report period). The current thesis uses the full owner-matched position comment, with its actual engagement counts; zero counts are omitted from the card face. The selected recap keeps the public call price peak and Fomo-reported position result separate. Historical `profiles.json` remains a regression fixture. The current ten-card payload, browser overview and PNG export are in `outputs/baglore-aryan-perplexity-2026-12-06/`.

The reader supports keyboard and swipe navigation, playback and receipts. **Share my year** on the final card opens the device share sheet with a 1080 × 1920 PNG, or downloads the image when file sharing is unavailable. `web/finale.js` draws the recap from the selected chapters. It shows percentage returns where supported, keeps Pump price peaks separate from realized results, and includes the profile handle unless the saved edition already hides it. Dollar details remain available in the private story. Sharing does not publish a post automatically.

Every chapter, including optional moments and special editions, uses Black Scrapbook. `web/scrapbook.js` combines reusable art from `web/assets/art/scrapbook/` with SVG paper edges, photo frames and pen marks. Placement is seeded by profile, period and card kind. `web/scrapbook-pages.js` routes trades and price charts to `web/scrapbook-trades.js` and activity, audience and calendar layouts to `web/scrapbook-activity.js`. The reader, PNG and video use the same layout code without generating new artwork per user. When adding a layout, include its source in the renderer fingerprints in `baglore/card_text.py` and `baglore/video.py`, and add any new video assets to the latter.

Story headlines are kept in `web/card-copy.js`, using the approved v2 mockup wording. Dynamic dates, characters and metrics come from the real report. The frequency-change card uses a different headline because its live metric does not establish the mockup’s claim about longer holding times. Card faces and share captions use trader-facing language; calculation details, exclusions, coverage limits and source attribution stay in **See the receipt** and **About this wrap**.

Token logos are matched by chain and mint, cached under `web/assets/tokens/`, and embedded in PNG exports. Missing artwork falls back to an initial while retaining the cashtag. Refresh the cache with `python3 scripts/cache_token_logos.py --max-requests 4`; the command uses existing provider image URLs and a bounded CoinGecko metadata lookup for missing images. The preview itself makes no external image requests.

Social cards use public profile photos matched by platform user ID, with initials when a photo is missing or fails. Photos are cached under `web/assets/profiles/` and embedded in PNG exports. Run `python3 scripts/cache_profile_pictures.py` to cache the verified public image URLs recorded in `outputs/baglore-aryan-2026-12-05/profile-pictures.json`.

Card layouts follow the selected data-led direction: dated buys/sells on the token-soulmate card, actual round-trip dates, trading-week activity, opening-trade quantities, and a recap of supported story highlights. Dates use the report timezone and route legs remain deduplicated by transaction. Busy dates use labeled count bars; long histories show five explicitly labeled sample dates. Decorative rings are removed throughout the deck.

Card motion follows a reading sequence: headline lines arrive 100 ms apart, metrics and token art enter next, then body copy fades in. Lists stagger, chart strokes draw, and bars grow. Card changes push sideways with the navigation direction. The toolbar’s animation control pauses or replays motion; the device’s reduced-motion preference makes scenes instant and still. Longer cards receive more reading time during story playback. Switching chapters cancels the previous scene, and hidden tabs pause work.

The original animation code in `web/motion.js` uses the browser’s Web Animations API, with no runtime dependency. Timing and sequencing were informed by [Dhaiwat10’s motion study](https://github.com/Dhaiwat10/spotify-wrapped-design-language/blob/main/project/motion.md). Baglore keeps its own artwork, fonts, copy and palette. PNG downloads always use the complete, final SVG values and embedded images, even when saved during an entrance; Web Animations effects are not copied into the exported SVG.

The loopback-only server serves `web/` and compact card payloads. It does not serve `.env.local`, source datasets, or the repository root. Reading saved editions needs no new provider calls; creating a new authenticated edition refreshes provider data using backend credentials. Font licenses are included under `web/assets/fonts/`.

## Pump and Fomo collectors

`baglore/social.py` powers both CLI collectors and backend ingestion jobs. The default transport is direct HTTP, with no browser fallback. Successful, validated snapshots publish atomically under `outputs/social/`; the reader discovers Fomo handles there. Failed jobs preserve the last published snapshot, and cached pages support resumption.

Combined generation overlaps Pump and Fomo, and starts CoinGecko once an explicit wallet or verified Pump wallet is available. CoinGecko fetches independent 30-day history windows, trade/transfer streams, category lookups and execution-pool chart series concurrently. Each cursor chain remains sequential, and results merge in plan order with the caller's decimal precision. A process-wide gate allows eight CoinGecko requests in flight across all four wrap workers, paced to the key's verified 500/minute allowance with a rolling-minute guard. Retries consume the same budget and rate allowance; HTTP 429 cooldowns are shared across fetch threads. Pump/Fomo retain two starts/second per provider, now shared across concurrent app collectors and source checks. Fresh generations use separate source snapshot IDs; artwork manifests and the enrolled Fomo session are protected during concurrent writes.

Generation receipts now include direct monotonic stage spans and CoinGecko request/concurrency metrics. Stages can overlap, so summing them does not give total elapsed time. Aryan's December 11 fresh comparison was 97.02s → 28.80s, with 65 CoinGecko requests in both runs, zero provider cache hits, identical source record IDs and the same curated ten-card selection. Fomo needed one fewer request because its session remained valid. This is a single local comparison, with provider latency varying between runs. Receipts and breakdown: `outputs/trenchbook-parallel-ingestion-2026-12-11/`.

The subsequent four-worker/500-RPM/eight-slot test accepted 20 simultaneous backend submissions in 93 ms and completed all 20 with no failures. The first wrap finished in 47.1s, the median in 133.2s and the last in 212.7s. Peak running wraps was four; peak CoinGecko HTTP concurrency was eight. All 1,300 CoinGecko requests returned 200; the busiest rolling minute contained 430 starts. Each generation fetched fresh provider data and saved an isolated, curated ten-card edition. The extra 21st submission correctly received `queue-full`. This repeats Aryan-sized public profiles under simulated requester IDs, not twenty different histories or X login sessions. Local disk, warm artwork and provider response-time variation limit extrapolation to Cloudflare. Full receipts, per-job timings and a queue/processing timeline are in `outputs/trenchbook-capacity-load-2026-12-11/`.

The repeatable operator harness is `python3 scripts/load_test_wraps.py --output outputs/<new-run>` for a no-network plan, with `--live` to run one control plus twenty real-data generations. It refuses to run while the normal port-8766 backend is listening, so two processes do not compete outside the process-wide API gate. Existing credentials are consumed from their enrolled location; they are not copied into test output. The test HTTP server is ephemeral loopback-only and simulates trusted requester headers; it does not create Clerk accounts or test the public authentication gateway.

```sh
python3 -m baglore check-access --platform pump
python3 -m baglore check-access --platform fomo
python3 -m baglore collect-pump --user-id 936ac682-5d62-4d1d-a749-1caeabe05860 --refresh --tailer-calls 1
python3 -m baglore collect-fomo --handle frankdegods --refresh --trade-id 7deb5a25-7e7a-45e2-abef-8f427a86846e
```

### Pump headers and transport

Pump web requests use `PUMP_COOKIE` or `PUMP_ACCESS_TOKEN` against `frontend-api-v3.pump.fun`. The enrolled client header profile is stored privately at `.cache/credentials/pump-request-headers.json`, and credentials remain in `.env.local`. The successful minimum retained cookie is `auth_token`; unrelated analytics and Cloudflare cookies are not retained. The accepted nonsecret headers and their order are preserved, including Accept, language, client hints, fetch metadata, priority, cache directives and User-Agent.

A controlled December 6 comparison using the same full headers returned HTTP 403 over curl HTTP/1.1 and HTTP 200 over normal curl HTTP/2. The web collector therefore uses `curl --http2 --compressed`. Headers travel through stdin rather than process arguments. Redirects and user curl configuration are disabled; no browser, TLS impersonation or challenge solver is involved. A cookie and User-Agent alone were insufficient in the earlier direct client.

The local dedicated account's Pump token had about 29 days remaining when inspected. Automatic Pump token renewal has not been verified: expiry or rejection requires re-enrollment and leaves published data intact. This is unattended fetching while the enrolled session remains valid, not a permanent service credential. Optional `PUMP_API_KEY` selects the separate official `api.pump.fun/v1` transport; its developer-key flow has unit coverage but was not live-tested here. Official keys and web-session cookies are never mixed across hosts.

### Fomo session renewal

Fomo data requests use the dedicated account's `FOMO_COOKIE` against `prod-api.fomo.family`. The enrolled, owner-only `.cache/credentials/fomo-session.json` also stores the first-party renewal exchange and rotating cookie jar. Requests automatically renew when access has five minutes or less remaining, through the observed SDK endpoint `https://privy.fomo.family/api/v1/sessions`.

The long-lived refresh cookie is scoped to the Privy issuer and never sent to Fomo's data API. Renewal uses ordinary Python HTTP, checks that the account subject is unchanged, and persists rotated cookies atomically. A file lock serializes rotation across local workers and CLI commands. Rejected or revoked sessions stop explicitly. A live expiry-recovery test required two direct requests: one renewal and one successful data read, with zero browser calls.

```sh
python3 -m baglore renew-access --platform fomo
```

For a newly authorized session, `scripts/import_browser_access.py` supports one-time local imports with a password field, strict origin checks and no credential logging. Its `--pump-headers` mode accepts a successful scoped Pump request packet; `--fomo-renewal` accepts the normal Fomo SDK renewal exchange. Enrollment validates the Fomo exchange with a live request before replacing existing state:

```sh
python3 -m baglore enroll-fomo-session --bootstrap .cache/credentials/fomo-renewal-bootstrap.json
```

The generated bootstrap is deleted after successful enrollment. These imports are setup tools; normal collection and renewal do not use the Codex browser or CDP. Hidden terminal input remains available through `configure-access --platform pump|fomo --kind cookie` when provisioning an already verified cookie. Preserve the Pump header profile and Fomo renewal state alongside their credentials; a cookie alone does not reproduce the tested setup.

### Jobs, cache and coverage

`POST /api/ingestion/jobs` accepts JSON such as `{"platform":"fomo","handle":"frankdegods","transport":"http","refresh":true,"maxRequests":200,"maxPages":200,"tradeIds":["7deb5a25-7e7a-45e2-abef-8f427a86846e"]}`. `GET /api/ingestion/jobs/{id}` reports status, coverage, errors and the resulting wrap URL. Pump jobs use `platform: "pump"` and the verified profile UUID as `userId`. One local job runs at a time; job statuses are process-local, while source caches and published snapshots persist. The local API accepts same-origin JSON and does not expose arbitrary upstream URLs or mutation endpoints.

Requests are paced and bounded by request and page budgets, both defaulting to 200 for Fomo. Retries and renewals count against the request budget. HTTP 429/503 responses honor bounded `Retry-After`; longer cooldowns return `rate-limited` instead of sleeping indefinitely. Authentication failures return `authentication-required`. `--refresh` bypasses cached responses. Provider/host/supported-chain cache namespaces isolate browser-assisted captures from direct HTTP; a replay is always reported as cached rather than a fresh fetch.

Pump reuses verified profile lookup, `pageToken` callout pagination, `nextBefore` round history, statistics and `offset`/`hasMore` historical tailers. Stable author UUID establishes callout attribution. A historical or other-chain wallet outside the current profile wallet set is recorded as a coverage observation and is never automatically merged into a wallet ledger. Tailers deduplicate by wallet plus chain; null tracking metrics remain unknown. `--tailer-calls` bounds collected tracked archives.

Fomo reuses profile lookup, spotlight, `lastTradeId` closed-position pagination, details, top theses/fumbles and observed follows. Supplemental trade UUIDs must belong to the requested user. An exhausted cursor with a mismatching reported count publishes the discrepancy. Follower/following caps remain visible; a missing ID cannot establish absence of a relationship.

### Verified direct reads — December 6

- Pump personal profile: 5 fresh requests, 24 callouts, available rounds and stats, zero cache hits.
- Pump cupsey: 14 fresh requests, 10 callout pages, exhausted archive and round cursors, zero cache hits.
- Historical Pump callout `919b1e5b-8c0f-472c-b1f0-fe4c0574a0c6`: 100 then 48 tailers, terminal `hasMore: false`, two fresh requests.
- Frankdegods Fomo: 124 fresh requests, 108 closed-position pages, 2,692 distinct returned positions versus 2,695 reported, plus eight detailed positions and capped graph samples. The three-position discrepancy remains unresolved.

Frank's [preview](http://127.0.0.1:8766/?wrap=frankdegods#cover) currently selects eight chapters with Perplexity Decider from 19 eligible candidates; its deterministic fallback has ten chapters. The snapshot includes 2,168 returned positions closed in 2026 across 1,479 tokens. The source includes Ethereum, BNB, Monad, Robinhood, Base and Solana. The candidate pool includes win/loss lists, several individual outcomes and recurring tokens, social context, seasons and both extremes on the recap. The editor keeps a supported mix and limits repeated card types; all available candidates remain in Choose moments. The returned 2026 positions contain 893 positive and 1,275 negative reported results. P&L and return colors follow their signs; exit-price color follows its change from entry. The current partial graph samples have no verified reciprocal overlap, so no mutual-follow card is generated. Other-network completeness, perpetuals and full swap history remain unproven. Position results are Fomo-reported and can include pre-period purchases and transfers; they are not reconciled annual wallet profit. The ORE result closed in 2025 and is excluded. Token logos and the profile photo are cached and embedded in exports. Older browser-collected snapshots remain dated regression fixtures.

The legacy explicit `--browser` mode remains for operator-assisted public JSON collection through the loopback bridge on port 8767. It is not used by the verified unattended path.

### Secret storage

`.env.local` and `.cache/credentials/` are ignored by Git. Secret files use mode `0600`; the credential directory is private. CoinGecko's existing key is preserved. Request credentials are excluded from source receipts, card payloads and errors, and the preview never serves these files. Keep credential values out of chat and shell arguments.

For production, supply initial credentials through the deployment secret manager and persist the rotating Fomo state on encrypted private storage shared by its single worker. A disposable filesystem or a read-only secret snapshot will lose refresh rotation. The current implementation and live checks are local; no production deployment has been performed.

## Perplexity editorial selection

During editorial generation, `baglore/history_cards.py` adds up to five historical Solana candidates before the first review. The editor scores these alongside the existing moments. They are never guaranteed a slot. A wallet buy and a Fomo position opening are different records. A Fomo timestamp describes the opening reported by Fomo. It does not establish a specific onchain execution.

- **Before Graduation** compares a dated entry with the exact mint's CoinGecko launchpad completion during the reporting period. The Fomo comparison skips openings less than a minute from graduation.
- **Early. Still Here.** requires an entry within an hour of graduation and at least seven days open by the dated snapshot. A wallet needs an exact open episode and positive closing balance. An active Fomo position must have a buy, positive quantity and no reported sale or transfer.
- **Packed House** requires at least 50 unique trading addresses in one pool during the minute preceding an entry.
- **Where Did They Go?** compares five minutes before an entry with the same pool and window 30 days later. The first count must be at least 50 and the second positive and at most half the first. Counts describe activity in two windows, without tracking retention.
- **The Collection** counts once-only and repeat mints for the source with more distinct tokens, using at least three mints. It counts wallet buy transactions or Fomo positions with opening swaps, never the sum of the two sources.

CoinGecko enrichment uses the existing per-wrap budget and shared rate limiter. Metadata covers at most 720 mints in batches of 30. Pool activity samples up to four mints, prioritizing a graduation-adjacent entry and frequently revisited tokens. Wallet samples require the actual execution pool. Fomo samples use an identified pool for market context. Each window requires a terminal cursor within four pages. Failed or incomplete windows omit the affected comparison. No live feed is needed.

The chosen model is pinned to `pplx-decider-v1.3` at `https://api.perplexity.ai/v1/decisions`. Configure `PERPLEXITY_API_KEY` in the owner-only `.env.local` or server environment. No key is sent to the browser, model state, cache, command arguments or errors.

```sh
python3 -m baglore curate --wrap frankdegods --dry-run
python3 -m baglore curate --wrap frankdegods --output /tmp/frank-edited.json
```

Policy `baglore-editorial-v2` uses two bounded decision stages:

1. Candidate judgments: story value, distinctiveness, supportability, original-headline fit and a choice among fully spelled-out headline variants. `scripts/card_text.mjs` runs the actual production renderer under Node; `baglore/card_text.py` reads its SVG text. Perplexity sees the real original headline, labels, values and body wording rather than an unseen “keep original” option. Paragraph wording is unwrapped for extraction; viewport line breaks and decorative image initials are omitted. No browser or browser session is needed.
2. Whole-deck review: Perplexity sees three complete, ordered decks with the chosen copy and already-aligned recaps, and chooses an identity-first, trade-first or compact version. Typed support and coherence judgments accompany that choice. An unsupported sequence cannot publish.

The Fomo assembler protects rare verified leaderboard identity and a strong owner-verified public thesis. The thesis carries its linked position's outcome and return in one card. Stable position IDs prevent another hero or ranking list from repeating that trade. Remaining gain/loss outcomes stay source-backed; cover/recap repetition is deliberate. The recap is rebuilt only from selected positions, uses featured labels and preserves a selected public badge. `web/recap.js` keeps it aligned when the reader edits Choose moments.

Model outputs select reviewed copy IDs and existing candidates; they cannot author figures, relationships, actions or free-form prose. Original wording with low support is replaced with a neutral reviewed option. Optional fit and confidence thresholds are initial editorial policy, not calibrated accuracy or sharing guarantees. Existing accounting and evidence eligibility remain authoritative.

Each HTTP payload is capped at 150 KB; the candidate pool is capped at 36 cards. Each of the two stages allows at most one short retry for HTTP 429/503, for at most four transport attempts. There is no web grounding, generative model call or alternate-model fallback. Each request has a 90-second timeout. Validated candidate judgments are checkpointed locally so a failed deck review can resume without paying for candidate judgments again; `--refresh` bypasses that checkpoint. Plans publish atomically only after both stages validate. Failures leave the deterministic source-backed deck available and preserve existing plans.

Facts, actual rendered wording, policy and model determine the paid-decision cache key. Styling-only renderer changes with identical wording and facts reuse decisions. Ordinary wrap reads, chapter navigation, exports and manual selection never call the model. The renderer text snapshot is cached locally too. `curate --refresh` explicitly requests new judgments. CLI and worker arithmetic use the same decimal precision. Fomo collection runs the editor when configured; skip it with `--no-editorial` or a job's `editorial: false`. Editorial requests have a separate budget from source ingestion.

Successful curation also saves the complete deck under `.cache/editorial/<wrap-id>/completed.json`.
The reader serves that saved selection and its aligned recap until another successful
curation replaces it. Later wording or design changes cannot silently reopen the
larger candidate deck. An explicit curation run still builds the current candidates
and checks their paid-decision cache; a failed refresh preserves the completed wrap.

Frank's verified v2 pass used two requests, 45,852 input tokens and 102 free output tokens: estimated $0.00091704 at $0.02 per million input tokens. Perplexity chose the identity-first deck and four new headline variants. The deck remains eight cards and has no repeated position IDs between story chapters. Its complete text matched all eight browser-rendered cards. A real backend replay reused 124 provider-cache responses and made zero model requests.

Before/after payloads, frozen renderer files, matching browser captures, PNG exports and verification receipts are in `outputs/baglore-editorial-v2-2026-12-06/`. All 125 Python tests pass, including original-copy visibility, full-deck review, trade deduplication, immutable position values, recap alignment, manual edits, cache reuse and thread consistency. Aryan’s completed two-stage pass used 46,472 input tokens and 132 free output tokens, estimated at $0.00092944; it selected ten cards including the full Fomo thesis, reciprocal follows, a public Pump call and a losing Fomo position. Earlier timed-out requests have unknown billing and are excluded from that completed-pass estimate. Human preference and share-rate improvements have not been measured. The current implementation is local; no deployment has been performed.

## Run

The CoinGecko Analyst key belongs in `.env.local` as `COINGECKO_API_KEY=...`. That file is ignored by Git. Credential values are excluded from response caches and analysis artifacts; private renewal state is kept separately under `.cache/credentials/`.

```sh
python3 -m unittest discover -s tests -v
python3 -m baglore analyze outputs/baglore-ledger-2026-12-05/lxdroper-enriched.json --output /tmp/baglore-analysis.json
```

Fetch a wallet with bounded requests and resumable cached pages:

```sh
python3 -m baglore fetch --wallet WALLET --from 2026-11-01T00:00:00Z --to snapshot --max-requests 100 --output /tmp/wallet.json
python3 -m baglore enrich /tmp/wallet.json --max-assets 8 --max-requests 60 --output /tmp/enriched.json
python3 -m baglore analyze /tmp/enriched.json --output /tmp/analysis.json
```

`--to snapshot` collects all balance pages with one consistent provider timestamp, then fetches history to that dated state. `fetch --refresh` starts a fresh provider read; without it, the run replays its cached snapshot. Explicit past `--to` dates do not invent historical closing balances. Every period end is exclusive. History reads split into windows of at most 30 days and stop only at an explicit null cursor. A page cap, nonadvancing cursor, changed balance snapshot or request-budget failure stops ingestion rather than claiming complete coverage.

## Calculations and accounting

- Route legs collapse into one indexed swap transaction. Wallet-boundary SPL transfers reconcile the economic assets and include unindexed route hops. Native SOL wrap funding is kept separate from the corresponding WSOL spend to avoid double counting. Native-SOL and WSOL identities share one accounting asset, while raw source rows are preserved.
- Transactions with ambiguous multi-asset allocation or missing prices cannot produce supported P&L. Decimals use `Decimal`, not binary floats. Intermediate tokens and tiny round-off residuals do not become fake positions.
- The ledger consolidates only explicitly selected wallets. Internal transfers preserve quantity and basis; external deposits have unknown basis unless documented. Outbound transfers do not realize trading profit.
- Opening quantities can come from an explicit snapshot or be reconciled backward from a complete, timestamp-aligned closing snapshot and complete indexed flows. Positive inherited inventory retains unknown cost basis. Negative implied opening quantities are flagged, not clamped into a valid position. An unknown opening balance cannot prove a full exit.
- Spot positions use weighted-average basis. Partial sales release proportional cost. An unknown-basis disposal is omitted from supported realized P&L. If every disposal is unknown, the supported P&L field is null, not a fake zero. Supported subtotals are not the entire wallet's P&L.
- USD results are estimates from historical provider prices, before network fees and other costs not fully accounted for. They are not tax calculations. Quote assets are explicit; default Solana quotes are SOL/WSOL and USDC. Override `quote_assets` when a product treats a different asset as cash.
- Complete price windows use the actual observed execution pool and requested token orientation. Only full candles inside the window are used, with effective bounds in the output. Missing bars, >100x intrabar ranges, zero-volume windows, and known unstitched migrations suppress hindsight claims. Candle highs/lows never imply executable whole-position liquidity.
- Round trips use total realized plus marked unrealized episode P&L at candle closes, preserving profit already taken through partial sales.
- Comebacks use flow-adjusted dollar P&L. They require fully priced equity and complete native/external flows. The implementation can reconstruct equity from complete inventory/flows/candles or consume separately evidenced equity samples. The current CG live adapter does not assert complete native cash-flow coverage, so it leaves that gate closed.

## Card coverage

Calculators exist for all 22 previously deferred moments: 1–6, 11–13, 15–24, 26, 29 and 30. Activity cards 27 and 28 also run through this engine. Each card returns `eligible`, a reason when omitted, its values, scope and supporting receipts. No placeholder peer, narrative, launch date or missing return is generated.

Additional inputs are deliberate:

- `metadata[asset].categories` needs `category_source` or `taxonomy_reviewed` before narrative classification.
- `token_facts[asset]` needs a dated `verified_creation` or `first_indexed` fact and its source for early-entry claims. Pool creation is not silently treated as token creation.
- `participants` are public trader reports for the same period; the other traders do not need to join Baglore or enable a permission flag. Duplicate identities, overlapping wallet sets, insufficient cohorts and mismatched coverage cannot create a trading twin. `group.member_ids` defines the selected public comparison group.
- `coverage.native_flows_complete` and fully priced equity are required for comeback calculations. A deposit cannot produce a comeback.

For public-profile comparisons, pass a JSON list through `analyze --participants FILE` with objects containing `id` and `report_path` relative to that file. Reports must belong to distinct wallets and matching subject IDs. Pair, twin and group comparisons use the selected public reports without an opt-in step. This remains a calculation interface; automatic public-profile discovery is separate integration work.

## Real data and validation

`outputs/baglore-ledger-2026-12-05/` contains two public-wallet datasets and computed reports. The August cupsey fixture contains only the documented covered trade window; it deliberately cannot manufacture opening basis. The Lxdroper backfill includes indexed trades/transfers and a dated closing snapshot, with supported and excluded positions separated.

Tests include independently expected partial-sale arithmetic, transfer conservation, unknown-basis handling, contribution denominators, no-lookahead candle windows, partial-profit round trips, deposit-adjusted recovery, public-report comparisons without permission flags, cohort quality checks, and three real finalized routed receipts. Synthetic test scenarios are validation cases, not user results or evidence of live creator/relationship history.

Deployment, unattended browser operation and automatic social publishing are not included. Fomo session renewal and direct Pump/Fomo fetching are implemented and live-validated as described above. Older card mockups remain synthetic design assets; the web reader uses calculated wallet snapshots or explicitly labeled Fomo-native snapshots described above.


## Scored wrap prototype

Open [Aryan’s 28-second film](http://127.0.0.1:8766/prototypes/scored-wrap/index.html) and press **Play with sound**. It uses the verified cover, X7 call, full Fomo thesis, Win loss and selected recap, preserving logos, photos and source labels. The default Smooth groove soundtrack replaces the initial synthesized sketch after listening feedback; the player includes a First sketch comparison switch. The video is 1080 × 1920 at 30 fps with stereo AAC. No further wallet ingestion or Perplexity call is used.

The editable HyperFrames composition lives in `web/prototypes/scored-wrap/composition/` and its preview is [available locally](http://127.0.0.1:8768/#project/composition). Its pinned check command is `npm run check` from that folder. `scripts/build_scored_wrap.py` regenerates the five scenes from the verified payload; `scripts/compose_baglore_score.py` reproduces only the first synthesized sketch. The revised generated source, generation receipt, authored edit and both audio versions are retained under `composition/assets/`. The default soundtrack has a 35 ms head trim, a gentle ending fade, and normalized loudness. All picture/layout/contrast checks pass. Review evidence is in `outputs/baglore-scored-wrap-2026-12-07/`.


## Adaptive music in the wrap reader

Press **Play story** in any wrap to hear the same Baglore theme change arrangement with the current card. The sound button toggles music independently of animation, remembers the preference, and can also start the soundtrack for manual browsing. Opening the overview, a receipt or selection dialog, switching profiles, hiding the page, or pausing the story fades out the music. Resuming preserves its place. The native Fomo thesis now has ten seconds of reading time. The existing PNG export remains a static image.

Three aligned eight-bar PCM loops live in `web/assets/music/baglore-groove/`: full (musical layer, bass and drums), light (24% drums and 82% bass), and sparse (no drum stem, 28% bass). They are derived from the same approved recording with [Demucs](https://github.com/adefossez/demucs); source-separation bleed can remain. The accompaniment includes the reconstruction residual, so the full mix retains the original recording. `scripts/build_music_arrangements.py` documents and reproduces the mixes after separation. All three have exactly 814,154 stereo frames at 44.1 kHz, matching loop endpoints and a shared master gain. There is no per-wrap generation or model request.

`web/music.js` starts the three buffers at one Web Audio timestamp, keeps their loop positions aligned, and uses interruptible linear gain crossfades over two beats (about 1.15 seconds). Linear weights preserve the shared musical layer without a correlated-signal volume bump. Audio loads only after a playback or sound gesture, is cached in memory for the page, and fails independently of the cards. There is one audio context. Pause fades and suspends it; unload releases it, while browser back-cache navigation keeps a paused instance. The first audio load is about 9.8 MB of lossless WAV data.

Run `node --test tests/music.test.mjs` for the nine playback, race, retry and crossfade cases. The Python suite also checks real asset frame counts, hashes and loop seams. The separation and asset receipts plus live UI verification are in `outputs/baglore-adaptive-music-2026-12-07/`. Audio API timing follows [AudioBufferSourceNode.start](https://developer.mozilla.org/en-US/docs/Web/API/AudioBufferSourceNode/start) and [loopStart](https://developer.mozilla.org/en-US/docs/Web/API/AudioBufferSourceNode/loopStart).


## Full-wrap video export

Choose **Save full video** beneath the final card to render the current chapters with the reader’s sound and animation settings. New videos use returns or other supported facts instead of dollar amounts. Older videos remain available as originally rendered. Export runs in the background. The button shows progress on the recap and becomes **Download video** when the file is ready. **My Trenchbook** opens saved videos on the corresponding recap. Its story menu also offers preview and caption copy.

The MP4 is 1080 × 1920, 30 fps, H.264/yuv420p with stereo 48 kHz AAC when music is enabled. Fast-start metadata and byte-range serving support prompt preview and seeking. Silent exports have no audio stream. Chapter order and durations come from the same `storyDuration` and `recapSelection` functions as the reader. `createSceneMotion` has a deterministic seek mode for rendering the exact live Web Animations. The opening brand is visible immediately in both live and exported entrances. The offline soundtrack loops the same aligned full/light/sparse assets, applies the same card policy and linear crossfades, and shares the live master level and fade constants.

Install video runtime dependencies with `npm ci` (Node.js 22.19+), install FFmpeg, and provide local Chromium through `BAGLORE_CHROME_PATH` or a detected Chrome/headless-shell installation. The existing HyperFrames-downloaded headless shell is detected locally. The feature renders in its own fresh browser profile and uses only local assets; user tabs, sessions and account credentials are not involved. No new wallet ingestion, Perplexity decision or music generation runs during export.

`POST /api/me/exports` accepts the wrap ID, snapshot ID, selected card IDs, sharing flags and timezone. The server rebuilds the canonical snapshot, rejects stale or invented moments, and applies current privacy settings during rendering. The request cannot supply its own figures, HTML or asset URLs. One render runs at a time, with at most two queued/running jobs. Matching completed exports are reused while their source, renderer and asset versions match. Results and render logs live in ignored `.cache/video-exports/`; status, the final video and its poster are available through account-scoped endpoints. Failed partial files are not served.

Verified artifact: `outputs/baglore-video-export-2026-12-07/aryan-full-wrap.mp4` — ten chapters, 69.4 seconds, about 6.3 MB. Playback and the actual Save video download passed in the in-app browser; the downloaded bytes match. A three-card, hidden-handle/hidden-amounts, silent still-card export also passed. The decoded AAC track correlates at 0.9982 with the expected sample-aligned adaptive mix. All 135 Python tests pass, including eight video regressions and the nine JavaScript music lifecycle cases. The local feature has not been deployed.


## Generic wallet + Pump + Fomo generation

The shared pipeline accepts an optional Solana wallet address and public Pump/Fomo profile links or identifiers. Pump links resolve to stable profile UUIDs from the page’s public JSON data, then the verified direct collector validates the returned profile and callout authors. Fomo links use the verified handle lookup and owner-scoped collection. A supplied wallet is the one calculated ledger. Without one, Pump’s declared Solana wallet is used; a Fomo-only request stays provider-native rather than guessing a trading wallet. EVM wallet-ledger ingestion is not enabled.

```sh
python3 -m baglore generate-wrap --pump https://pump.fun/profile/thearyanag --fomo https://fomo.family/profile/_0xaryan
python3 -m baglore generate-wrap --wallet SOLANA_ADDRESS --pump PUMP_PROFILE --fomo FOMO_PROFILE --no-editorial
```

Optional flags include `--from`, `--to snapshot`, `--timezone`, `--cached`, per-provider request budgets, page limits and enriched-asset limits. Fresh collection is the default. `--cached` permits the existing resumable response caches and reports their hits separately; it does not promise offline operation if a required response is missing. CoinGecko keys can come from the environment or `.env.local`.

The existing job API accepts a generic request:

```json
{"platform":"combined","pump":"https://pump.fun/profile/thearyanag","fomo":"https://fomo.family/profile/_0xaryan","refresh":true,"editorial":true,"timezone":"Asia/Kolkata"}
```

`POST /api/ingestion/jobs` returns a job ID. `GET /api/ingestion/jobs/{id}` reports resolving, Pump, Fomo, wallet, enrichment, assembly and editing progress, then a separate `wrapId` and `wrapUrl`. Invalid inputs fail before collection. Empty evidence returns `insufficient-data`; expired access and cooldowns retain their explicit outcomes. One collector worker is shared with the existing single-platform jobs.

The pipeline fetches and enriches the selected wallet, calculates supported stories, joins source-owned profile moments, caches exact-identity artwork, fits the full literal candidate text/questions to the existing decision budget, and runs the two-stage Perplexity flow when configured. Lower-priority alternate candidates can be omitted to fit that budget; complete fetched history is retained. A separately supplied wallet is not merged with another profile wallet’s inventory. Source-specific handles or wallet addresses appear on wallet/call cards, and Fomo P&L remains separate. Missing peak timestamps produce neutral supported call wording or omit the unsupported moment.

Completed base models publish atomically under `.cache/wraps/` and are discovered by the reader and existing PNG/MP4 exporters. Source datasets and a generation receipt remain under `.cache/generated-sources/`. Existing named demo snapshots are dated regression fixtures, not required identity configuration for the generic path; missing demo files no longer prevent generated-wrap discovery.

For a source-only replay with no collection or model call:

```sh
python3 -m baglore build-combined --wallet-dataset PATH_TO_DATASET --pump-source PATH_TO_PUMP_JSON --fomo-source PATH_TO_FOMO_JSON --output /tmp/combined-wrap.json
```

The graphical creation screen is still separate work: an input form calls this API, shows its progress/outcomes and opens the returned wrap. See `DEPLOYMENT_READINESS.md` for the audited public-launch prerequisites and `.env.example` for the implemented credential variables.
