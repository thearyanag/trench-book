# Design QA — data-led card direction

final result: passed

Reviewed December 6, 2026.

## Perplexity v2 — current comparison

The current eight-card result restores the verified Top 1 badge, joins the $MEME quote and outcome, removes duplicated trade highlights and rebuilds the recap from selected stories. Perplexity chose the identity-first sequence from three complete decks after candidate review. Four selected headlines changed.

The exact previous eight-card renderer and payload were frozen. Before and after were captured at 1440 × 1000; both JPEGs are 1440 × 1464. All selected SVG text bounds fit. Browser text and renderer-derived model input matched for all eight cards. The 390 × 844 phone card has no horizontal overflow; Save ends at y=827. The $MEME combined card and aligned recap export at 1080 × 1920. Manual removal of $MEME, the audience card and the loss list correctly changes the recap to $MOLT and removes the absent loss and badge. No console errors were observed. Motion and viewport overrides were restored.

All 119 Python tests and JavaScript syntax checks pass. Live generation used two Perplexity requests; the real ingestion-worker replay reused the final plan with zero model requests. Current screenshots, payloads, exports and receipts are in `outputs/baglore-editorial-v2-2026-12-06/`. Earlier sections below document earlier revisions.

## Perplexity selection — December 6

The current Perplexity-edited deck has eight selected chapters from 19 verified candidates. All selected SVG text bounds fit; the 390 × 844 phone layout has no horizontal overflow, with Save ending at y=827. The selected $CLAWSTR card shows −$67,194.12 and −62.1% in red, with its chain-bound logo. Its export is `outputs/baglore-frankdegods-2026-12-06/frank-perplexity-loss.png`, 1080 × 1920 with the 04/08 footer.

Perplexity retained the existing design headlines because its alternative-copy choices did not clear the confidence threshold. Both signed outcomes and the public thesis remain in the deck. About this wrap explains editorial attribution while preserving the original source receipts. No console errors were observed. Temporary viewport overrides were reset, animations remain enabled and the live tab is on Frank's cover.

All 115 Python tests and JavaScript syntax checks pass. The real background ingestion job reused both source caches and the editorial plan, making zero model requests. See `outputs/baglore-frankdegods-2026-12-06/perplexity-verification.json`. The earlier ten-card checks below describe the deterministic baseline before editorial selection.

## Frankdegods Fomo preview

December 6: the updated ten-card direct-source preview passed the default reader and 390 × 844 phone checks. All ten cards' rendered text bounds fit. The phone has no horizontal overflow; the Save button ends at y=835.5, inside the viewport. Token logos and the public profile photo load from local assets. The large BNB profit figure fits.

The fresh source was collected by the backend over HTTP: 124 requests, zero cache hits, 108 closed-position pages across six returned networks. It contains 2,692 distinct positions versus 2,695 reported, with 2,168 closed in 2026 across 1,479 tokens. The unresolved three-position gap and partial graph remain explicit in receipts. The current graph sample has no observed reciprocal overlap, so the earlier familiar-faces card is omitted. The 2025 ORE result is excluded. Token identity includes chain and contract.

Card transitions remain enabled, and the browser console reported no errors. Saving the breakthrough card produced an updated 1080 × 1920 PNG with the token logo, local fonts and 03/10 footer: `outputs/baglore-frankdegods-2026-12-06/frank-breakthrough.png`. Backend, model and UI evidence is in the adjacent `verification.json`. All 101 Python tests and JavaScript syntax checks pass. The temporary phone viewport was reset; the live reader remains open on Frank's loss list.

The loss-selection correction adds the five largest negative reported position results and the toughest trade. $4Stock shows −$120,819.21 and −28.2% in red; its lower exit price is red as well. The recap includes the biggest win and toughest trade, with both source-backed logos. The new `frank-toughest.png` and `frank-summary.png` exports are 1080 × 1920. All ten overview cards fit, with negative financial text using the theme loss colors. The focused evidence is `outputs/baglore-frankdegods-2026-12-06/loss-selection-review.json`. The live reader is left on the loss list.

