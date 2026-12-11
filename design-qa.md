# Design QA — personal creation entry

**December 11 four-worker capacity follow-up:** local defaults are now 500 CoinGecko starts/minute, eight shared request slots, four wrap workers and 20 unfinished submissions accepted (four running plus 16 waiting). All 200 Python tests pass. An isolated real-provider HTTP test admitted twenty simulated accounts in 93 ms, completed all twenty as curated ten-card editions, enforced private ownership and rejected the 21st submission with `queue-full`. First/median/last completion times were 47.1s / 133.2s / 212.7s. CoinGecko returned HTTP 200 for all 1,300 burst requests, with eight actual requests in flight at peak and at most 430 starts in any rolling minute. Every provider cache-hit count was zero. Fresh source snapshots remained distinct, and source record ID multisets matched the control. The new single-wrap control was 33.8s; provider latency variance prevents claiming this setting is always faster for one user. Test libraries were isolated; the normal saved library contains no synthetic accounts. Normal preview health and the Clerk gateway were verified after restoration. X login bursts, heterogeneous histories, Cloudflare/R2 latency and simultaneous video exports are outside this measurement. Evidence and timeline: `outputs/trenchbook-capacity-load-2026-12-11/`. No commit, push or deployment.

**December 11 ingestion concurrency follow-up:** Pump/Fomo and independent CoinGecko work now overlap within a four-request, 300-RPM shared CoinGecko gate. Eight new tests cover pacing/cooldown, budget races, request concurrency, ordered cursor chains, stable enrichment merges, inherited decimal precision and provider overlap; all 197 Python tests pass. A fresh generation submitted through Aryan's actual signed-in source form completed in 28.796534s, versus 97.020050s for the earlier sequential job. All 65 CoinGecko requests returned 200 without retries. Source record ID multisets, activity totals and the ten selected cards match. The browser reached the new private ready page, `book-d3fe4b9670ae47468d000c7b0aa1ecc1`. Both runs used fresh provider reads; Fomo's session renewal occurred only in the earlier run. Direct stage spans, request metrics and comparison caveats are in `outputs/trenchbook-parallel-ingestion-2026-12-11/`. No commit, push or deployment was performed.

**December 11 X-login follow-up:** the development connection's custom X credential overrides were cleared after a validated dry run. X now displays the real authorization screen using Clerk's shared development client and callback, instead of rejecting the app before consent. X sign-in remains enabled. The production connection was read before/after and its configuration is unchanged. No X app settings, credentials or callbacks were changed in the X Developer Console. The full callback and signed-in walkthrough await the user's normal X consent; no impersonation or test-session link was used. The log-reading connector requested an additional `application_logs:read` scope; it was not granted or retried after the user objected, and diagnosis continued using the already authorized configuration access and ordinary browser flow. Evidence: `outputs/trenchbook-x-login-fix-2026-12-11/receipt.json`.

Reviewed December 9, 2026. **Implementation and backend checks pass; the authenticated browser walkthrough is pending.** This status is separate from the completed visual layout review below.

The consumer entry is now `http://localhost:8787/`. X sign-in leads to **Add your sources**, even when the account has older editions. The frontend no longer fetches global examples during sign-in. **My Trenchbook** is an explicit secondary destination and lists only the verified Clerk account's editions, jobs and exports. The Python entry on port 8766 redirects to the gateway; its personal APIs no longer silently fall back to `local-preview`. Only `--standalone-preview` enables that developer identity and its seeded library.

The existing account-scoped job pipeline refreshes submitted Pump/Fomo/wallet inputs, runs editorial selection and freezes the new result for that requester. A failed run cannot open an unrelated saved wrap. Consumer generation is enabled in the local Worker configuration without adding any admin role. That configuration has not been deployed.

Fresh provider verification used Aryan's supplied public Pump and Fomo profiles: 6 Pump requests, 18 Fomo requests and 65 CoinGecko requests, with zero cache hits. The initial deck review rejected all three proposals. Its payload omitted cover statistics, ranked position rows and some wallet facts behind rendered text. The corrected review supplies those facts and offers a compact edit without optional cultural captions. It keeps the existing support threshold. A paid deck-only retry, reusing candidate decisions and all source data, approved the full ten-card social-first deck. This is an operator backend verification, **not** a successful signed-in browser submission.

