# Trenchbook

[![Trenchbook, Class of ’26. The yearbook of the trenches.](web/assets/social/trenchbook-class-of-2026-v2.jpg)](https://trenchbook.fun/)

**Trenchbook turns your Solana trades, Pump.fun calls and Fomo activity into an animated yearbook you can share.**

[Open Trenchbook](https://trenchbook.fun/) · [Browse the Class of ’26](https://trenchbook.fun/class) · [Run locally](#run-locally)

## Two pages from one wallet

How early was I? And where did everyone go?

<p align="center">
  <a href="docs/early-still-here.jpg"><img src="docs/early-still-here.jpg" width="39%" alt="Early. Still Here. The wallet bought $MUSEFI 20 seconds after graduation and still held it 76 days later."></a>
  &nbsp;
  <a href="docs/where-did-they-go.jpg"><img src="docs/where-did-they-go.jpg" width="39%" alt="Where Did They Go? The same $PAID pool saw 209 distinct wallets in one five-minute window and two in the equivalent window 30 days later."></a>
</p>

<p align="center">Onchain data powered by <a href="https://www.coingecko.com/en/api">CoinGecko API</a> · December 11, 2026 snapshot</p>

**Early. Still Here.** The wallet bought $MUSEFI **20 seconds** after the token graduated from its launchpad. The position was still open **76 days** later. Trenchbook checks both the opening trade and the balance at the end of the reporting period.

**Where Did They Go?** In the five minutes before the $PAID buy, **209 distinct wallets** made 431 trades in one pool. Thirty days later, the same five minutes saw just **two wallets** and two trades. Each window counts active addresses independently, so the card measures activity without assuming who kept holding.

## Make your yearbook

1. Open the [yearbook](https://trenchbook.fun/class), choose **Create my card** and sign in with X.
2. Paste a Solana address, a Pump.fun profile link or a Fomo profile link. You can paste all three together, one per source. No wallet connection or signature is required.
3. Choose **Play my year** to see the trades, calls and people that made your edition. Open a card’s receipt to inspect the evidence behind it.
4. Share the recap as a PNG or download the whole story as a vertical MP4 with animations and music. The recap uses percentages so you can share a win or a loss without showing dollar amounts.

The public class page shows a portrait, X handle, class number and a title earned from the edition, such as **The Believer** or **The Night Owl**. Your full story and downloads stay in **My Trenchbook**. Sharing a file is up to you.

## How CoinGecko API is used

[CoinGecko](https://www.coingecko.com/en/api) supplies both the wallet history and the market history around a trade. Trenchbook joins them by Solana mint, pool address and time.

| Question | CoinGecko data | What Trenchbook calculates |
| --- | --- | --- |
| What did I buy and keep? | [Wallet trades, transfers and balances](baglore/ingest.py) | Entries, partial sales, repeat buys and positions still open at the snapshot. |
| How early was I? | [Token metadata and launchpad details](baglore/history_cards.py) | Time between an entry and graduation for the exact mint. |
| Was the pool still busy? | [Historical pool trades](baglore/history_cards.py) | Distinct trading addresses across every page of results for each window. |
| What happened after I sold? | [Hourly pool price candles](baglore/enrich.py) | Price moves after an exit, using complete intervals from the pool where the wallet traded. |

If a window is incomplete, Trenchbook skips that comparison. A price peak after a sale never counts as profit.

<details>
<summary>CoinGecko endpoints and the math behind the two cards</summary>

The backend calls these paths under `https://pro-api.coingecko.com/api/v3`.

| Endpoint | Purpose |
| --- | --- |
| `/onchain/networks/solana/wallets/{address}/trades` | Identify swaps, their timestamps and execution pools. |
| `/onchain/networks/solana/wallets/{address}/transfers` | Reconcile token movements across the wallet boundary. |
| `/onchain/wallets/{address}/balances` | Check the Solana balance at the provider’s snapshot time. |
| `/onchain/networks/solana/tokens/multi/{mints}` | Look up token metadata, graduation times and destination pools. |
| `/onchain/networks/solana/pools/{pool}/trades/range` | Count distinct traders during a specific interval. |
| `/onchain/networks/solana/pools/{pool}/ohlcv/hour` | Compare an exit price with later hourly candles. |

For **$MUSEFI**, the launchpad recorded graduation at 18:37:42 UTC on September 25. The wallet bought at 18:38:02 UTC, 20 seconds later. The card displays September 26 in the trader’s local timezone. The position stayed open for 76 full days by the December 11 snapshot.

For **$PAID**, the two windows start at 12:30:11 UTC on September 27 and October 27. Each ends just before 12:35:11 UTC, excluding the original buy from the first count. The [pool comparison](baglore/history_cards.py) deduplicates trade IDs and counts each trader address once per window.

</details>

## How Solana is used

Trenchbook reads public Solana spot activity. When you supply an address, it uses that wallet for the ledger. Otherwise, a Pump.fun profile can supply its declared Solana wallet. A Fomo-only edition uses Fomo’s reported positions.

The [transaction parser](baglore/normalize.py) groups the legs of a routed swap by transaction and reconciles what entered and left the wallet. It matches tokens by mint, so two coins with the same ticker stay separate. The [ledger](baglore/ledger.py) tracks weighted-average cost across partial sales and leaves sales with unknown cost out of realized profit.

[Pump.fun and Fomo](baglore/combined.py) add context. A public call can show how far a token ran after the post. A Fomo thesis can appear alongside the outcome of its position. Neither gets added to the wallet’s calculated profit. Mutuals require observed follows in both directions, and the available lists can be incomplete.

## How the story comes together

- **Find the moments.** The [pipeline](baglore/pipeline.py) collects independent sources in parallel. The [analysis engine](baglore/analysis.py) checks which stories the records support.
- **Choose the chapters.** [Perplexity Decider](baglore/editorial.py) reviews the rendered card text, then compares complete sequences. If it rejects every sequence, a [fallback](baglore/fallback.py) selects only supported cards. The calculations stay in Python.
- **Play and share.** The [scrapbook renderer](web/scrapbook.js) draws the pages in SVG. The [soundtrack](web/music.js) crossfades between three arrangements. The [video exporter](scripts/video/render.mjs) uses resvg and Skia to draw the selected chapters, with [Chromium as a fallback](scripts/render_wrap_video.mjs). FFmpeg encodes the 1080 × 1920 MP4.

## Run locally

Install Python 3.11+ and Node.js 22.19+, then run the commands below from the repository root. The Python backend uses the standard library. The reader needs no frontend build.

### Preview the interface

```sh
python3 -m baglore.ui --standalone-preview --port 8766
```

Open [the local yearbook](http://127.0.0.1:8766/). This loopback-only preview skips X sign-in and starts with an empty directory on a fresh clone. No keys are needed to browse the interface.

### Generate an edition

Copy [`.env.example`](.env.example) to `.env.local` if you don’t already have one. Add the following keys locally, restart the preview and open [Create my card](http://127.0.0.1:8766/create). Start with an active public Solana wallet.

| Variable | Used for |
| --- | --- |
| `COINGECKO_API_KEY` | A CoinGecko Pro API key with access to the wallet and historical onchain endpoints. |
| `PERPLEXITY_API_KEY` | Editorial review before the app saves a playable edition. |

To inspect the base wallet calculations with only a CoinGecko key, replace the address below and run the CLI. This skips editorial review and the additional historical chapters. The final JSON line includes the `wrapId` for the model in `.cache/wraps/`.

```sh
python3 -m baglore generate-wrap --wallet YOUR_SOLANA_ADDRESS --no-editorial
```

### Check the calculations and reader

These checks use the fixtures included in the repository and require no provider keys. The historical tests cover incomplete pool windows, duplicate trades and the balance checks behind the two examples above.

```sh
python3 -m unittest discover -s tests -p 'test_history_cards.py'
node --test tests/journey.test.mjs
```

<details>
<summary>Optional integrations and deployment</summary>

- **Social profiles.** Pump.fun and Fomo collection requires authorized server-side sessions. The [collector](baglore/social.py) uses the variables in `.env.example` plus private state in `.cache/credentials/`. Pump uses `pump-request-headers.json` and curl with HTTP/2 and gzip. Fomo uses `fomo-session.json` to persist session renewal. Run `python3 -m baglore check-access --platform pump` or `--platform fomo` to check the configured provider.
- **Video.** Run `npm ci` at the repository root and install FFmpeg with ffprobe. For the fallback renderer, install Chromium and set `BAGLORE_CHROME_PATH` if needed. Video preparation can start during playback. The recap shows progress and switches to **Download video** when rendering finishes.
- **X login and hosting.** The [Cloudflare setup guide](deploy/cloudflare/README.md) covers the Clerk development gateway, Worker, Python container and private R2 storage. For local X login, use the gateway on port 8787 with the Python server running without `--standalone-preview`.
- **Data and credentials.** Keep keys, cookies, provider responses and private editions out of Git. Some integration tests replay local files under `outputs/` that are excluded from the repository. [The build checks](scripts/check_cloudflare.sh) list the test suites that work without those files.

</details>

<details>
<summary>Implementation notes for contributors</summary>

- The [job queue](baglore/jobs.py) accepts up to 20 unfinished stories and runs four at a time. All four workers share eight CoinGecko request slots and a rolling limit of 500 requests per minute. Pagination within each series stays sequential.
- The [library](baglore/library.py) saves a snapshot of each completed edition. Replaying it or exporting a video does not fetch a new trading history or rerun the editor.
- When adding a card layout, update the renderer fingerprints in [card text extraction](baglore/card_text.py) and [video export](baglore/video.py). The [recap](web/recap.js) should still match the selected chapters.
- The [motion system](web/motion.js) draws on [Dhaiwat10’s study of Wrapped animations](https://github.com/Dhaiwat10/spotify-wrapped-design-language/blob/main/project/motion.md). The [music arrangement script](scripts/build_music_arrangements.py) uses stems separated with [Demucs](https://github.com/facebookresearch/demucs). [Font licenses](web/assets/fonts/) and the [icon license](web/assets/icons/LICENSE) ship with the assets.

</details>