## Target and evidence

- Selected target: the second displayed ideation image, Trade Rhythm, saved as `outputs/baglore-data-direction-2026-12-06/selected-option.png`.
- Implementation: `http://127.0.0.1:8766/?wrap=aryan#moment-1` and the browser-rendered share card `outputs/baglore-data-direction-2026-12-06/implemented-soulmate.png`.
- The source and implementation were opened together in the same comparison input. A second paired comparison checked the settled export against the image saved during an entrance.
- Source pixels: 916 × 1717. Production share-card pixels: 1080 × 1920, with a 540 × 960 SVG coordinate system. Comparison used the same portrait component and content, preserving aspect ratios. The existing 9:16 production format was retained rather than stretching the generated source.
- Browser checks covered desktop 1440 × 1000, the default reader viewport, and phone 390 × 844. Temporary viewport overrides were restored.

## Findings

No unresolved P0, P1 or P2 findings.

Accepted P3 differences: the generated reference has slight background texture and approximate type. Production uses the established flat lilac token and the actual self-hosted Barlow Condensed ExtraBold / DM Sans fonts. The source aspect ratio is slightly narrower than the production share format; content order, vertical rhythm and alignment are preserved.

## Required fidelity surfaces

| Surface | Comparison and result |
| --- | --- |
| Fonts and typography | Three-line approved headline, condensed heavy display, readable body, prominent cashtag, large 7 / 5 figures and two-line dates match the reference hierarchy. No clipped text was found across all 18 offered personal cards. |
| Spacing and layout | Logo/ticker lockup, five date groups, legend, two-column metrics, supporting sentence and footer follow the selected composition. Phone layout has no horizontal overflow; the 42 px Save button ends at y=836.5 within the 844 px viewport. |
| Colors and tokens | Lilac `#C9AFF5`, plum `#29113F`, buy green `#00532E` and sell red `#8A1735` use the established palette. Other card themes retain their existing semantic financial colors. |
| Image quality | The actual mint-keyed STAR logo is reused, not regenerated. Token logos and social photos remain locally cached and embedded in exports. No decorative ring imagery remains in live cards. |
| Copy and content | Headline, cashtag, supporting sentence, period and counts match the selected target. Dates are real report-timezone dates. Seven marks represent four buys and three sells over five days. No fabricated prices or profit were added. |
| Controls and states | Chapter selection, overview, swipe, motion toggle and PNG saving work. Overview contains 14 default / 18 available personal cards with zero ellipses and no detected text overflow. |

Focused review covered the header/headline, exact token identity, trade-marker colors/counts, all five date labels, legend, numeric figures and footer. These regions were readable in the paired high-resolution comparison, so additional crops were unnecessary.

## Additional card checks

- Cover uses real trade, active-day, token and public-call counts. Public-call counts are omitted if archive completeness is not established.
- Returning-position cards show actual opening/closing dates and holding durations.
- Character cards use weekly activity counts, preserving quiet weeks. Weekly totals conserve the report's swap count.
- Opening-trade cards use the actual side and quantity. Aryan's opening event is a sale; the UI shows 3.97M tokens sold at 11:24 AM Kolkata time, without inventing a USD value.
- Recap uses supported highlights: trades, active days, tokens, longest hold, token soulmate and qualifying Pump call peak.
- Busy-day fallback was checked on cupsey: 23 buys on August 8 and one on August 11 are labeled count bars, not a misleading capped set of event marks.

## Validation