Deck review caches now identify their evidence contract, so a previous review cannot approve a changed proposal through cache reconstruction. Completed private editions remain frozen snapshots.

Verification: the Python suite, journey/music JavaScript checks, Cloudflare signature/ownership/header tests and Worker type checks pass. Regressions cover empty libraries despite seeded developer data, gateway-marker spoofing, source-first entry and preserved private result routes. Browser entry displays the native Clerk X sign-in. X rejects the development authorization request before callback despite an active X session; production uses a separate OAuth client and was not changed. A request for an explicitly approved short-lived development test session is pending; no test-session result is being presented as proof of OAuth.

Evidence: `outputs/trenchbook-personal-entry-2026-12-09/receipt.json`, `fresh-curated-wrap.json` and `selected-card-text.json`. No commit, push, deployment, production credential change or admin grant was performed.

---

# Design QA — complete desktop viewport contract

final result: passed

Reviewed December 9, 2026. This follow-up supersedes the earlier form-only fix: the user's library screenshot proved that allowing the other screens to scroll inside the frame did not meet the intended desktop behavior.

## What changed

`web/desktop.css` now owns a single height contract for every desktop view. The header/footer take their allotted rows and the remaining content area is a size container. Each composition sizes its typography, imagery, gaps and controls from that actual area. It does not rely on another viewport minimum or a scrolling main pane.

- Library: bounded featured edition, full book preview, play/share actions, latest video and archive entry all fit together. Complete edition/video/job history is available through **All editions & downloads**, instead of extending the main page below the footer. No records were deleted or discarded.
- Welcome, source form, ready, queue, progress and all recovery variants: common bounded two-column composition, with height-aware copy and illustrations.
- Finale: a desktop two-column recap and actions, retaining the vertical phone composition.
- Share: the preview and all format/privacy/export controls fit beside each other. Music/motion settings use an explicit dialog so opening them cannot push the create button out of view.
- Completed exports: full media preview beside download, copy-caption and navigation controls.
- Player: navigation, card, playback and sharing controls occupy definite grid rows. Sound is in the navigation bar rather than absolutely positioned against a differently sized card.
- Sign-in: existing Clerk appearance and OAuth integration are retained; the entrance frame and typography respond to available height.
- Secondary collection/receipt/selection dialogs keep their heading and actions visible while their genuinely long content can scroll. Focus returns to the new archive/settings controls after closing.

The source-form-only overrides were removed from the bottom of `journey.css` and incorporated into the shared desktop stylesheet. No backend ingestion, provider credential, wallet calculation, auth authorization or export-rendering behavior changed in this follow-up.

## Source and comparison evidence

Latest regression target: `/var/folders/8r/w56fq6zs4w3_ng6gb68p8zp80000gn/T/codex-clipboard-5fd18736-811b-4fc7-b0c3-914ecf50c629.png` (laptop browser chrome included). The eleven approved mockups under `/Users/aryan/Documents/ChatGPT/onchain-wrapper/outputs/trenchbook-flow-mockups-2026-12-08/` remain the visual language; the latest user instruction requires the laptop compositions to fit one viewport.

Evidence directory: `/Users/aryan/Documents/ChatGPT/onchain-wrapper/outputs/trenchbook-all-screen-fit-2026-12-09/`.

- `library-comparison.jpg`: before and after together at the same 1510 × 834 CSS viewport. The before capture is cropped to that viewport; both halves are uniformly scaled to 755 × 417. The obscured video row in the initial layout is fully visible in the result.
- `desktop-overview.jpg`: library, ready, player, finale, share and completed-export captures in one comparison input, all from actual browser rendering at 1510 × 834.
- `library-actions-focused.jpg`: native-pixel focused comparison region covering the download/archive controls. Full source captures retain every pixel and the output directory contains every tested screen at every tested size.
- `mobile-player.jpg`, `mobile-receipt.jpg`, `mobile-moments.jpg`, `mobile-archive.jpg`: phone regression evidence at 390 × 844. These are full-page captures of naturally scrolling mobile documents; they are not presented as fixed-height desktop captures.

These artifacts were opened and visually inspected. The responsive desktop adaptations are intentional: the mobile-only finale/export mockups are expressed as two-column laptop compositions rather than squeezed into a tall scrolling page.