- 56 tests pass, including real STAR totals, local-midnight boundaries, duplicate/transfer exclusion, quiet-week conservation, opening-sale handling and incomplete-source gates.
- JavaScript syntax checks pass for the renderer and motion module.
- Browser console: no errors observed.
- Native motion: seven trade marks reveal; still mode presents all final marks immediately.
- Desktop and phone PNG exports are byte-identical at 1080 × 1920.
- Saving during an entrance produces the complete card with all marks and final values. Against the settled export, only 23 of 2,073,600 pixels differ, by at most one RGB level: insignificant raster antialiasing, with no content or layout difference.

## Implementation checklist

- [x] Resolve and inspect the exact selected image.
- [x] Use real token imagery and real dated activity.
- [x] Remove recurring rings throughout the deck.
- [x] Compare source and implementation together.
- [x] Inspect phone, desktop, dense-data and optional-card states.
- [x] Verify navigation, motion and export.
- [x] Keep the local preview running and open.


## Aryan personal Perplexity rerun — December 6, 2026

The live ten-card personal deck combines refreshed direct-backend Pump and Fomo sources with the existing January 1–December 5 Pump-wallet analysis. The same two-stage Decider flow reviewed actual rendered wording and complete proposed decks, choosing `social_first`. The selected stories include the full owner-matched $Futardio thesis (+$425.39 reported result), three observed reciprocal follows, $X7’s public-call historical peak, a losing $Win position, and source-separated recap highlights. The partial graph is not described as a complete friendship or influence graph.

Desktop overview screenshot: `outputs/baglore-aryan-perplexity-2026-12-06/01-overview.jpg` (1504 × 2034). All ten SVG text bounds fit, and normalized rendered-text hashes match the exact reviewed payload for all ten cards. Token logos and social profile photos are present. The 390 × 844 phone layout has no horizontal overflow; the full thesis is readable and the Save button remains visible. Saving from the actual UI produced `02-fomo-thesis.png` at 1080 × 1920, with the correct cached artwork, full quote, green positive result and no zero-engagement filler. The recap visibly separates 11.85× Pump historical peak from Fomo’s reported +$425.39.

Ordinary API reads reuse the completed plan with zero model requests. Frank’s eight-card curated deck also remains cached with zero requests. All 125 Python tests and the modified JavaScript syntax checks pass. Temporary viewport was reset and the animated personal overview remains open. No deployment was performed. Evidence and completed-pass usage are recorded in the adjacent `verification.json`; timeouts are excluded from the cost estimate because billing is unknown.


## Scored personal wrap — December 7, 2026

The 27.7-second five-card prototype uses the existing verified cover, X7 call, full Fomo thesis, Win losing position and recap. Picture is 1080 × 1920 at 30 fps. After the user found the initial synth sketch insufficiently smooth and beat-driven, the default was replaced by a dedicated generated instrumental. A First sketch switch preserves comparison against identical picture.

All composition checks pass with zero warnings after improving video type size and lilac secondary contrast. Key-frame and phone review sheets were inspected. Final audio and video both start at zero and last 27.7 seconds; original video packets are unchanged by the soundtrack replacement. Detected tempo is 104 BPM and three authored reveal/downbeat cues align within one frame after a 35ms source trim. Browser playback is unmuted, ready, and free of console errors. Musical feel was evaluated by the user; the agent measured audio and did not audition it. Evidence: `outputs/baglore-scored-wrap-2026-12-07/verification.json`.


## Adaptive reader music — December 7, 2026

The actual wrap reader now adapts a shared recording using aligned full, light and sparse arrangements. Live Aryan checks observed full on the X7 public call, light on the full Fomo thesis, and sparse on the losing Win position, without stopping story playback. Mute changed the music to ready while story playback continued. Pausing the story, opening overview or a receipt, and switching profiles all paused the music. No new Perplexity decisions were requested; Aryan remains ten curated cards and Frank eight.

At 390 × 844, the document has no horizontal overflow; all four toolbar controls fit. The sound button is 40 × 40 px at x=226.625, y=74, and the Save control ends at y=836.5. The settled phone screenshot was inspected and the temporary viewport reset. Card typography, artwork and figures remain intact. No console errors were observed. The current personal cover is open with sound enabled for the next Play story gesture.

Real assets share exactly 814,154 stereo PCM frames at 44.1 kHz and identical first/last samples at each loop seam. Mixes differ in drum/bass participation, with peak values below clipping. Nine JavaScript lifecycle tests cover synchronized start, interrupted crossfades, pause during loading, preserved sources on resume, late-suspend races, retry, unaligned-file rejection and teardown. Full Python suite: 127 tests pass, including the JavaScript suite and actual asset checks. Musical quality was not auditioned by the agent; source-separation bleed remains a possible artifact to assess by listening.


## Full-wrap video export — December 7, 2026

Created Aryan’s full export through the actual Save full wrap → Create video UI. The dialog correctly shows ten selected chapters, 1:09, portrait MP4 and the current privacy settings. The film uses the production SVG cards and shared Web Animations in deterministic seek mode, preserving fonts, cashtags, logos, profile pictures, signed colors and recap content. The first frame contains the brand; all ten settled chapter frames and a chapter transition/reveal strip were inspected. The source and selected-card facts were not regenerated.

The file is 1080 × 1920 at 30 fps, 2,082 video frames and 69.4 seconds. H.264 video and stereo 48 kHz AAC start at zero. Fast-start metadata precedes media data. Adaptive audio reuses the live eight-bar loops and card policy with the same linear gains. Decoded output correlation to the expected sample-accurate mix is 0.9982, SNR 24.47 dB after AAC/resampling. Audio was measured rather than auditioned by the agent.

Native browser preview played unmuted at readyState 4 with no media or console errors. Save video downloaded a byte-identical MP4. At 390 × 844, the modal remains inside the viewport and the Save video button ends at y=750.8; horizontal scrollWidth is 390. Temporary viewport was reset.

A separate real export with only cover, losing Win card and recap, hidden handle/amounts, no music and no motion produced an 18.6-second MP4. Its rendered text contains neither the own handle nor the hidden financial figures; it has no audio stream and uses a neutral wallet filename. All 135 tests pass, including canonical snapshot/selection, stale data, privacy flag validation, queue/deduplication, same-origin submission and range/download regressions. Evidence: `outputs/baglore-video-export-2026-12-07/verification.json`.


## Generic generation and deployment audit — December 7, 2026

The source-driven pipeline accepts Solana wallets and optional public Pump/Fomo links or identifiers. It was replayed without a personal fixture config, then exercised with fresh direct collection: six Pump-side requests including public profile resolution, 18 Fomo requests and 65 CoinGecko requests. The HTTP combined job completed using those caches, preserving the job UUID separately from the returned wrap ID, with zero new provider requests. Thirty candidates fit the preflight decision budget and the two-stage editor selected ten cards. Wallet/Pump-specific headers retain their source identity; Fomo outcomes remain separate from wallet calculations. Calendar captions use the report timezone.

The generated reader was inspected: all ten cards’ SVG text bounds fit, token/profile artwork is present, and no console errors were observed. The 25.19.0 Puppeteer runtime also exported the full generic deck with adaptive music: 1080 × 1920, H.264/AAC, 69.4 seconds. The existing named examples retain cached editorial plans.

All 150 regression tests pass. Generic cases cover alternate names/UUIDs, supplied-wallet/profile-wallet differences, source-owner mismatch, incomplete/missing peak evidence, empty accounts, optional sources, timezone/year boundaries, request limits, canonical publication, job IDs, reader discovery and decision input size.

The requested deployment audit is saved in `DEPLOYMENT_READINESS.md`; no cloud deployment was performed. `.env.example` was added and real local credential files remain ignored and owner-only. A reported runtime dependency advisory was addressed by a non-major Puppeteer update; npm’s post-update runtime audit reports zero vulnerabilities. The remaining blockers are public runtime/origins, durable job state, persistent private/public storage, credentials operations, admission limits and the separate creation/share UI.