## Layout matrix

**174 / 174 checks passed:** 29 screens/states at each of these six CSS viewports, all at browser capture density 1x:

- 1024 × 768
- 1280 × 640
- 1280 × 720
- 1366 × 768
- 1510 × 834 (the reported laptop size)
- 1728 × 1000

States: library; ready; finale; video/X/moment sharing; completed video export; source form; player; welcome; sign-in; queued; active progress; profile recovery; insufficient data; rate limit; interrupted and failed creation; queued/rendering/failed/interrupted exports; library with pending work; missing edition; completed X and portrait image exports; partial-history ready; connection failure; and disabled creation with its beta notice.

`all-layout-checks.json` records every result, viewport, document dimensions, panel client/scroll dimensions and clipped-element check. `layout-probe.js` preserves the read-only DOM inspection function. It checks the document and main content regions, plus visible controls, headings, labels and paragraphs against their viewport and clipping ancestors. It does not pass a page merely because body overflow is hidden. The only geometry tolerances beyond 2px are the existing 7px button-border flourish and 9px archival crop marks, which stay inside the outer viewport and are not scroll surfaces.

The primary library at 1510 × 834 has a 1510 × 834 document and a 1408 × 673 content region with identical client/scroll dimensions. Its feature, edition and bottom actions also have no vertical overflow. The other primary pages meet the same contract.

Transient queue/progress/failure and empty-account/sign-in/partial-history conditions use explicit isolated local fixtures on ports 18966–18968, with temporary state. The sign-in fixture verifies layout, not a new live OAuth round-trip. Real stored editions, actual PNG generation, the completed MP4 and private archive/settings APIs were used on port 8766. Fixtures were never added to the main review account and the helper servers were stopped after verification. The disabled-creation notice was also moved into the existing reserved feedback row so it cannot add an extra overflowing form row.

## Functional and visual review

- Archive opened all four current records (two editions and two completed videos); selecting Frank's older edition loaded its actual eight-card ready screen.
- Music was switched off and back on through the new dialog; the summary changed accordingly and saved choices were confirmed. The original music/motion/amount/handle settings and nine-card selection are preserved for review.
- Mobile player sound/navigation remained within the phone viewport. Receipts, moment selection and archive opened/closed correctly; the moment-selection apply action remained available while the long list scrolled inside the dialog.
- Final real-page console check reported no errors/warnings. Expected negative fixtures were separate from the main account. Temporary viewport overrides were reset.
- 182 Python tests and two existing recap/privacy JavaScript tests passed after the changes. JavaScript syntax and `git diff --check` passed. This layout fix did not require another provider collection or paid editorial run.

Fidelity surfaces: existing Barlow Condensed/DM Sans/IBM Plex Mono/Instrument Serif families, archival rules, obsidian/bone/emerald/vermilion tokens, real raster engravings, actual token/profile imagery and trader-facing copy are retained. Spacing now responds consistently to height. Images keep their intended aspect ratios; the card player/export remain canonical 9:16. No new dashboard chrome, decorative rings or fabricated statistics were introduced.

## Finding history and completion

**Resolved P1:** only the source form had a true fit-to-height composition; the library still clipped its next row and other views could scroll inside the shared frame. The new screen-specific grids, bounded previews and explicit secondary views resolve that across the entire primary flow. The all-screen matrix and opened full/focused captures are the post-fix evidence.

No actionable P0/P1/P2 viewport-fit findings remain in the tested desktop range. Phone/tablet layouts keep natural scrolling, and extremely short windows below 600px retain an accessible reading fallback. No commit, push, deployment or production configuration change was performed. The real local preview remains running on port 8766.

---

# Design QA — laptop viewport fit

final result: passed

Reviewed December 9, 2026. Follow-up to the user's laptop screenshot of `/create`.

## Finding and fix

**Resolved P2:** the desktop source stage used a viewport minimum plus fixed vertical padding, form margins and header/footer height. At the screenshot-equivalent 1510 × 834 CSS viewport, the document measured 1108px and the submit button extended from y=819 to y=901. The earlier visual pass missed this source-form overflow at laptop height.

The desktop frame now has a definite viewport height and header/content/footer grid. The source form fills the remaining content space; its heading, gaps, rows and action height respond to available height. The source-screen footer is omitted, consistent with the source-form mockup. All fields, validation, submit/back actions and public-data note remain visible. This fixes the sizing rather than simply hiding an offscreen button.

Source evidence: `/var/folders/8r/w56fq6zs4w3_ng6gb68p8zp80000gn/T/codex-clipboard-f8744e2c-167b-4929-a6c8-d846aa82d396.png` (browser chrome included). Approved visual language: `/Users/aryan/Documents/ChatGPT/onchain-wrapper/outputs/trenchbook-flow-mockups-2026-12-08/02-add-sources.png`.

Browser evidence directory: `/Users/aryan/Documents/ChatGPT/onchain-wrapper/outputs/trenchbook-laptop-fit-2026-12-09/`.

`comparison.jpg` puts the real before/after viewport captures together. The before full-page image is cropped to the same 1510 × 834 viewport; both comparison halves are uniformly scaled to 755 × 417. Raw screenshots and `measurements.json` preserve the actual dimensions. `after-1510x834.jpg` also shows the complete form and actual resolved profile feedback.

## Verification

- At 1510 × 834: document 1510 × 834, content area 730/730px client/scroll height, form 479/479px, submit bottom y=749. No page or form scrolling.
- Also verified without page or form overflow at 1280 × 720, 1366 × 768, 1440 × 768, 1512 × 832 and 1728 × 1000. Submit and reassurance remained inside the viewport.
- At 1024 × 768: all fields/actions fit; the document remains exactly 768px tall.
- At 1280 × 640: the compact treatment keeps form client/scroll height at 359/359px; reassurance ends at y=601.
- An unusually short 1280 × 600 window allows 23px of internal content scrolling, keeping controls accessible. The document itself remains 600px tall.
- Blank-submit validation was exercised at 1280 × 720; feedback and submit stayed visible without page scrolling. Public profile resolution was checked again at the target laptop size.
- At 390 × 844, the form retains natural vertical mobile scrolling. Inputs remain touch-sized; nothing is cropped to force a phone into the desktop composition.
- Ready view at 1280 × 720 has no page/content overflow and its play action remains visible. Long saved archives scroll within the framed content area, and opening Frank's older edition from that area was tested successfully.
- No browser console errors/warnings in the final check. Viewport override reset. `git diff --check` passed.

## Fidelity review

The condensed heading, mono field labels, serif subtitle, emerald action and generated writing-hand asset are preserved. Desktop typography now scales with height instead of consuming the same space on short and tall windows. Inputs and focus rings remain readable; the illustration stays behind the form rather than dictating document height. The paired viewport comparison was opened and reviewed, including the lower controls and reassurance.

No actionable P0/P1/P2 findings remain for this reported laptop issue. No backend behavior, credentials, deployment, commit or push changed during this fix.

---

# Design QA — full consumer flow

final result: passed

Reviewed December 9, 2026. This result covers the local consumer flow and visual implementation. It does not assert production release readiness or that every new dataset will pass the editorial quality gate.

## Visual truth and evidence

Approved source directory: `/Users/aryan/Documents/ChatGPT/onchain-wrapper/outputs/trenchbook-flow-mockups-2026-12-08/`, using the exact eleven final images in `manifest.json`.

Implementation: `http://127.0.0.1:8766/`. Evidence directory: `/Users/aryan/Documents/ChatGPT/onchain-wrapper/outputs/trenchbook-flow-implementation-2026-12-09/`.

Every source and implementation was opened and compared together in the paired images below. Desktop references are 1487 × 1058; the browser was set to that same CSS viewport. Mobile references are 852 × 1846, normalized to 390 × 844 for comparison with the 1x browser capture. Native full-page capture dimensions are retained in `capture-manifest.json`; paired comparisons crop those captures to the tested viewport without squeezing a longer page. Extra account history and secondary options continue below the viewport through normal scrolling.

| State | Implementation capture | Paired comparison |
| --- | --- | --- |
| First-time home | `01-home-desktop.jpg` | `01-comparison.jpg` |
| Add sources, verified profiles | `02-sources-desktop.jpg` | `02-comparison.jpg` |
| Queued | `03-queue-desktop.jpg` | `03-comparison.jpg` |
| Reading and choosing chapters | `04-progress-desktop.jpg` | `04-comparison.jpg` |
| Curated story ready | `05-ready-desktop.jpg` | `05-comparison.jpg` |
| Story player, chapter 3 of 9 | `06-player-mobile.jpg` | `06-comparison.jpg` |
| Finale, chapter 9 of 9 | `07-finale-mobile.jpg` | `07-comparison.jpg` |
| Video sharing choices | `08-share-mobile.jpg` | `08-comparison.jpg` |
| Completed video and download | `09-export-ready-mobile.jpg` | `09-comparison.jpg` |
| My Trenchbook | `10-library-desktop.jpg` | `10-comparison.jpg` |
| Provider recovery | `11-recovery-desktop.jpg` | `11-comparison.jpg` |

Focused comparisons: `focused-source-form.jpg` compares labels, verified profile feedback, actual portrait and input treatment; `focused-card-values.jpg` compares the cashtag, token image, multiple and historical-price attribution. The full views and focused crops were visually inspected, not inferred from filenames.

The empty home and stable queue/progress/provider-recovery images use an isolated temporary instance on port 18966 with explicit visual-state fixtures. That instance uses the real frontend and Handler, with separate temporary state; its fixtures never entered the main review library. Actual generation, retry, saved editions, privacy, selection, receipts, PNG/X exports and MP4 rendering were exercised on port 8766. The isolated fixture server was stopped after capture.

## Findings and comparison history

No actionable P0/P1/P2 issues remain in the local journey. Earlier browser findings and fixes:

1. **P1 — Desktop headlines wrapped into extra lines.** Applied the condensed display treatment and explicit two-line composition to the welcome and ready headings. The updated home and ready comparisons show the intended hierarchy and wrapping. Added a shorter-window treatment: at 1280 × 720, the ready CTA ends at y=512 and the library play CTA at y=645.
2. **P2 — The library illustration overlapped identity and heading text.** Repositioned the byline and lowered the monochrome engraving. The final library comparison retains the separate edition, book, play/share and saved-video regions without the overlap.
3. **P2 — Mobile player controls and share actions sat below the primary reading area.** Sized the live 9:16 renderer against viewport height, removed permanent tester panels and gave sharing a full-width action. The final player capture shows the complete card and its share/receipt controls. The shorter desktop player share button ends at y=648 in a 720px viewport.
4. **P2 — Finale and sharing previews left too little room for the actions.** Reduced the bound preview size, tightened headline/section rhythm and moved optional music/motion controls into a disclosure. Both the create action and edit-moments entry remain reachable with normal keyboard/touch navigation; secondary options use normal vertical scrolling.
5. **P0 — The finished video blob was blocked by CSP.** Added only same-origin/blob media sources to both local and Worker policies. The final video loaded at 1080 × 1920, played through the native player and downloaded successfully. CSP and verified-header forwarding have regression coverage.
6. **P2 — Historical peak prices lacked the positive/negative color treatment.** Split entry and later-price labels in the existing card renderer; the later price uses its actual numeric comparison. The $X7 peak text is `#00E878`, while the starting price stays bone. The final MP4 was rendered again after this change.
7. **P2 — Provider recovery actions wrapped on the reference desktop viewport.** Removed the inherited width cap from that action group. Try Again and Edit Profiles now share y=690 at 1487px width, with the back link below.

The working captures were replaced by the final captures after each fix; early observations above refer to the initial browser passes, not separately retained baseline files. Post-fix evidence is the named paired capture for each state.

## Fidelity surfaces

- **Fonts and typography:** existing Barlow Condensed display, DM Sans, IBM Plex Mono and Instrument Serif are loaded locally. Main headings, italic commentary, mono source labels and button hierarchy follow the approved system. Actual long handles/profile URLs retain native input scrolling and verified identity feedback. No engineering labels were added to card faces.
- **Spacing and layout:** archival border, header, large editorial column, engraved book region and emerald primary action are preserved. Desktop, 900 × 1000 tablet and 390 × 844 phone states were checked; 1280 × 720 received a separate height check. No fixed tester rail or global public-profile selector remains in the consumer flow. Deliberate crop-mark bleed is clipped horizontally.
- **Colors and tokens:** obsidian `#09090B`, bone `#F2EFE9`, emerald `#00E878` and vermilion `#E52E2A` remain the source tokens. Positive/negative price and result colors are semantic. DOM/computed values were checked directly; raw browser JPEG colors are not treated as calibrated measurements of the generated reference's lighting/glow.
- **Image quality:** generated raster assets supply the bound book frame, writing hand, queue, progress and recovery illustrations. Existing Liberty/oracle engravings, token logos and platform-matched portraits remain real assets. Numbers, cashtags, handles and recap highlights are rendered from the actual model beneath the transparent book frame. They are not baked into a sample image. Phosphor icons are vendored with their MIT license.
- **Copy and content:** the primary screen headings/actions follow the approved mockups. Dates, handles, sources and chapter counts use actual records. The five progress stages reflect the backend's real stages. Historical call peaks stay separate from Fomo-reported results and wallet calculations. Unsupported balance history has a coverage entry rather than invented metrics.

## Functional validation

- Source form accepts a wallet and/or public Pump/Fomo profile. Blank submission and invalid-wallet feedback were exercised. Both supplied profiles resolved through the backend.
- Real combined ingestion read cached Pump/Fomo/CoinGecko sources. Two proposed decks were rejected by the existing Perplexity gate and correctly reached recovery, without publishing an uncurated edition.
- Frank's Fomo-only creation completed through the generic pipeline using cached source pages and saved an eight-chapter private edition. Aryan's existing reviewed nine-chapter model was saved as a frozen local edition for this review; it was not presented as a successful new combined regeneration.
- Leaving progress and returning to My Trenchbook retained the job. Restart, quota, idempotency, same-origin mutations, feature gating and account isolation were checked with focused tests.
- Story playback, pause/next/previous, finish/replay, receipts and the story-options menu were tested in the browser.
- Amount/handle choices survived reload. Removing the Fomo thesis removed its result from the recap and changed the count to eight; restoring it returned to nine. The reviewed nine-card selection and visible amounts/handle are restored for handoff.
- Actual PNG downloads measured 1080 × 1920 and X summary downloads 1600 × 900. Copy caption succeeded.
- Final MP4 job `24ab0454-30ff-4929-9787-266e02bf48cd` completed: 63.6 seconds, H.264 1080 × 1920 plus AAC, 10,118,603 bytes. It used the same selected chapters, animation plan and adaptive soundtrack. Native playback reported no media error, and `trenchbook-_0xaryan-wrap.mp4` downloaded successfully.
- Browser console: no errors/warnings in the final real preview check.
- Automated validation: 182 Python tests, two recap/privacy JavaScript tests and sixteen Cloudflare/auth tests passed. Cloudflare type checking and JavaScript syntax checks passed. `git diff --check` passed.

## Expected differences and limits

- Book previews preserve real card content and a reusable raster frame. Their perspective, paper texture and proportions vary slightly from the generated single-use mockups; the player and downloadable story remain canonical 9:16.
- The standalone local account uses an engraving in the account position. Authenticated Clerk accounts retain the native account control and their actual public X identity. Live X OAuth was not repeated in this visual pass; signature, issuer, origin, expiry, privilege and header-spoof boundaries were tested.
- This is a local review, with private account-scoped editions and downloadable media. It does not add public redacted share links or publish posts. Production consumer generation remains disabled until a reviewed release enables it. No live Cloudflare/Clerk settings were changed.
- Fresh authenticated creation is configured to refresh providers; current end-to-end generation evidence used cached source pages in the standalone local preview. New combined editorial approval remains dataset-dependent, and the two rejected runs are preserved under `qa-failed-jobs/` in the evidence directory.

## Implementation checklist

- [x] All eleven approved states represented and paired with browser captures.
- [x] Real backend jobs/library/preferences/exports connected.
- [x] Existing card, receipt, motion, adaptive music and export engines reused.
- [x] No account granted operator/admin access.
- [x] Main preview remains running; temporary viewport overrides reset.
- [x] No commit, push, deployment or production configuration change.

**Follow-up polish (P3):** regenerated engravings can be art-directed further for an exact perspective/texture match; the profile form's small mono feedback can be tuned after user review. These do not block reading, creation, recovery or sharing.

<!-- PREVIOUS QA HISTORY -->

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
