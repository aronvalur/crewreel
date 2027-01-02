# Log

## 2026-11-25 — run 1 (repo not attached; work kept in claude.ai project doc `claude/crewreel-run-handoff.md`)
- Shipped (locally, not pushed): Template 1 "Driveway Before/After" 15 s 9:16; deterministic HTML overlay (`seek(t)`), Playwright frame renderer, numpy compositor, ffmpeg sound bed + whooshes, loudnorm −16 LUFS. Safe zones (top 300 / bottom 520 px). Tags hide under the divider.
- Better: pipeline proven end to end (render ≈ 90 s per 15 s reel on CPU).
- Grade: D+ (no real footage, no VO, no app).

## 2026-11-25 — run 2 (manual fire; repo created but still not attached to the task → push 403)
- Prepared repo contents locally: these four docs + pipeline code. Saved docs to project under `claude/crewreel-repo/` so the first attached run can commit them verbatim.
- Grade: D+ (unchanged; blocked on repo access).

## 2026-11-26 — run 3 (push still 403: repo not in the task's authorized set; full repo mirrored to project `claude/crewreel-repo/`)
- Shipped: plan-driven render engine. Templates now declare per frame which footage layers sit under the graphics (`window.__plan`: src, clip time, Ken Burns zoom/focus, split mask with feather, alpha, blur, dim) — the compositor is generic, new templates need no Python.
- Shipped: before/after **auto-align** (`render/align.py`): ORB+RANSAC, rotation×translation grid search on low-pass luminance, pyramid ECC refine, confidence gate → fallback to crossfade. "Meet halfway" warp halves the crop zoom (1.17 → 1.085). Verified on placeholder footage shot 8 % off and 1.5° rotated: paver joints line up across the divider.
- Shipped: Template 2 "House Wash Transformation" (20 s: hook pull-out, 3 numbered action steps + method plate, soft light-sweep reveal with 220 px feathered edge, 2 detail push-ins with labels, end card).
- Shared template lib (`templates/_lib`: motion easing, word-rise with blur, end card over blurred/dimmed after frame, centred logo/CTA/URL pill). Stronger scrims + text shadow for legibility on light siding.
- Audio: synthesized I–V–vi–IV pad + soft arpeggio + felt pulse at 100 bpm, filtered-noise whooshes on every cut, low thump on the reveal, ElevenLabs VO hook (env vars) with ducking, loudnorm. Template VO lines written.
- Tests: 7 pytest (alignment recovery/rejection, halfway transform math, audio length, plan determinism for both templates, 2 s end-to-end render). All green.
- Render time: 15 s reel ≈ 100 s, 20 s reel ≈ 135–155 s on CPU.
- Grade: C− (up from D+): two templates render with aligned reveals and a real end card; still no real footage, no VO voice chosen, no app.

## 2026-11-26 — run 4 (first run with push access; repo bootstrapped from the project mirror)
- Bootstrapped aronvalur/crewreel from `claude/crewreel-repo/` in the project; all 7 existing tests green, pushed to main.
- Self-review (rendered both templates, read frames): (1) nothing handled real phone footage — HDR, rotation, EXIF, landscape and letterboxed clips would come out grey, sideways or blindly centre-cropped; (2) before/after seam drifted during the reveal (align on frame 0 only); (3) no VO/captions (blocked on key).
- Pulled a real CC BY clip from Wikimedia Commons (rotary nozzle on red pavers, 720p letterboxed with burned-in "Slow 40x" text) for internal testing only (gitignored, never in customer reels).
- Shipped `render/ingest.py`: HDR (HLG/PQ) → SDR tonemap, rotation flag, EXIF photos, letterbox/pillarbox removal (flat-and-black test so deep shadows are never cropped), landscape → 9:16 crop that follows the action as a calm, speed-limited pan. On the Commons clip: bars and burned-in text gone, crop follows the spray.
- Shipped subject-aware text: the real clip showed the method plate sitting on the nozzle (the hero). Ingest now records a per-clip vertical activity profile; templates pick the plate zone from motion + centre-subject prior (plate high by default on action shots, low only when action is up top), and the plate exits after reading time so the action breathes.
- Shipped footage quality gate (crew-friendly re-shoot hints → `<out>.footage.json`) and blended slow-motion fill for clips shorter than their slot (no more frozen last frames).
- Shipped `render/stabilize.py`: each before/after take locked to its own frame 0, composed with the alignment, one shared crop zoom. Measured handheld drift 29–30 px → <1 px; paver joints run straight across the divider for the whole reveal.
- Bundled Inter Display (OFL) so type is identical on any render machine; plate re-measured after fonts load.
- Tests: 7 → 23, all green. Render: 15 s reel ≈ 155 s on CPU (ingest + stabilise added ~40 s).
- Self-check notes that changed direction: (a) ~40 min: planned captions first, but the templates are text-driven, so captions add little until VO exists; real-footage robustness was the bigger unknown → switched. (b) first plate-avoidance version used motion only and still covered the nozzle (tool is static relative to camera, spray mist dominates motion) → added centre prior and flipped the default zone. (c) first seam test used phase correlation across dirty/clean pavers and aliased on the repeating grid → measured each take against itself instead, and made placeholder takes wobble independently (they shared one wobble, which hid the bug).
- Grade: C (up from C−). The pipeline now survives real phone footage and the reveal holds registration; still no customer footage, no VO voice, no app.

## 2026-11-26 — run 5 (daytime, started by Aron: "keep going, not only at night")
- Shipped render speed-up: overlay frames whose DOM is unchanged reuse the previous PNG (220/450 on driveway), CDP fast capture, compositor decodes each overlay once and blends only rows with graphics. 15 s reel 159 s → 91 s on 2 cores, PSNR 64 dB vs old path.
- Shipped the core job → reel flow: `web/` (Next 15) with Business profile, New reel (style, footage slots with crew shot guidance + previews, optional words, upload progress), job page (polls, then reel + download + ready-to-paste caption + "For next time" re-shoot tips), reels grid with mid-reveal posters. `worker/worker.py` claims queued jobs and renders them. File-based job store so it runs with zero accounts.
- Verified end to end in an iPhone-sized browser with the real Commons clip: setup → upload 3 clips → reel in 115 s, tips shown ("low resolution", "filmed sideways").
- Fixed from looking at the screens: poster grabbed while the divider was still far left (now split at 50 %); caption read awkwardly and dropped the method line when blank; one giant card per row on phones (now 2 columns); video streaming threw an uncaught "Controller is already closed" on aborted range requests (custom stream with cancel).
- Found: Render's free tier (0.1 CPU, 512 MB) cannot run the render worker (Chromium + 1080×1920 float frames; a reel would take 30+ min if it fit at all). Added to NEEDS_ARON as a decision.
- Then: uploads now stream per clip straight to disk (draft → PUT per clip → queue); server memory flat during a 300 MB upload; browser flow re-verified.
- Tests: 23 → 31, all green.
- Self-check: chose app skeleton over captions/VO again because VO is blocked on a key and the end-to-end flow is the next biggest gap; kept the store file-based to avoid needing any account.
- Grade: C+ (up from C). A contractor can now go from clips to a postable reel with caption in one flow, locally. Not deployed, no VO, no real customer footage yet.

## 2026-11-26 — run 6 (daytime; Aron: "be independent, make the decisions yourself")
- Recorded the rule in `docs/DECISIONS.md` and updated the nightly task's prompt to follow it. Decided every open item: render host = GitHub Actions; voice = ElevenLabs "Blain – Conversational Ad Voice"; ElevenLabs budget ≤400 chars/run and only while >8,000 remain (protects Aron's daily Short); stock VO per template; mix targets.
- Shipped real voiceover: one take per template (335 credits total, cached in `assets/vo/`), split on its pauses, each line placed at its template time, every word timed from the audio (phrase/pause-aware). Worker uses the stock take automatically.
- Shipped word-timed captions (`_lib/captions.js`) for VO lines no on-screen text carries (driveway: "Same morning.").
- Fixed the mix (found while measuring the first VO render): echo was applied to the whole mix including the voice; levels weren't set relative to the voice; output was −17.5 LUFS. Now voice −18 dBFS, bed ~15 dB under speech with smooth ducking, echo on music/fx only, look-ahead limiter + measured gain → −14.2 LUFS, true peak −1.6 to −1.8.
- Shipped CI (`ci.yml`: web build + full pytest) and `render-samples` (renders both templates with VO on GitHub's free runners, attaches reels + contact sheets).
- Tests: 31 → 34; CI green on GitHub Actions; render-samples produced both VO reels on the free runner in ~7 min.
- Self-check: wanted per-job VO with the business name, but that needs a product API key (account action); stock VO with generic lines gets 90 % of the value for free today.
- Grade: B− (up from C+). Reels now have a real voice, captions and a broadcast-level mix; the app flow works locally; CI renders on free infrastructure. Still not deployed online; no real customer footage.

## 2026-11-27 — run 7 (nightly)
- Self-review (tests + rendered both templates on placeholder footage, read frames). Weakest: (1) house-wash
  hook and result line sat right on the window (the subject); (2) detail close-ups went to hard-coded spots
  with labels ("Windows") that could be wrong on real footage; (3) only two job types, and the online path
  still had no way to render off the web box. Also found: render.py crashed when the output folder was
  missing; reader ffmpeg spammed "Broken pipe".
- Shipped `render/focus.py`: before/after change map picks the close-up points where the clean-up shows most;
  per-band "busy" profile moves hooks/result lines off windows, doors and rooflines (deeper bottom scrim when
  text goes low). House-wash close-up 1 is now an up-close before→after wipe at the strongest change.
  Verified on frames: hook and "Same day. No damage." now sit on plain siding under the window.
- Shipped template 3, **Roof soft wash** (18 s): tilt-down hook, two action clips + method plate, ridge-to-gutter
  rinse wipe with a light band on the edge and BEFORE/AFTER chips handing over, result line synced to the VO,
  up-close wipe, end card. Compositor got vertical masks. Stock VO take (Blain, 210 credits), −14.3 LUFS.
  Roof placeholder footage added. Wired into web picker, worker, render-samples.
- Shipped remote rendering: `worker.py --remote github` ships a job's clips to a temporary pre-release,
  dispatches `render-job.yml`, polls, downloads reel/poster/report and deletes the release + tag. Tested against
  a fake GitHub API (4 tests); the workflow's render path verified for real on GitHub (self-test dispatch,
  roof reel rendered in ~2.5 min, artifact 17 MB).
- Shipped pre-upload footage check on the New reel form (short / sideways / low-res, per-slot minimums).
  Checked in an iPhone-sized browser.
- Shipped golden frames (`scripts/golden.py`, 12 frames) as a visual regression test.
- Tests: 37 → 55, all green locally (incl. the 5 web tests).
- Self-check notes that changed direction: (a) ~45 min: after the focus work I weighed the online beta vs a
  third template; picked the template (reel quality + market) first, then built the render hand-off as a
  finished slice instead of deploying, because (b) Render free's disk is ephemeral and the service sleeps, so
  deploying without a bucket would lose customer uploads — not worth shipping. (c) Commons returned 429 on
  every call; stopped after two tries instead of burning time.
- Grade: B (up from B−). Three job types, close-ups and text placement now driven by the actual footage, and
  rendering can run on free GitHub runners from a web box. Still not online (needs a bucket), still no real
  customer footage.

## 2026-11-28 — run 8 (nightly)
- Self-review: 55 tests green (after fixing a sandbox-only Playwright mismatch, no repo change); rendered all three
  templates on placeholder footage and read frames. Weakest: (1) end card — dead lower half, ghosted blurred
  footage behind the logo, CTA only in the last ~1.5 s, i.e. the conversion frame was the weakest frame;
  (2) driveway sat on one 5 s action clip with nothing happening; (3) no window-cleaning reel although window
  cleaners are a third of the target market — and the reel's CTA link pointed at a page that didn't exist.
- Shipped **end card rebuilt for conversion**: before|after proof card (compositor `box` layers: footage
  cover-cropped into a rounded card on the focus point, soft shadow), logo + name row, big accent CTA button
  readable by 0.8 s with one pulse, URL. Long names shrink then wrap to two lines (tested). Default CTA copy
  "Get a free quote".
- Shipped **driveway re-paced**: 4 s action, then an up-close wipe at the focus point; VO lines re-timed from the
  cached take (0 credits).
- Shipped **template 4, Window cleaning** (16.4 s): spotted-glass hook, scrub + squeegee steps, a crisp wipe
  ridden by a drawn squeegee (rubber blade, channel, wet sheen), up-close squeegee pass, end card. Stock VO
  (Blain, 184 credits; 11,111 left before). Glass placeholder footage. Wired into web, worker, CI, remote.
- Shipped **quote page `/q` + Quotes inbox**: proof strip (tap to watch), service chips, name / phone-or-email /
  address / notes, honeypot; requests stored with the reel that sent them (`?r=<reel>` in captions);
  per-reel tally; nav badge. Captions/end cards default to the built-in page.
- Shipped **guided camera** in the New reel form: viewfinder with shot hint, thirds, level line, upright and
  steady nudges, a length ring that turns green when the slot is covered, before-as-ghost for the after shot;
  clips persist on the phone (IndexedDB) so the after can be filmed hours later. E2E test with a fake camera.
- Shipped **4:5 feed version**: templates take text safe zones from `M.safe(P)`; `--frame feed` crops the
  composite to 1080x1350; opt-in per job; works in local and remote (GitHub) rendering. Test: every visible
  text element stays inside the crop across all four reels.
- Shipped **sign-in** (CREWREEL_PASSWORD, signed cookie; quote page, form post, reels and posters public).
  Upload route checks the cookie itself (middleware would buffer 500 MB bodies — caught by the streaming test).
- Shipped Google Business post + review-request text per job (optional review link), poster download.
- Shipped reveal foley (squeegee swish, roof rinse; meta.sfx), whooshes de-fizzed and 2 dB lower; hooks visible
  on frame 0; byline (logo + business name) under every hook.
- Shipped **new-quote alerts** on the contractor's phone (Web Push; VAPID keys made on first use, no accounts) and
  an installable app (manifest + icon) so iPhones can receive them from the home screen.
- Shipped **template 5, Deck cleaning** (16.4 s): eight board bands wipe clean in a cascade with a wet sheen on each
  edge; rinse foley; stock VO 183 credits (run total 367/400).
- Verified end to end: New reel form (windows, feed on) → worker → reel + 4:5 feed + poster + texts on the job
  page; remote path verified on GitHub (render-job self-test with feed: both files produced).
- render-samples is now manual-only (auto on every push would have cost ~3,000 Actions min/month).
- Tests: 55 → 77, all green locally; CI green.
- Self-check notes that changed direction: (a) after the windows template I picked the quote page over the
  4:5 feed because every reel's CTA pointed at a 404 — the product's promise is quote requests; (b) noticed
  render-samples per push would eat the free minutes meant for customer reels → manual; (c) once the quote
  page collected homeowners' phone numbers, sign-in jumped ahead of the feed version (no going online
  without it); (d) checked the foley by measurement (momentary loudness) since I can't listen.
- Grade: B+ (up from B). The reel's last frame now sells, the job→reel→quote-request loop exists end to end
  with attribution and phone alerts, five job types, feed format, guided filming. Still: no real footage, not online.

## 2026-11-29 — run 9 (nightly)
- Self-review: 66 tests green + 11 skipped (web not built in the sandbox; built it, all run now). Rendered all
  five templates on placeholder footage (5 in parallel OOM-killed two; re-ran them one by one) and read frames.
  Weakest: (1) the process section was a static slide: the same method plate for ~5 s with a tiny "01 — WASH"
  label floating detached in the corner; (2) close-ups were soft: every upload was downscaled to a 1080
  mezzanine, then zoomed 1.6-1.75x, so a 4K phone clip's detail was thrown away exactly where the reel shows
  the clean-up up close; (3) nothing protects an upload on a job site's bad signal: one drop = start over.
- Shipped **process rail** (templates/_lib/steps.js): step number in the accent + step name, and a segment bar
  that fills with each action clip, joined to the method plate as one column (both text zones, 4:5 feed).
  Stays after the plate fades, so the process never goes bare. Roof got steps (Soft wash, Rinse). 24 tests.
- Shipped **full-resolution close-ups**: push-ins at zoom >= 1.25 re-read the original upload at up to 2x (4K),
  warps scaled to match, area-downsampled; photos get a 2x detail crop at ingest. Test: 4K close-up >1.5x
  sharper (Laplacian) and registered to < 1 px against the mezzanine path. `--4k` placeholder option.
- Found and fixed a **colour bug in every reel**: each rgb->yuv hop used ffmpeg's BT.601 matrix under BT.709
  tags; a grass green came out 21 levels off after ingest alone and shifted again at the final encode
  (darker, hue-shifted greens and wood tones on every phone). Ingest, compositor and placeholder now convert
  with 709 and tag it; untagged HD uploads are read as 709. Test checks five swatches as a 709 player sees the
  final reel (<= 5 levels).
- Shipped **resumable uploads**: 8 MB chunks with offsets, server keeps partial clips, GET says how much
  arrived, out-of-step chunks refused (409), backoff + wait-for-online, "Signal dropped. Keeping what's sent
  and retrying…", second press reuses the draft; .part files never reach the job or the runner. Browser e2e:
  two forced connection resets on a 20 MB clip -> byte-identical clip, job queued.
- Looked for CC footage/music again: archive.org is reachable but has no CC pressure-washing footage; FreePD
  is offline; other CC0 music on archive.org has unverifiable provenance -> not used (DECISIONS).
- Measured render memory: peak ~2.1 GiB (1080 input), ~3.3 GiB (4K input), 180 s vs 212 s on 2 vCPU.
- Tests: 77 -> 110, all green locally (web build included).
- Self-check notes that changed direction: (a) while testing close-ups the 4K vs mezzanine comparison showed a
  colour mismatch; chasing it found the 601/709 bug, which affects every reel today, so it jumped the queue;
  (b) the close-up gain on placeholder footage is modest (it has little fine detail) — proved it with a
  high-frequency synthetic clip instead of trusting a look; (c) skipped NEXT #3 (email alerts) and #2 (online):
  both blocked on accounts.
- Grade: B+ (holds). Real, invisible-until-real-footage gains (colour accuracy, 4K close-ups, uploads that
  survive bad signal) plus one visible design upgrade. Still no real footage, still not online.

## 2026-11-29 — run 9b (parallel nightly, couldn't push; applied in run 11)
- A second run 9 shipped **music that follows the edit** (`render/music.py`: downbeat on the reveal, build + drop,
  drums out under the CTA), a stereo mix with travelling whooshes, and per-job music variety seeded by job id.

## 2026-11-30 — run 10 (nightly, couldn't push; applied in run 11)
- Shipped **landing page `/start`** (public): headline + trial CTA; the reel explained as an edit timeline instead of
  test footage; how it works; "Real footage. Nothing faked." + six outputs; five job types; pricing $49 (8 reels) /
  $99 (25 reels), 7-day trial; trial form; FAQ. Phone-first, no sideways scroll at 390 px.
- Shipped **trial sign-ups**: POST /api/signups (validation, honeypot), stored with utm_*/fbclid; `/signups` lists
  them behind sign-in. Wrote `docs/ADS.md` (three ad concepts). Tests 110 → 116.
- Grade: A- on completeness, B+ on what matters most (no real footage, not online).

## 2026-11-30 — run 11 (nightly)
- Push access works again. Restored runs 9b + 10 from the project patch (music arranged on the edit, stereo mix,
  per-job beds; landing page /start, trial sign-ups, ADS.md) as two commits; 116 tests green, pushed.
- Self-review (house wash on placeholder footage, 20 s, VO take): weakest were (1) end card backdrop: a flat dim of
  grey siding left a muddy mid-grey (#454545) behind the CTA; (2) close-ups cropped straight through a window at
  the frame edge; (3) "Same day. No damage." was spoken 0.8 s before the reveal, over the still-dirty wall.
- Shipped **graded end-card backdrop** (`render.tone`): blurred after frame scaled to one deep luma, colour kept as a
  tint, falloff to the bottom, a touch of the accent. Grey siding now ends on a deep green-grey; text contrast
  fixed for any footage. Test across grey/bright/dark/green inputs + WCAG check on the area line.
- Shipped **clean close-up framing** (`focus.edge_cut`): views whose most-zoomed crop border runs through a
  window/door are penalised. Proven on a synthetic wall (old code sliced the window; new doesn't). On the
  placeholder house the UI-zone limits leave no clean view, so the crop there is unchanged — honest limit.
- Fixed **VO timing** in house wash (result line after the reveal impact); test holds all five templates to it.
- Shipped **before/after colour match** (`render/match.py`): light + white balance graded from the unchanged parts
  (sky, trim, lawn), split halfway, capped, backs off when the "unchanged" pixels disagree, never shrinks the
  clean-up by more than 40 %. Synthetic tests pass (recovers a 1.25/1.18/1.09 relight to within ~3 %). The
  placeholder footage has grime on everything (even windows), so it correctly refuses to grade there: this one
  only proves itself on real footage.
- Shipped **monthly allowance** (Starter 8 / Pro 25): usage on the home screen, New reel warns before filming
  when none are left, API refuses past the limit; enforcement off until `CREWREEL_ENFORCE_LIMITS=1` (with Stripe).
- Real footage: Wikimedia Commons API answers now and lists real CC pressure-washing clips (rotary surface
  cleaner, Kärcher wand, driveway), but every media download from the build machine gets HTTP 429 (shared IP);
  stills via thumbnails work. Not used in any reel.
- Measured: render 188 s for a 20 s reel on 2 vCPU: overlay capture 67 s, composite ~100 s (decoder pipes +
  x264 waits dominate; numpy is ~12 s of it). Encoder preset change saves nothing measurable. Not worth chasing yet.
- Tests: 116 → 129, all green.
- Self-check notes that changed direction: (a) chased real footage first (Commons) since it's the #1 blocker —
  dead end after 3 tries, moved on; (b) dropped render-speed work after profiling showed no cheap win; (c) skipped
  the ad composition (NEXT #3) because every version would need test footage on screen.
- Grade: B+ (holds). Four real reel-quality fixes (two visible on any footage, two that only matter on real
  footage) and plan limits. Still no real footage, still not online.

## 2026-12-01 — run 12 (nightly, couldn't push: repo not in this run's authorized set; patch saved to the project)
- Self-review (deck template on placeholder footage, 16.4 s, VO take). Weakest: (1) the deck's "board by board"
  reveal used 8 fixed bands, so every band edge ran through the middle of a board: a staircase of half-cleaned
  boards, the one moment the template exists for; (2) the wet sheen ended in a hard bright edge just ahead of each
  wipe, and its first frames showed as a light strip at the left edge; (3) boards filmed running away from the
  camera (very common on decks) would get horizontal bands across them.
- Shipped **seam-snapped deck reveal** (`render/boards.py` + deck template): finds the gaps between boards in the
  aligned before/after (multi-width dark ridge, sheared profiles for a tilted deck, regular-spacing check, centre
  of the gap), up to 12 bands (narrow boards grouped, cuts still on seams). Each band's ends sit in a gap with a
  6 px edge, along the measured slope. Falls back to the old even bands when no clear seams.
- Shipped **boards running away from the camera**: one column per board, water runs down each board, left board
  first; sheen turns with it. BEFORE/AFTER tags now ask the board actually under them (was: assumed eighths).
- Compositor: `vmask` slope + `vfeather`, `mask` `mslope`; seam masks rescaled when the tripod lock crops more
  than the alignment did (seams would drift ~2–3 % at the frame edges otherwise).
- Sheen: fades out at its leading edge and at the board ends; no more hard bright strip.
- Checked on frames: placeholder deck (rows, slope -0.025 found) and a transposed version (columns): every band
  edge lands in a gap; tags agree with the board under them.
- Tests: 129 → 141, 125 pass + 16 web tests skipped (web not built here, untouched) (seam finder on synthetic decks: straight, tilted, perspective, grimy before, narrow boards,
  columns, flat, single mark; compositor slope; template bands/order/tags).
- Self-check notes that changed direction: (a) the first version took wood grain stripes (soft, periodic) for
  seams in columns — raised the gap contrast floor to 12 levels, test kept; (b) did not chase real footage this
  run (Commons downloads 429'd three runs running) — no new route found.
- Grade: B+ (holds; deck reveal from C to A- on placeholder footage). Still no real footage, still not online,
  and this run's work isn't on main until the patch is applied.

## 2026-12-01 — run 13 (nightly)
- Push works again: applied run 12's patch (seam-snapped deck reveal, boards running away from the camera), pushed.
- Self-review (windows + roof on placeholder footage, frames read): weakest were (1) the windows squeegee was one
  blade the full frame height sliding straight over the mullions — physically impossible, any window cleaner spots
  it; (2) the roof rinse was a 260 px feather plus a 300 px white band: a grey-white fog drifting down instead of
  water; (3) the windows close-up zooms 1.6x onto a mullion cross because the change score on spotted glass is
  tiny (2 vs ~14 on the roof).
- Shipped **pane-by-pane squeegee** (`render/panes.py` + windows template): finds mullions/transoms (white or dark,
  tilted ±4.5°, agreed by both visits, rejects siding/slivers), one blade per pane sized to the pane and stopping
  at the bar's edge, reading order, one blade at a time, lift-off fade, a squeegee sound per pull; up-close pass
  does the same under its zoom. Falls back to the old full-frame blade when there's no grid.
- Shipped **water-front rinse** on the roof: ragged front with runs, wet sheen right behind it, tilted with the
  shingle courses (reuses run 12's seam finder). Old vs new at the same frame: fog band vs a crisp running edge.
- Fixed the deck's vertical sheen skew sign (run 12); tripod-lock rescale now correct for zoomed close-ups.
- Tests: 141 → 157 (141 pass + 16 web skipped) (pane finder on synthetic windows: 2×2 white, 3-column dark, tilted, dirty before, one-visit
  bar, single pane, siding, sliver, widths; template pane order/bounds/blades/fallback; water front, ragged mask,
  wet sheen, roof template). All green (16 web tests skip: web not built here, untouched).
- Self-check notes that changed direction: (a) first pane version put two blades side by side at each mullion
  (overlapping pulls) and ran blades to the bar's centre — looked doubled on frames; changed to sequential pulls
  with lift-off and bar-edge stops; (b) Commons retry: API returned nothing, moved on in one try; (c) with time left, did
  the windows close-up too: centred on the pane with the most change, 1.32x instead of 1.6x when the change is
  faint (score < 3) — the shot now shows a pane of glass, not a blurred mullion cross.
- Grade: B+ (holds; windows reveal C → A-, roof reveal B- → A- on placeholder footage). Still no real footage,
  still not online.

## 2026-12-02 — run 14 (nightly)
- Self-review (house wash + driveway on placeholder footage, frames read; NEXT #10 audit). Weakest: (1) house wash
  revealed with a glowing white bar sliding left→right — nobody rinses a wall sideways under a light, it read as a
  PowerPoint transition; (2) every close-up except roof/windows (house, driveway, deck) was a 120–180 px soft blur
  sliding sideways across the surface — same fake look runs 12/13 removed from the main reveals; (3) the roof/house
  water front was a jagged "mountain skyline" (high-frequency sines + wide gaussians under a 70 px feather) and
  flashed past in ~0.4 s (cubic ease).
- Shipped **house-wash rinse**: top-down water front (as walls are rinsed), tilted with the siding courses from
  `boards.seams`, rinse sound, BEFORE/AFTER tags that follow the front, close-up rinses too. Light bar deleted.
- Shipped **surface-cleaner close-up on driveways**: compositor `passes` (union of capsules: straight-sided swaths
  with a round front where the disc is), three serpentine passes (up, down, up) with slight overlap, a synthesised
  surface-cleaner sound (hiss + 21 Hz spray-bar whirr). The stripes driveway customers recognise.
- Shipped **deck close-up on the boards**: the boards in view under the zoom wipe one at a time with crisp ends on
  their seams (seam → screen mapping incl. slope pivot under an off-centre zoom; tripod-lock rescale applies).
- Shipped **water front v2**: smooth sheet + 4–6 thin runs with round drip tips, 22 px edge; rinse paced
  0.4·linear + 0.6·sine (peak speed ~2.2x lower). Roof and house wash both.
- Checked on frames: house wash (front, tags, drips), driveway close-up (swaths, overlap, clean finish ~0.35 s before
  the end card), deck close-up (band edges in the gaps).
- Env note: a local `npm install` pins playwright 1.56 whose browser isn't on the build image; use the global
  playwright (don't `npm install` at the repo root on the build machine). Commons API: still 429, one try.
- Tests: 157 → 165 (149 pass + 16 web skipped).
- Self-check notes that changed direction: (a) planned to only do house-wash; frames showed the same soft-wipe in
  three close-ups, so did all three as small separate commits; (b) looked at the water front at full res after
  shipping house wash — the jagged edge was worse than I'd graded it in run 13, fixed it rather than moving on.
- Grade: A- (up from B+): no template has a fake-looking reveal left on placeholder footage; every reveal and
  close-up now copies the real tool (squeegee, rinse, surface cleaner, board by board). Still no real footage, still not online.

## 2026-12-03 — run 15 (nightly)
- **Push denied** again (aronvalur/crewreel not in this run's authorized repos; clone worked, main already had run 14).
  Commits saved as `claude/crewreel-patches/run15-2026-12-03.patch` in the claude.ai project.
- Self-review (driveway + deck on placeholder footage, frames read; web built, full suite incl. 16 web tests).
  Weakest: (1) every hook is 2.6–2.8 s of a still, dirty surface under text — the one moment that decides whether
  anyone keeps watching shows nothing happening; (2) driveway main reveal is still a generic slider (fine, but the
  only reveal that doesn't copy the tool — NEXT #10, waits for real footage); (3) end card sits still for its last
  ~1.6 s (low priority: reels loop, CTA pulse already there). Still no real footage; Commons still 429 (one try).
- Shipped **hook teasers**: driveway — one surface-cleaner pass cuts a single clean stripe (r 130 px at ~1.05x =
  the close-up's disc scaled to the wide shot) up through the focus at 1.05–1.8 s, holds to the cut, with the
  cleaner sound; deck — the one real board nearest the focus washes clean end to end on its measured seams at
  1.0–1.65 s, with a rinse. Both only when before/after are aligned (deck: only on measured seams). Checked on
  frames: stripe has the round front + straight sides; deck band fits the board, crisp in the gaps.
- Tests: 165 → 169, all 169 pass (web built this run, so 0 skipped).
- Grade: A- (holds; hooks B → B+ on two of five templates). Hook now shows the payoff in the first 1.5 s.
  Still no real footage, still not online, still no push.

## 2026-12-03 — run 16 (nightly)
- Push works again: applied run 15's patch (driveway + deck hook teasers) first, pushed, then built on it.
- Self-review (windows, house wash, roof on placeholder footage, frames read; full suite with the web app built).
  Weakest: (1) three of five hooks were still 2.5–2.8 s of a dirty surface with nothing happening; (2) every windows
  pull left a hard line down the middle of each mullion where the spotted half of the bar met the clean half — looked
  like a compositing seam, in the reveal, the close-up and the new teaser; (3) end card sat still for its last ~1.6 s.
- Shipped **hook teasers for windows, house wash and roof**: the squeegee pulls once across the pane under the focus
  (blade drawn, stops at the bars, squeegee sound); house/roof rinse one lane ~1/5 of the frame top-down through the
  focus with the water front, sticking to the footage under the hook's zoom/tilt, rinse sound. All five templates
  now show the payoff in the first ~1.8 s.
- Shipped **bar cross-fade**: compositor per-edge feathers; pane edges inside a bar fade over ~90 % of the bar, the
  moving blade edge stays 6 px. Frames before/after: the jog in the mullion is gone.
- Shipped **end-card push**: the proof card eases 1.15 → 1.22x after the divider settles (checked in 9:16 and 4:5).
- Checked on frames: windows hook (one pane clear, blade mid-pull), house + roof hook lane, full house-wash reel,
  windows 4:5 feed end card. Bars measured before vs after in the main reveal: aligned within 1–2 px.
- Tests: 169 → 173, all pass (web built, 0 skipped). Commons: 429, one try.
- Self-check notes that changed direction: (a) spotted the mullion "step" while checking the teaser and first
  suspected misalignment; measured bar positions (1–2 px) — it was the dirty-vs-clean bar seam, fixed that instead;
  (b) roof lane is low-contrast on placeholder streaks; left the width at .2 — real footage decides (NEXT #1).
- Grade: A- (holds; hooks B+ → A- across all five templates, windows seam fixed). Still no real footage, still not online.

## 2026-12-04 — run 17 (nightly)
- **Push denied** (aronvalur/crewreel not in this run's authorized repos; clone worked, main = run 16). Commits saved
  as `claude/crewreel-patches/run17-2026-12-04.patch` in the claude.ai project — apply it first next run.
- Self-review (driveway + roof on placeholder footage, frames read frame-by-frame around every cut; loudness checked:
  -14.1 LUFS, -1.7 dBTP). Weakest: (1) every reel cut from its bright close-up to an **empty dark frame**, the card
  fading in over it ~0.3 s later (frame 360 mean luma 34 vs 127 the frame before) — read as the reel ending early,
  in all five templates and the 4:5 feed; (2) the hook teaser's clean stripe/board/lane is dirty again in the main
  reveal (NEXT #3, needs real footage to judge); (3) still placeholder action clips, so the middle of every reel is
  untested on real pixels.
- Shipped **end card grows out of the last shot**: the close-up shrinks into the proof card (box, radius, framing
  move together, eased off the close-up so frame 1 isn't a jump), the blurred backdrop opens around it, then the
  before wipes in from the left to 50 %; chips follow the divider. Scrim fades with the "Up close" label over the
  last .3 s. All five templates pass their close-up's last framing.
- Found and fixed while checking frames: `box_alpha` was **only 50 % opaque inside a square-cornered box** (signed
  distance missed its inside term) — the first card frame came out as a dark, blotchy half-mix of before and
  backdrop. Also: `into_box` takes sub-pixel boxes (smooth growth, edge matches the alpha) and k x detail frames
  (area-averaged when shrinking); box layers use the detail reader while they still magnify like a close-up.
- Checked on frames: driveway 9:16 (per-frame change at the join 5 → 7 → 17 → 25 → 32, no jump; centre of the first
  card frame within 3/255 of the close-up), windows 4:5 feed (card lands in the crop band, chips, CTA).
- Tests: 173 → 175, 159 pass + 16 web skipped (+ box_alpha square corners, into_box detail/sub-pixel, end card grows out of the last shot in
  all five templates). Web not rebuilt this run (untouched), so its 16 tests skipped.
- Self-check notes that changed direction: (a) first render looked right in thumbnails; a full-res pair of the join
  showed the first card frame darker and blotchier — traced to box_alpha, not the framing; (b) outQuart start moved
  the box 18 % in one frame — looked like a jump at 30 fps; switched to an eased bezier.
- Grade: A- (holds; end-of-reel B → A-: the last 3 s now continue the story instead of restarting it). Still no real
  footage, still not online, no push this run.

## 2026-12-04 — run 18 (nightly)
- Push works: applied run 17's patch from the project first (end card grows out of the last shot), pushed, built on it.
- Self-review (all five templates rendered on placeholder footage, every join audited frame by frame, frames read
  at full res; 159 pass + 16 web skipped at start). Weakest: (1) a **brightness pump before the end card** — the
  text scrim lifted off the last shot 0.3 s before the join (house wash luma 122 → 185) and the backdrop then took
  it down to 81: a flash right where run 17 made the join seamless; (2) the **end-card proof reused the close-up
  point**, framed for a tall view: on house wash the wide card showed a strip of sliced window bottoms, on windows
  the divider sat beside a mullion (double line); (3) **teaser continuity**: the board / pane / lane the hook cleaned
  was dirty again when the reveal came back to the same shot.
- Shipped: scrim stays on across the join and leaves as the card lands (`EndCard.entrance`) — join now monotonic
  120 → 123 → … → 89. `focus.proof_point`: wide-view framing scored by the weaker half's change (both sides of the
  split must show the clean-up), harder slice penalty, divider ≥ 8 % of the width off vertical bars; scores faint
  change too (glass). Teaser continuity in deck/windows/house/roof (cascade + sheen, squeegee + its sound skip the
  unit; the lane holds under the sheet). Proof clip time carries on from the close-up's last frame (no jump back in
  time at the join). Poster = template's own `META.poster` (half clean mid-reveal; after the crossfade when
  unaligned — the old fixed second could land mid-crossfade = double exposure). `scripts/cutaudit.py` (cut / move /
  glitch / pump per frame; for real-footage renders). Copy: the picker + landing still said "light sweep" for
  house wash (gone since run 14).
- Shipped **unaligned reveal = zoom-through cut** (`M.zoomThrough`): when before/after can't be lined up (handheld,
  hours apart — likely the most common real case) every template used to crossfade two framings = a double
  exposure mid-reveal (seen on a deliberately mis-shot driveway). Now the before rushes in (zoom + blur, .22 s), hard
  cut on the reveal's beat, the after lands out of the rush; tags switch on the cut and the AFTER tag stays .7 s;
  the tool foley (rinse/squeegee over a still before) is replaced by one whoosh into the cut. The after-only end
  card gets a slice-aware framing too (`focus.card_framing`).
- Checked: end-to-end job through the web API → worker → job page on a 390 px phone (caption, GBP post, poster),
  web built, all 16 web tests pass; 4:5 feed end card; loudness −14.2 LUFS / −1.9 dBFS peak (driveway).
- Tests: 175 → 189 (all pass, web built). Commons: 429, one try.
- Self-check notes that changed direction: (a) planned to start on NEXT #4 (audit every cut); the audit itself found
  the pump at the one join run 17 had just fixed — fixed that first; (b) proof framing first fell back to the
  close-up point on windows (faint change under the .5 bar) — saw the mullion beside the divider in the job's
  rendered reel, not in the unit test, and lowered the bar; (c) the windows mullion still sits ~9 % off the divider:
  with a centred mullion that's the geometry's best, accepted.
- Grade: A- (holds; end of reel A- → A on placeholder: no pump, framed proof, continuous time). Still no real
  footage, still not online.

## 2026-12-05 — run 19 (nightly)
- **Push denied again** (aronvalur/crewreel not in this run's authorized repos; clone worked, main = run 18). Commits
  saved as `claude/crewreel-patches/run19-2026-12-05.patch` in the claude.ai project — applied by run 20.
- Self-review (deck, house wash, roof rendered on placeholder footage; frames read at full res; end-card motion
  measured). Weakest: (1) the **rinse front's runs read as icicles**: each run revealed clean siding and the wet
  sheen whitened it end to end — pale spikes hanging off the front, and in the house-wash close-up bright white
  spikes on the dark window glass (fake-looking, the opposite of "real footage only"); (2) the end card's last
  ~1.8 s is near-still on placeholder (per-frame change 0.1–0.5) — checked: slow push + CTA pulse exist, real after
  clips will move; left; (3) still no real footage — archive.org is reachable from the build machine now, but its
  pressure-washing videos are unlicensed rips (not used).
- Shipped **water that behaves like water**: the surface is clean only where the sheet has passed; a run ahead of
  it wets the dirt (a soft darker streak, sides fade), the wet film trails the sheet and reads darker and richer
  with a hairline lip of light instead of a white glow. Then found on the roof render: past the gutter the runs
  painted dark streaks on the lawn — runs and wet film are now gated to where after differs from what's under it.
- Tests: 189 → 191. Grade: A- (holds; the rinse reveal B+ → A- on placeholder). No push this run.

## 2026-12-05 — run 20 (nightly)
- Push works. Applied run 19's patch from the project first (water front: runs wet the dirt, wet film; gated to the
  cleaned surface), pushed, built on it.
- Self-review: tests 175 + 16 web skipped passing; house wash / driveway / roof rendered on placeholder (consistent
  with run 19). Then the first **real pixels this product has ever seen**: archive.org is reachable and holds one
  public-domain-marked commercial high-rise wash clip (Pressure Washing America LLC, 640x360, test only). The house
  wash reel on it was bad in ways placeholder footage can never show. Weakest: (1) every landscape shot was cropped
  onto the **green lift boom** (the biggest mover + most edges), not the wall; (2) before/after were cropped
  independently and **aligned at score 0.06** (different storey) → the rinse reveal sliced the boom in two;
  (3) the close-ups punched 1.6x into **blown-out white wall**.
- Then found the Openverse API thumbnail proxy works from the build machine (Flickr direct is 429): openly licensed
  (CC BY / BY-SA) contractor before/after composites + action photos. Built `scripts/realbank.py` (fetch + cut +
  render 6 real sets: drive, pool, roof, stucco, deck, highrise; `footage_cc/`, gitignored, test only).
- **Key finding: none of the 6 real before/after pairs is shot from the same spot** (pool, roof chimney, stucco wall,
  high-rise fail the gate outright; walkway and deck passed it falsely until the tile gate below). The unaligned path is the main path for real customers.
- Shipped:
  - **Landscape before/after share one still window** on the same surface (orientation-agreement offset, avoid what
    moves, not lawn/sky), photos too; per-clip calm window when nothing pairs. Action crop: camera move removed,
    texture only breaks ties → the high-rise action shots now show the bucket and the streaks running down.
  - **Alignment floor** .12 (+ identity ≥ .3 counts as lined up): the boom-slicing split became a clean zoom-through.
  - **Side-by-side end card for unaligned footage**: after lands framed in the right half, the before wipes into its
    own left tile with its own framing. Every real unaligned reel now ends on a before | after comparison under
    the CTA (stucco: streaked | clean; roof: mossy chimney | clean shingles; pool: green | clean).
  - **Scenery** (green/sky) never chosen as subject; **unaligned close-ups** aim at exposed detail and **hold wide**
    (~1.2x, `M.close`) when there's nothing to punch into or the source is low-res.
  - **Guided camera line-up check** (`web/lib/lineup.ts`): live view vs the before ghost ~3x/s → "Aim a little
    right/left/higher/lower", "Step closer/back", green "Lined up — hold it there". Verified in Chromium with a fake
    camera (offset view, 15 % zoomed view, matching view). This attacks the finding at the source.
  - Copy: low-res hint no longer says "hold the phone upright" twice.
- Checked: frames of every real-set reel (contact sheets + full-res joins); cutaudit on the high-rise reel (cuts only
  on template beats); web typecheck + build + 16 web tests; fake-camera screenshots at 390 px.
- Late: looked at the two real pairs that "aligned" (walkway, deck) at full res — the split broke the path at the
  divider: a viewpoint change no similarity transform fixes, passed by the global score. Added a tile-by-tile edge
  agreement gate (true pairs .31–.80, those two .02/.07). Now 0 of 6 real pairs align → all take the zoom-through
  + side-by-side path, which reads right on every set.
- Late: line-up hint hysteresis (changes after it repeats; fake camera still reads "Aim a little left" on a left-
  shifted view); held-wide close-ups labelled "The result" / "Finished" instead of "Up close".
- Tests: 175 → 192 + 16 web = 208, all pass (web built). No ElevenLabs credits. Commons still 429 (one try).
- Self-check notes that changed direction: (a) planned to start on NEXT #1 "when Aron drops footage" — instead went
  looking for real footage myself and found two sources; everything this run came from that; (b) phase correlation
  "fixed" the pair offset in a synthetic test but locked onto the boom on the photo pair → replaced with
  orientation agreement; (c) the pair window picked the bucket when the pair didn't align → added the motion
  penalty instead of re-framing per clip (which lost the chimney on the roof set); (d) identity-already-aligned
  pairs were being rejected ("must beat identity by .03") — fixed the gate, not the window.
- Grade: A (up from A-): placeholder quality unchanged, but real-footage reels went from broken (boom in every shot,
  sliced split, blank close-ups — a D) to watchable with a real comparison at the CTA (B+), and the camera now
  steers crews toward aligned pairs. Still no customer footage, still not online.

## 2026-12-06 — run 21 (nightly; no push access again → saved as a patch in the project)
- Self-review: real bank fetched + rendered (stucco, drive consistent with run 20); found a new openly licensed
  real pair on Openverse (ppressurewash house wash, CC BY-SA, before/after composite) that is shot from *nearly the
  same spot* — the first one in the bank. Weakest: (1) that pair **failed alignment** (the after is ~10 % closer
  and to the side; the translation-only pair window framed different windows, shift .21 > .12) — so the one case
  the rinse reveal exists for fell back to a zoom-through; (2) once forced through, a similarity left the window's
  right side ~2 % off and the rinse front visibly **broke the window frame**; (3) the rinse **runs read as grey
  icicles** on real siding (even darkness, hard sides, round tips). Also seen: unaligned house wash holds the same
  still after for ~6 s (11–17 s) — still on NEXT.
- Shipped:
  - `realbank` set **siding** (house wash; composite split at a measured divider row, `top:500`). Bank: 7 sets.
  - **Pair window searches scale** (`ingest._offset`: 7 scales .86–1.17, a non-1 scale must win by 6 %; after kept
    at its own aspect, no squash). Siding: rejected → aligned.
  - **Gentle affine alignment** (`align.estimate`): ECC affine refine after the similarity, kept only when
    stretch ≤ 6 %, shear < 4 %, +.015 better and no worse tile by tile; `meet_halfway` uses a 2x2 matrix sqrt.
    Siding score .65 → .75; checkerboard before/after: window frame and siding courses continuous.
  - **Runs thin out toward their tips** (`render.run_strength`: RUN_WET at the sheet → ~⅓ at the tip) with soft
    sides: faint wet streaks instead of grey spikes.
- Checked: the other 6 real sets still (correctly) don't align; siding reel frames at full res (hook teaser, rinse
  crossing the window, end-card split); full pytest 195 + 16 web skipped (web not built this run) before the runs
  change; rinse/golden/pipeline re-run after.
- Tests: 192 → 194 (+ scale-aware pair window on a photo pair a step closer; gentle affine recovered + composes).
- Grade: A (holds). The aligned path — the product's signature rinse reveal — now works on real pixels for the
  first time (was: never exercised on real footage; the one candidate pair was rejected). Still no customer
  footage, still not online.

## 2026-12-06 — run 22 (nightly)
- Push works. Applied run 21's patch from the project first (scale-aware pair window, gentle affine, tapered rinse
  runs; 195 tests pass), pushed, built on it.
- Self-review (real bank: stucco + siding rendered, contact sheets read). Weakest: (1) **unaligned house wash held
  the same still after 11.2 → 17 s** (two "details" held wide on blank stucco); (2) on the aligned-but-low-res siding
  pair the **held-wide close-up rinsed the wall a second time** at ~1.2x — nearly the reveal's own framing, so the
  wall visibly got dirty and clean again; (3) (found after adding sets) **end-card after tiles framed the wrong
  thing**: the fence card's after half was all shaded lawn, the walkway card's after half was shrubs + front door.
- Shipped:
  - **House wash held wide = one result shot, end card 1.5 s sooner** (reel 20 → 18.5 s, CTA line moves with the
    card, same VO take). Stucco: the after now holds 4.3 s instead of 5.8, and the side-by-side lands at 15.5 s;
    cutaudit: the join is a move, no spike.
  - **Held-wide close-ups never replay the reveal** (house wash, roof, deck, windows; driveway keeps its passes —
    there the reveal is a split, the passes are the only process shot).
  - realbank +3 openly licensed composites (fence, deck2, door; ppressurewash CC BY-SA, test only). Bank: 10 sets.
    On inspection none is truly same-spot (fence ~6 % wider + lower, deck2 rotated, door a step aside) → correctly
    unaligned. Still 1 of 10 aligns (siding).
  - **End-card framing**: slicing judged against the best any view of the job allows (a fence fills the card);
    shaded lawn counts as scenery on after frames (not on befores: moss is dark olive too); driveway/deck frame the
    after tile on the surface (no reward for doors). Fence after tile: lawn → fence; walkway: shrubs/door →
    walkway | walkway; deck2: grey boards | golden boards; pool, Maplewood deck, door, siding, stucco, high-rise
    all end on a readable comparison of the job.
  - Web: house wash listed as "18–20 s".
  - **BEFORE/AFTER chips no longer cover the result line**: on every unaligned reveal (house wash, roof, deck,
    windows) the AFTER chip sat under "Same day." for ~.7 s (seen at full res on the door set). Chips now sit in the
    zone the result line isn't in and swap in place on the cut; aligned tags finish fading before the first word.
    A frame-by-frame overlap sweep (every template × reel/feed/aligned) is now a test; a wider audit of all text
    blocks found nothing else. Deck/windows chips also swap in one spot now (they sat at opposite sides).
  - Experiment (not shipped): SIFT + RANSAC homography on the 9:16 crops, judged by the same tile gate: siding .79,
    **door .13 → .62** (a step aside; door, lamp and siding courses line up in the overlay), Maplewood deck .12,
    everything else ≤ .02 (fence, walkway, deck2, roof, pool, stucco are different views). So a homography path
    would add 1 of 10 real pairs; it needs warpPerspective through Clip / stabilize / focus and a border zoom
    (door's warp leaves a 13 % wedge). Recorded in NEXT #4 with these numbers. Shipped the estimator as a tested
    diagnostic (`align.estimate_homography`, printed by `realbank render` for unaligned pairs), not in reels yet:
    the door's warp needs a ~1.29x crop even split halfway — not worth it on a 456 px-wide source.
- Checked the app at iPhone 13 size (/start, reels, new reel, quote page): clean, nothing to fix this run.
- Web: `npm ci` + `next build` + the 16 web API tests pass (first full web check since run 18).
- Checked: whole bank re-rendered (10 sets, contact sheets + end-card frames at full res); cutaudit on stucco and
  siding (cuts only on template beats); full pytest.
- Tests: 195 → 222 (+ held-wide card timing, no replayed reveal ×4, frame-filling subject over shaded lawn, ground
  framing, chip/text overlap ×15, chips swap in one spot ×4, homography diagnostic)
  + 16 web: 239 pass. (The full run caught `H` shadowing the canvas-height constant in render.py — renamed.)
- Self-check notes that changed direction: (a) planned NEXT #3 for house wash only; siding showed the replayed
  rinse, which every template with a held-wide aligned close-up had → fixed all four; (b) went to Openverse for
  more same-spot pairs (NEXT #2) — none aligned, but rendering them exposed the end-card framing bug, the bigger
  win (the end card is the frame where viewers decide); (c) first fix for the fence (shade-aware scenery) alone
  wasn't enough — the slice penalty saturated on every fence view; fixed the penalty instead of weighting lawn more.
- Grade: A (holds). Real-footage reels: the ending is now right on every bank set (was wrong on 2 of 10), house
  wash no longer stalls on one still; still no customer footage, still not online. No ElevenLabs credits spent.

## 2026-12-07 — run 23 (nightly; no push → saved as a project patch, applied by run 24)
- Self-review: fence end card ~45 % lawn in both tiles, its after tile flush with the frame's right edge.
- Root causes: `focus.edge_cut` read the bottom/right borders one past the view (flush views looked like they sliced
  nothing: 6 of 9 unaligned before tiles sat flush on the bottom); a surface wider than the card counted as sliced.
- Shipped: edge_cut fix; `focus.fits` (only things a view could hold whole can be sliced); `focus.matched_y` + 
  `card_framing(near_fy=)` so the before tile shows what the after tile shows (gated on `_offset` score >= .12);
  ground templates frame the before tile as ground. Fence: no lawn in either tile; door in both tiles.
- Tests: 222 -> 226. Grade: A (holds).

## 2026-12-07 — run 24 (nightly)
- Push works. Applied run 23's patch from the project first (edge_cut off-by-one, `focus.fits`, before tile follows
  the after tile; 227 tests pass), pushed, built on it.
- Self-review (real bank: all 10 sets rendered, contact sheets + end frames at full res). Weakest:
  (1) **side-by-side end card showed the two visits at different scales**: the after stayed at card scale in the
  right half (~1.0 canvas px per frame px) beside a before tile showing its whole frame width (~.5) — a 2x
  mismatch on every unaligned reel. Fence: blank panel (after) vs post + lattice (before); door bigger in the after.
  (2) **held-wide reels sat on the same still after ~5 s** with a jump cut into the same picture (roof 10.3 -> 15 s,
  fence/house wash 11.2 -> 15.5 s); run 22 had only trimmed house wash. (3) bank-only: house-wash hook says
  "Green siding?" over a fence (contractor edits the hook; left).
- Shipped:
  - **Equal-scale side-by-side**: the card lands on the after alone, then the after slides into its own right tile
    (box edge rides the divider, framing eases to its tile's) while the before wipes into the left. Both tiles show
    a whole frame width at the same scale; when the visits share structure (`focus.matched`, `_offset` score >= .12)
    the further-back visit is magnified by the measured scale (`focus.tile_zooms`, cap 1.3). The landing frames the
    tile's subject (door: was blank siding above the door). Bank: door + lamp same size in both tiles, fence post +
    lattice in both, walkway/pool/deck/highrise comparable; roof/stucco keep own framing (different views).
    Checked the scale: door scores equal at 1.17 and 1.32 (homography ~1.25) -> capped 1.3 is right.
  - **Held wide = no separate close-up** in roof, deck, windows and house wash: the end card grows straight out of
    the reveal's last frame; reels 2 s (roof 16 s), 1.6 s (deck/windows 14.8 s), 3 s (house wash 17 s) shorter;
    CTA VO line moves with the card (same takes, no credits). One shared test for all four. Web lengths updated.
  - realbank prints the `card:` line (tile framings, zooms, matched scale).
- Checked: full bank end frames; door/fence transition strips (5 fps); roof + fence join strips; web `npm ci` +
  `next build` + 16 web tests.
- Tests: 227 -> 244 (all pass incl. web).
- Self-check notes that changed direction: (a) planned NEXT #10 (soft low-res after tile) — measuring the tiles
  showed the 2x scale mismatch, a bigger and systematic flaw; (b) first version landed the card on its own framing
  (door: blank siding) -> landing pulled to the tile subject; (c) extending the house-wash held fix to the other
  three templates came from reading the roof sheet, not NEXT.
- Grade: A (holds; strong). The end card — where viewers decide — now compares like with like on every unaligned
  real set, and held-wide reels no longer stall on a still. Still no customer footage, still not online.
  No ElevenLabs credits spent.

## 2026-12-08 — run 25 (nightly; no push → saved as a project patch, applied by run 26)
- Self-review (bank: drive, pool, fence, door, stucco). Weakest: (1) driveway held wide stalled (the after held
  8 -> 12 s with a jump cut into "The result", the same still); (2) driveway's unaligned reveal froze the footage at
  a fixed t=1.5 s for 3.6 s — found by reading the template; (3) fence card landing .17 of the frame off the tile.
- Shipped: driveway held wide (unaligned) grows the card from the reveal (15 -> 13.4 s; aligned keeps its passes);
  unaligned driveway reveal plays the footage; whole-reel freeze scan test (5 templates × aligned/not);
  `focus.card_framing(inside=)`. Tests 244 -> 257. Grade: A (holds).

## 2026-12-08 — run 26 (nightly)
- Push works. Applied run 25's patch first (3 code commits; docs re-done here), full pytest green, pushed.
- Self-review (bank: highrise, drive, fence, siding, roof, deck2, stucco, pool, door; contact sheets, 10 fps strips
  of every end card, cutaudit, loudness). Weakest: (1) **side-by-side end card zoomed in and back out**: the
  after landed alone on the wide card (shows ~.29 of the frame's height) then widened into its tile (~.58): fence
  lattice left the top of the card for ~.8 s and came back, high-rise landed on a shadow band — every unaligned
  reel (9 of 10 real pairs). (2) High-rise cut jumps luma 85 -> 116 (different visit light; unaligned pairs get no
  colour match). (3) Driveway delivered at -0.9 dBTP (AAC overshoot over the -2 dBFS limiter).
- Shipped:
  - **End card in one move**: the after shrinks straight from the last shot into its tile while the before slides in
    beside it (divider rides the card's entrance). Lattice and door stay in view through the whole move; the
    comparison is on screen ~.7 s sooner. cutaudit: smooth move, no spikes. New test: over the first 40 frames the
    after never shows less of its frame than its tile, scale only falls, before in as the card lands.
  - **True peak**: limiter -2 -> -2.6 dBFS; driveway/pool -0.9 -> -2.3 dBTP at -14.2 LUFS. Test encodes the mix to
    AAC like render.py (old: -1.5, fails the -1.8 guard).
  - Landing: "13–20 second reel" (was 15–20; held-wide reels are shorter since runs 24–25).
- Tried, not shipped: colour match for unaligned-but-matched pairs (offset warp + overlap-only `match.estimate`).
  Measured on the 4 matched bank pairs: spread .54–.69 (gate .30) — the similarity warp misregisters real pairs
  (door off by ~.2 of the frame), so it would back off everywhere. Reverted; recorded in DECISIONS.
- Checked: landing /start at iPhone 13 size after `npm ci` + `next build` (clean; showcase still empty — needs real
  footage); aligned siding reel tail (fine); loudness of 6 reels; full pytest.
- Tests: 258 pass, 1 skip (incl. the 16 web tests with `npm ci` done; +1 end-card move test, AAC peak guard).
- Self-check notes that changed direction: (a) NEXT #2 (a real video driveway clip) — the only PD video is a
  high-rise wall; rendering it exposed the end-card pump instead, which every unaligned reel had; (b) the
  colour-match idea came from the high-rise luma jump; measuring the warp before building on it saved a half-done
  feature; (c) loudness check was a 1-minute measurement that found a real spec miss.
- Grade: A (holds). The last 3 s of every unaligned reel — where viewers decide — no longer lose the subject;
  delivered audio meets the platform peak spec. Still no customer footage, still not online. No ElevenLabs credits.

## 2026-12-09 — run 27 (nightly; no push → saved as a project patch, applied by run 28)
- Self-review (bank: siding, stucco, deck, drive; contact sheets). Weakest: (1) **the Google Business post image
  was the 9:16 poster** — 540 px wide, mid-reveal with reel text on it; Google shows post photos 4:3, so most of it
  was cropped away; (2) the method plate keeps the same line across steps 01 and 02 (house wash) — fine by design;
  (3) everything else on the list still needs real customer footage.
- Shipped: **Before|after photo** (`render/still.py`, 1080x810 JPEG): aligned = one view split on the proof point;
  unaligned = the end card's two tile framings. Chips in the end card's style, a size up (30 px). Worker + GitHub
  render job return it as `photo.jpg`; `/api/files` serves it signed-in only. Job page: the Google Business post
  card shows the photo with a download; "Before/after photo" button; Copy stays beside the title when the note wraps.
- Tests: 258 -> 264 pass, 1 skip.
- Grade: A (holds). The reel is unchanged; every job now also gives a proper photo for its Google post instead of
  a cropped poster. Still no customer footage, still not online. No ElevenLabs credits spent.

## 2026-12-09 — run 28 (nightly)
- Push works. Applied run 27's patch from the project first (before|after photo; 6 code commits + docs), tests
  green, pushed.
- Self-review (full real bank re-rendered in the background: 10 sets; contact sheets, 4:3 stills, full-res frames
  of deck/deck2/stucco). Weakest: (1) **BEFORE/AFTER chips flush on the frame's left edge** during the unaligned
  reveal of every house-wash / roof / deck / windows reel (9 of 10 real pairs) — `M.chipsAway` placed them from
  `offsetLeft` while they were display:none (= 0). Invisible at contact-sheet size for runs; obvious at full res.
  (2) No feed-photo output: contractors post before/after photos to Facebook / Instagram every job, and only had a
  4:3 (Google) photo. (3) Bank-only artefacts (burned-in AFTER labels, still action photos) — not product faults.
- Shipped:
  - **Chip fix**: x from the stylesheet (`getComputedStyle().left`); chips sit at the text margin (64 px) again.
    Test now asserts the margin (fails on the old code: x = 0). Deck2 + stucco re-rendered and checked.
  - **4:5 before|after photo** (`still.make_feed`, `photo-feed.jpg`, 1080x1350): stacked before/after. First
    version split one aligned view across the middle — siding put the clean-up above the divider and lattice below
    it — so aligned now frames the same landscape window on the proof point in both halves (siding courses compare
    1:1). Worker + GitHub job return it; served signed-in only; job page shows it in the Caption card. Checked the
    page at iPhone 13 and 1280 px after `next build`.
- Tests: 264 -> 266 pass, 1 skip (+3 feed photo: 4:5/divider/chips, aligned same window, unaligned framings;
  worker/remote/web assert photo-feed.jpg; chip margin). One flaky run: the guided-camera web test failed once
  under full-suite load (ghost timing), passed twice alone; camera code untouched.
- Self-check notes that changed direction: (a) the photo work went first because NEXT #1–#5 need real footage;
  (b) looking at the stacked siding still at full size killed the "one view split across the middle" design;
  (c) pulling full-res frames for the photo check is what exposed the chip bug — now in NEXT #2/#3 as a habit.
- Grade: A (holds; strong). Every unaligned reel's reveal labels look designed again, and every job now gives
  ready photos for Google (4:3) and Facebook/Instagram (4:5). Still no customer footage, still not online.
  No ElevenLabs credits spent.

## 2026-12-10 — run 29 (nightly; no push → saved as a project patch)
- Self-review (deck, siding, roof from the real bank; contact sheets; stress overlays with the longest allowed copy;
  a seek-order probe over every template). Weakest: (1) **the only real aligned pair (siding) was registered by a
  similarity** with ~4 px median / 8 px p90 error — on a perspective-shifted pair that is where the wipe breaks
  lines at the divider; (2) deck / windows aligned BEFORE/AFTER tags were measured while hidden (NEXT #3's last
  case) — wrong opacity on any frame reached by a direct seek; (3) still no customer footage.
- Shipped:
  - **Homography alignment** (`align.plan_alignment`): pairs filmed a step to the side line up in perspective;
    replaces a similarity when it agrees clearly better. Least-magnifying split, capped (1.2x crop, 1.3x mag).
    3x3 warps flow through Clip, detail readers, tripod lock, crop zoom, render space and stills. Siding reel
    re-rendered: homography, residual 4.1 -> 1.2 px median; synthetic step-aside: 21 px -> 0.2 px (at 540 w).
  - **Tag fix + two generic template guards**: seek(t) is a pure function of t (fails on the old deck/windows);
    text stays 40 px inside the frame with the longest allowed business / area / link / button / method / hook.
- Tests: 266 -> 273 pass (+18 skipped: web tests need `next build`, not run tonight; +20 template, +3 alignment).
- Self-check notes that changed direction: (a) the first homography test failed because a similarity "aligned" the
  mild step aside — measuring it showed a 4 % error, which turned a fallback into a preference; (b) the door pair
  needs 1.44x magnification at best, so it stays a cut; (c) a synthetic landscape step-aside showed
  `ingest.pair_window` is the next weak link (NEXT #3).
- Grade: A (holds). Aligned reveals register ~3x tighter on the one real aligned pair, and step-aside pairs can now
  get the split instead of the cut. Still no customer footage, still not online. No ElevenLabs credits spent.

## 2026-12-10 — run 30 (nightly; push worked — run 29's patch applied first)
- Self-review (tests 273 pass + web 17 after `next build`; real bank drive / stucco / deck2 / roof / deck / siding /
  highrise / fence; full-res frames, stills, posters, loudness −14.2 LUFS; web pages at iPhone 13). Weakest:
  (1) **unaligned reels — the main path for real customers — get the least**: a ~2.5 s still dirty hook (the
  teasers need registered visits), a poster of the after alone (the quote page's "recent work" showed a clean wall
  with nothing to compare), driveway's chips jumping edge to edge; (2) the **4:5 feed photo** cropped upright
  shots to ~30 % (a chimney became a brick corner); (3) a landscape pair shot a step aside lost its window.
  Found mid-run, worse than all three: (4) **the stock VO could contradict the crew** — a rewritten method still
  heard "Surface cleaner, then a soft rinse. No harsh chemicals."
- Shipped (15 commits):
  - **Honest stock VO**: VO lines carry `field`; a rewritten hook / method / result mutes that line (uncaptioned).
    Driveway's take now stops after "soft rinse." (`keep`), windows' skips "Pure water," (`skip`) — both cut in
    the take's own pauses, no credits. Defaults on screen match ("An even finish, edge to edge."; "Hand scrub,
    then the squeegee.").
  - **Unaligned hook peek**: the after slides in as a rounded card + AFTER chip in the corner away from the hook
    text, soft 'peek' air. All five templates, reel + feed; never over text (tested with the longest copy).
  - **Unaligned poster** = made 9:16 stacked before|after with big chips (worker prefers it, local + GitHub).
  - **4:5 feed photo side by side** (reverses run 28's stacked); 4:3 unaligned tiles show their whole width too.
  - **Pair window through a homography** for landscape pairs a step aside (sidestep set: cut -> aligned split);
    realbank gains the derived `sidestep` set.
  - Driveway unaligned chips in one spot; quote page play button off the poster's divider.
  - **Re-shoot tip** when the visits can't be lined up ("For next time": film the after with Film to get the
    split-screen reveal) — the one tip that changes the reel the most.
  - Peek also on aligned deck / windows reels with no seams / pane grid (their hooks were still too).
- Tests: 273 + 18 web skipped -> **313 pass, 1 skip** (web built and run; +peek x10, honest VO x5, keep / skip /
  mute audio x3, poster x2, pair window, feed / 4:3 stills, driveway chips, re-shoot tip).
- Self-check notes that changed direction: (a) comparing stacked vs side-by-side 4:5 at feed size killed run 28's
  "too narrow" argument; (b) the pair-window homography first slid the window to the centre where the after is
  1.34x — past align's cap — so the window now prefers equal local scale; (c) reading build_params while looking
  for the poster path is what exposed the VO/text contradiction — moved it ahead of everything else;
  (d) ElevenLabs had 5,872 chars left (< 8,000 floor): trimmed the existing takes instead of re-recording.
- Grade: A (holds; strong). The unaligned path — what most real jobs will hit — now has a hook that shows the
  result in the first second, a poster that compares, and photos that show the whole subject; and the voice
  never says something the crew didn't do. Still no customer footage, still not online. 0 ElevenLabs credits.

## 2026-12-11 — run 31 (nightly; no push → saved as a project patch; applied by run 32)
- Self-review (real bank highrise + stucco). Weakest: (1) a muted stock VO line left a dip where the crew's own
  copy plays; (2) unaligned exposure jump at the cut on highrise (source, left alone); (3) no customer footage.
- Shipped: music lift under muted VO lines (`audio._lift`, LIFT_DB 3, 0.3 s ramps inside the span); driveway take:
  muted span −18.9 -> −16.8 dB RMS, level with the hook. +1 audio test. Grade: A (holds). 0 ElevenLabs credits.

## 2026-12-11 — run 32 (nightly; push worked — run 31's patch applied first)
- Self-review (tests 297 + 18 web skipped; real bank drive / pool / door / deck / roof / highrise; full-res frames;
  web at iPhone 13 incl. a worker-rendered job page, the quote page and the guided camera on a fake feed). Weakest:
  (1) **white text on pale ground**: the caption ("Same morning") sits ~2/3 down where the bottom scrim is gone —
  grey-on-grey on pale concrete; hooks / result lines over pale sky read soft; the feed scrim was anchored to the
  9:16 page so its dark edges were cropped off; (2) the hook peek card vanished on similar ground (concrete on
  concrete); (3) the reel had **no natural sound** — and the guided camera recorded none — though pressure-washing
  content lives on the spray's hiss. Plus the job page showed five identical "low resolution" cards.
- Shipped (12 commits):
  - **Measured text ground** (`focus.light_profile` -> `P.light`): caption pool behind the words and a deeper scrim
    top / bottom, only where the ground is pale; feed scrim on the feed band. Real deck: sky behind the hook
    133 -> 98; dark roof footage nearly unchanged.
  - Peek card edge + shadow; `*word*.` accents with trailing punctuation.
  - **Natural sound**: process clips' own spray under the music, gated by spectral flatness so talk / radio never
    pass (houston: music .07–.12 vs washing .41–.44), −30 dB RMS, ducked under the voice. **Guided camera now
    records sound on process shots** (noise suppression off) — found while checking where clips come from.
  - **Ads A, B, C built** (`templates/ad-reel-sells`, `scripts/make_ad.py`, `scripts/capture_film.py`): reel in a
    phone + quote alert (A), real Film UI captured over the job's clips (B), two reels back to back (C). Ready for
    the first real reel.
  - Job page hints grouped ("Every clip", line-up tip first; "2 tips" not "6"); quote page preselects the reel's
    service.
- Tests: 297 + 18 skipped -> **337 pass, 1 skip** (web built; the worker render test was OOM-killed once in the
  full run while other renders ran, passes alone) (+caption pool, scrim x5, feed scrim x5, accent, ad A/B/C,
  nat x3, light profile, hints, quote preselect, camera sound, capture).
- Self-check notes that changed direction: (a) reading camera.tsx to plan ad B showed `audio: false` — the nat
  sound would have reached almost no reel; fixed before anything else; (b) the first ad render played the reel to
  its end card inside the phone (ad C too) — tests now assert no reel time is asked after the phone leaves;
  (c) chose not to start the GitHub-as-storage idea (big, untestable in one run) — written up as NEXT #5.
- Grade: A (holds; strong). Text reads on any ground, reels get their real sound, and every ad concept is a single
  command away once a real reel exists. Still no customer footage, still not online. 0 ElevenLabs credits
  (5,628 left; resets 2026-12-13).

## 2026-12-12 — run 33 (nightly; no push → saved as a project patch; applied by run 34)
- Self-review (tests 317 + 21 skipped, web not built; real bank siding / fence / highrise, contact sheets). Weakest:
  (1) **landscape process shots blown up to mush**: a 9:16 slice of a low-res landscape clip — fence's 1024x435
  spray photo became a 245 px slice at 4.4x with the wand cropped off; highrise's 640x360 lift clip was grey blur;
  (2) highrise before/after are also 640x360 pan-crops (src_px .19) — soft, but the reveal needs full bleed;
  (3) still no customer footage.
- Shipped: **framed process shots** — action clips that are landscape and < 960 px tall (720p, web photos) or wider
  than 2:1 are shown whole as a sharp rounded card (56 px margin, shadow) over a blurred, dimmed copy of themselves;
  1080p+ landscape keeps the action-following pan; before/after untouched. Framed photos lose a flat re-export border.
- Tests: 317 -> 321 pass, 21 skipped. Grade: A (holds). 0 ElevenLabs credits.

## 2026-12-12 — run 34 (nightly; push worked — run 33's patch applied first)
- Self-review (tests 321 + 21 skipped; real bank deck2 / door / drive, contact sheets + full-res frames). Weakest:
  (1) **framed process cards jumped at every cut** — door's 4:3, 3:2 and 2.35:1 photos made three card sizes at
  three heights; (2) still not online: the only blocker left was durable storage (R2 needs a card); (3) low-res
  before/after hooks (deck2 624x504) are soft — bank-only, real phones film 1080p+.
- Shipped:
  - **One 3:2 card for every framed shot**, same size and spot; each source cover-cropped around its detail +
    motion (`card_focus`). Door re-rendered: the method section now holds still across cuts, wand + spray kept.
  - Run 33's framed process shots applied from its patch (+ its log).
- Built but NOT shipped: **durable storage on the private repo** (`worker/durable.py`, Docker + Render Blueprint +
  start script; 7 tests incl. the real start script + web build restoring a wiped box and mirroring a new quote
  request). The commit was blocked by the session's safety check: it copies customer personal data (quote
  requests with phone numbers, push keys) into git. Correct call — git history would keep deleted leads forever.
  Saved for Aron as a Project patch; NEEDS_ARON #2 asks for his OK; NEXT #3 says how to rework it first.
- Tests: 321 + 21 skipped -> **342 pass, 1 skip** (web built and run this time) (+one-card geometry test).
- Self-check notes that changed direction: (a) ~1 h in, the blocked commit — dropped the online track instead of
  rerouting around the check, went back to reel quality; (b) looking at door's method frames side by side is what
  showed the card jump; single frames looked fine.
- Grade: B+ (down from A). The reel got a real if small polish; the run's biggest build didn't land, and I should
  have weighed the personal-data question before building it rather than after. 0 ElevenLabs credits (5,351 left).

## 2026-12-13 — run 35 (nightly; no push → saved as a project patch)
- Self-review (bank drive + door rendered, frames + per-frame motion measured). Weakest: (1) **framed photos sat
  dead still** for their whole slot (driveway: 4 s of one photo between moving shots) — the only frozen picture in
  the reel; (2) still no customer footage / not online (both waiting on Aron); (3) a framed photo's border could
  leave a light blend line along the card edge (brick photo: 255 border, 193 row, then picture).
- Shipped:
  - **Framed photos drift inside the card**: the crop pushes in 5 % toward the detail and pans up to 5 % into the
    slack the 3:2 crop leaves, eased, sub-pixel (warpAffine, no stepping), over the slot's length; backdrop holds
    still, so the picture moves against the card. Poster / first frame = the old still. `CREWREEL_NO_DRIFT=1` off.
    Real drive: frame-to-frame change in the card 0.5–1.15 levels, smooth, no jumps; door's three framed photos
    each move in their own slot.
  - `trim_hairline`: also takes up to 2 blend lines between border and picture; a line is border when 90 % of it
    sits at one level (a corner of the photo may poke into it). The "notch" NEXT #5 described on door's brick photo
    turned out to be the photo's own dark top course, not a border (written up as NEXT #10).
- Tests: +3 (drift geometry, Clip moves a framed photo smoothly and starts on the poster still, blend line +
  partial border). 325 pass, 21 skipped (web not built this run, so its 20 tests skip; 342+1 -> 346 total).
- Grade: A- (up from B+). A real, visible polish to the one frozen moment in photo-based reels, finished and
  tested; small scope. Still no customer footage, not online. 0 ElevenLabs credits (reset is 17:09 UTC today).

## 2026-12-13 — run 36 (nightly; push worked — run 35's patch applied first)
- Self-review (tests 325 + 21 skipped, web not built; real bank: new **windows** set, drive, stucco, roof; contact
  sheets, full-res frames, band-by-band luma vs source, cutaudit). Weakest: (1) **the scrim crushed the reveal** —
  a full-depth top + bottom gradient sat on the whole reel (deepened on pale ground) whether or not text was there:
  the windows after kept 25 % of its brightness along the bottom 20 % (source 132 -> 32) with nothing written
  there, and a driveway's concrete — the cleaned thing — lives in that bottom half; (2) low-res bank before/afters
  (windows 500x375 at 5x) are soft — bank-only, NEXT #6; (3) windows had never been seen on real pixels.
- Shipped:
  - **Scrim follows the text** (all five templates): each half is only as dark as the text in it needs, 30 % floor
    elsewhere; text on its own plate/chip doesn't count; the depth changes on a cut within 1.2 s of the text (cuts
    = META.cuts + every frame the base footage changes, found by bisection — catches the unaligned zoom-through
    reveal), otherwise eases 0.5 s in / 0.8 s out; gaps < 1.6 s stay dark. Real windows: bottom band 38 -> 78,
    reveal top 35 -> 69, text still reads; drive after now shows the concrete at full brightness; unaligned reels
    have no eases left (every step on a cut, e.g. windows 128 -> 81 on the before -> after frame).
  - Real bank: first **windows** set (a rope-access washer outside one window, shot from inside, same spot; soap +
    squeegee close-up; CC BY 2.0: stevendamron, aqua.mech on Flickr via Openverse). Not aligned (the washer moves;
    homography "would align"), framed cards for both process shots.
- Tests: 325 -> 337 pass, 25 skipped (web not built) (+12: scrim per template x aligned — pure in t, floor where
  empty, jumps only on cuts; caption raises the bottom; unaligned reveal-cut landing). Goldens regenerated (looked: text keeps its scrim,
  empty halves lift). Full suite: 1 fail (golden, intended) before regen, then green.
- Self-check notes that changed direction: (a) went looking for a windows set to test pane detection; measuring
  the reveal against its source is what showed the scrim, a bigger and universal problem; (b) cutaudit on the new
  render showed the result line's scrim easing in over the fresh after on unaligned reels -> plan-derived cuts.
- Grade: A (up from A-). The money shot of every reel is visibly brighter and clearer, on all five templates,
  finished and tested. Still no customer footage, not online. 0 ElevenLabs credits (5,109 left; resets 17:09 UTC).

## 2026-12-14 — run 37 (nightly; push worked)
- Self-review (tests 337 + 25 skipped; real bank drive / roof / windows / stucco; contact sheets + full-res frames;
  ElevenLabs reset -> 34,699 chars). Weakest: (1) **landscape before/after blown up**: every bank pair (and any
  contractor's gallery photo or 720p/1080p landscape clip) became a 9:16 slice at 3–5x — roof's reveal was a mushy
  brick corner, the roof itself out of frame; (2) **a past job couldn't become a reel**: process clips were
  required video, so a trial user with only before/after photos had to go film a job first; (3) ads A/B silent,
  and A's quote alert landed on the reel's *before*.
- Shipped:
  - **Ads speak.** A: Blain take, 5 lines on hook / reel / alert / offer (108 credits); B: its own 4-line take
    (94 credits). Both cached in assets/vo, −14.3 LUFS, not captioned (copy is on screen). A cues the reel so the
    alert lands on its poster frame (result -> "New quote request" -> the reel's own quote button).
  - **Stacked before/after** (all five templates): landscape + soft at full bleed + unaligned -> two 968x580 cards
    from native-aspect copies (new `before@wide` / `after@wide` readers), the before opens alone, the after rises
    in beneath it on the reveal cut, chips in each card, the result line between them; the after card grows
    straight into the end card's proof card, tiles stay sharp. Real roof: whole roof + chimney in view, after
    detail 3.2x (Laplacian 71 vs 22). 4:5 feed scales to the band. Poster = the reel's own stacked frame; 4:5
    photo post stacked from the originals, 4:3 from the originals; honest crew hint instead of "will look soft".
  - **A before + after is enough**: every slot takes photos, process shots optional; render `noProcess` ->
    `M.dropProcess` collapses the process section in every template (method VO line dropped from the mix, take
    still splits). Photo-only reels: roof 10.8 s (stacked), driveway 9.4 s, siding 12 s (aligned rinse). New reel
    marks process shots optional; /start trial copy + FAQ: "a before and an after photo already on your phone".
  - Fix found by looking: windows/deck dropped the BEFORE chip after the cut (tightened test fails without it).
  - Fix found by measuring: the scrim dimmed the stacked cards (real roof: after card at 50 % of its source
    brightness, before at 71 %); the result line sits on the dark backdrop, so stacked reels drop the scrim from the
    reveal on -> cards at 98–99 % of source. Golden frames added for roof stacked + driveway photo-only.
  - **Stacked hook** for very low-res stacked footage (min src_px < .45): the hook opens on the before card (sharp,
    whole picture, hook line above, peek card on its corner) instead of a 4–5x full-bleed slice; a slow pull-out
    lands on the reveal's first framing, so photo-only reels carry one card from the first frame into the reveal.
    Real roof: the hook now shows the streaked roof under "Black streaks? That's algae." (was chimney bricks).
    Verified the video wide path on the highrise set (640x360 video before/after).
  - Test hygiene: web tests + capture_film.py leaked a ~135 MB next-server per server start (npx killed, its
    child not); a full suite with the web built ran the box out of memory. Process groups + killpg now.
  - Took the parallel 00:39 run's already-paid windows re-voice (method line now says the on-screen method); its
    patch is otherwise superseded (handoff says so).
- Tests: 337 + 25 skipped -> **371 pass, 5 skipped** (web built and run). New: test_stacked (8), test_noprocess
  (3, incl. an end-to-end render from two photos), 3 ad tests, 2 web tests changed.
- Self-check notes that changed direction: (a) ~25 min: ad A's strip showed the alert over the before -> fixed the
  cue before moving on; (b) ~1 h: the stacked layout made photo pairs look good, which raised "can a user even
  submit just photos?" — no -> optional process shots, the bigger flow win; (c) the result line would have sat on
  the before card -> moved into a gap between the cards.
- Grade: A (holds; arguably the best run in a while). The reveal of every gallery-photo job is visibly better, a
  trial user can get a reel from their camera roll, and two of three ads now have a voice. Still no customer
  footage, not online. ElevenLabs: 202 credits / 399 chars (budget 400).

## 2026-12-15 — run 38 (00:39 "daily build"; NO push access -> patch in the Project, applied by run 39)
- Self-review (real bank fetched; photo-only roof + driveway rendered, contact sheets + full-res frames). Weakest:
  (1) **two labels on one picture**: most real gallery photos carry a burned-in BEFORE / AFTER (roof, stucco,
  siding, door, fence, deck2, pool) or a watermark (drive: SupremeCrete.com), and the reel put its own chip right on
  top (roof: "BEFORE" chip over a giant "BEFORE"). Every bank reel so far had it; a contractor's camera roll will
  too. (2) photo-only reels spend ~35 % on the end card (roof 3 s of 10.8 s, ~1 s of an empty card between the hook
  fading and the reveal); (3) Ad C still silent.
- Shipped:
  - **render/labels.py**: finds burned-in labels / watermarks (tesseract on binarised copies, edge band, confident
    words only; ~1 s per set) and crops them off before anything else sees the photo (pair window, ingest, wide
    readers, poster). Pair shares one crop. Bank: roof, stucco, siding, door, fence, drive cleared; 0 false
    positives on deck / windows / the noisy textures.
  - Too big to crop (deck2 before, pool after): kept, our chip for that side hidden (P.ownLabel via motion.js, all
    templates), crew hint "upload the original photo, without text".
  - CI / render workflows install tesseract-ocr; README notes it as optional.
- Tests: +12 (test_labels).
- Not done: push -> patch `claude/crewreel-patches/run38-2026-12-15.patch`. No ElevenLabs spend.
- Grade: A- (smaller scope). A visible amateur tell is gone from most real gallery photos.

## 2026-12-15 — run 39 (01:13 "nightly build"; push worked)
- Applied run 38's patch first (00:39 run, no push): burned-in label cropping, recreated from the Project patch
  and committed (882da2f); its 12 tests pass here.
- Self-review (real bank fetched; photo-only roof, drive, pool, stucco rendered; per-frame motion measured; full
  suite 362 pass / 25 skipped). Weakest: (1) **photo-only stacked reels freeze**: 34 still frames on the real roof
  (longest 24 = 0.8 s): the hook's eased pull-out met the reveal's eased push at zero speed before the cut, and the
  reveal's 4 s push left its last second dead still; (2) **the hook's AFTER peek promised the wrong thing**: on the
  roof it showed a brick chimney under "Black streaks? That's algae." (the 9:16 slice sits where both visits share
  structure = what wasn't cleaned); (3) **pool's kept AFTER label**: a stray green "A" at the reveal's edge for
  ~3 s; plus Ad C still silent.
- Shipped:
  - **Stacked cards never stop** (all five templates): one constant-rate push from the hook's first frame through
    the reveal into the end card; the after card pushes 1.45x faster (it comes forward). Real roof photo-only:
    still frames 34 -> 5 (longest run 24 -> 4 frames, only the end card's settle).
  - **Stacked peek reads the wide after**, framed on the wide picture (P.peekWide). Real roof: clean shingles
    beside the streaked before card (was the chimney). Stucco: clean wall.
  - **Kept labels left out of the slice**: when a label too big to crop sits where a small move of the 9:16 window
    clears it (≤ .2 of the width), the window moves, our chip comes back, the crew hint goes. Real pool: window
    .50 -> .43, no stray "A"; AFTER chip back on reveal / peek / end card. Stacked reels keep ownLabel.
  - **Ad C speaks** (Blain, 89 credits): hook / copy line / note line / offer, each on its own beat (C: hook held to
    4.2 s, note beat at 9.0 s). Test Ad C on bank reels: -14.3 LUFS. All three ads now have a voice.
- Tests: full suite **374 pass, 25 skipped** (web not built) (new: test_labels 13 incl. window_clear, 5 never-stop,
  5 peek, Ad C take timing). Both new stacked tests fail on the old code.
- Self-check notes that changed direction: (a) ~25 min: measuring frame-to-frame motion (not just looking at a
  contact sheet) is what showed the freeze; (b) ~1 h 35: the peek fix first looked like a framing-score problem
  (objectness rewards the chimney) — the experiment showed the 9:16 slice itself was the chimney, so the fix moved
  to the wide reader instead of retuning scores (ground scoring would have framed lawn on the fence); (c) ~2 h:
  checked a second set (pool, stucco) so today's changes weren't tuned to one roof; it surfaced the label fix.
- Grade: A (holds). Every photo-only reel now moves from first frame to end card, the hook shows the promise it
  states, and all three ads speak. Still no customer footage, not online. ElevenLabs: 89 credits (budget 400).

## 2026-12-16 — run 40 (01:13 "nightly build"; push worked; the 00:39 run left a patch at 01:26)
- Self-review (no uploads in the Project; real bank fetched; stucco, siding, photo-only roof / siding / fence / drive
  rendered). Weakest: (1) **the siding pair was shot from the same spot and the reel showed two cards anyway**:
  alignment only ever looks at the 9:16 slices; (2) **the clean stripe looked like a shadow**: the siding after was
  shot a third of a stop darker and the light match backed off (its "unchanged" set was black window glass); (3)
  **photo-only reels: thump, music drop and result line ~1.7 s after the cut** (still timed to the aligned reveal).
  Found on the way: white collage dividers down the edge of most before/after cards, the end card's business name with
  the tails of g / y cut off, a close-up aimed at a window reflection instead of the mould.
- Shipped:
  - **Cleaned in place.** Photos are registered as whole pictures (align.register_wide). Soft landscape pairs: the one
    card the hook opened on comes clean with the trade's tool (rinse / surface-cleaner passes / squeegee), one lane
    already clean in the hook, half-clean poster, the same picture split by the divider on the end card. Sharp photos
    (12 MP): a full-screen 9:16 window cut where the clean-up shows, even if the centred slices would align (they sat
    on the clean side of the wall). Real siding: tiles agree .93; proof score 1 -> 10.
  - **Light match for registered pairs** reads the before's cleanest quarter (trim): siding lane goes from "shadow" to
    clean. A brighter after is never graded down this way.
  - **Close-ups / proof aim at lost speckle** (mould), not at changed reflections.
  - **Unaligned pairs: each photo lifted to a normal exposure** on its own highlights (match.level, max +35 %).
  - **Sound on the cut** for every unaligned reel (thump, music drop, result line; driveway's "Same morning." too).
  - **Stacked reels with process shots: the after arrives .9 s in** (was ~2.3 s of the before alone), 1.2 s shorter.
  - Collage hairlines shaved off before/after photos; end-card name keeps its descenders; long hooks / result lines
    shrink to fit above or between the cards (a 3-4 line hook ran over the picture).
  - Driveway's "Same morning." caption sits between / above the cards instead of on the clean concrete.
  - New reel page says a past job's photos work, and that same-place photos are cleaned on screen.
- Tests: full suite **457 pass, 5 skipped** (web built and run); CI green. New: test_registered (37), test_reveal_beat (25), match.level,
  goldens for the in-place card.
- The parallel 00:39 run 40 (no push) had fixed the same late drop its own way (M.leadIn). Found only at the end, when the
  handoff doc refused my write: I had not re-read the Project after starting. Superseded by tightStack / syncVo, but
  its tests and two fixes are ported: **photo-only house wash never spoke its CTA** (hard-coded `>= 17` s), and the
  scrim no longer bridges a gap between two cuts. Its tests also caught my windows reel running the result line into
  the CTA. Its tried-and-dropped idea, for the record: framing the stacked end-card tiles with card_framing on the wide
  originals (stucco lost its stain, the roof kept the chimney).
- Evidence and its limits: only **one** real same-spot pair exists in the bank (siding). Recall measured on 8 real
  photos with synthetic grime + a step aside: 18 / 24 register; the misses are featureless stucco / concrete, which
  fall back to two cards. The 8 real pairs shot from different
  spots (+ 2 new ones) are rejected, and so is the windows pair, where the washer moved between the photos.
- Self-check notes that changed direction: (a) ~25 min: the deck2 pair looked aligned in the first experiment; a tile
  check showed parallax, so the gate went up instead of down; (b) ~50 min: the first in-place render was technically
  right and looked wrong (a grey lane) -> the light match, not the wipe, was the problem; (c) ~1 h 10: upscaled siding
  to 12 MP to see what a real phone photo gets, which showed the full-screen path had the same two faults.
- Grade: A (up: the best reveal this product has had). The dirt now comes off in front of the viewer from two old
  photos. Still no customer footage, not online. 0 ElevenLabs credits.

## 2026-12-17 — run 42 (00:39 task, no push: saved as a patch)
- Self-review, 3 weakest things: (1) with a normal 12 MP sideways phone photo as the process shot, the method section was **one
  frozen picture for 3+ s** (frame difference 0.0) and its crop **missed the work in 5 of 7 real photos** (surface cleaner,
  nozzles, squeegee hand cut off); (2) the dark blurred ellipse behind "Same morning" looked like dirt on the clean
  concrete; (3) the real roof job at phone resolution was **a reel about a brick chimney**. None showed before
  because every bank photo is web-size and takes the card / stacked path.
- Shipped: slow pan that lands on the work; method plate moves off the tool; captions on a plate; unaligned landscape
  pairs framed nearer the middle; phone-resolution bank sets (`*hd`).
- Evidence and its limits: 7 process photos and 7 pairs, the same openly licensed ones, **upscaled** to 12 MP: framing and motion are
  real, sharpness isn't. Subject finder and centre prior were tuned on these same 7 photos.
- Tests: full suite 473 pass, 5 skipped (web built). New: test_photo_pan (16). 0 ElevenLabs credits.
- Grade: A- (yesterday's A was too kind: it was given without ever rendering a phone-size photo job). The same job is clearly better tonight.

## 2026-12-17 — run 43 (01:13 "nightly build"; push worked; run 42's patch applied)
- No uploads in the Project. Claimed "clips" in the handoff doc first; the 00:39 run took photos, so nothing was built twice
  tonight (first time). Its patch (run 42: process photos pan onto the work, captions on a plate, `*hd` sets) is merged.
- Self-review (highrise, siding photo-only, drive; then the `*hd` sets). Weakest: (1) **same-spot landscape clips still became
  two cards**, and clips in cards weren't stabilised at all (two cards wobbling on their own); (2) **the tripod lock let go**:
  with a slow step forward (simulated) the siding courses broke ~10 px at the wipe's edge after 3-4 s, on upright clips like
  the Film button's too, the main flow; (3) **the money shot was dark**: under a low result line the bottom third of the clean wall
  played at ~25 % of its brightness with nothing written there, and lined-up pairs were the only layout without an
  exposure lift (white trim at ~200).
- Shipped:
  - **Clips cleaned in place** (register_pair / register_full over Take, holds): 720p -> card, 1080p -> a card up to 820 px high
    (was 530-646), 4K -> full screen. Tiles .92 / .94 / .97. Baked once, so nothing else in the pipeline changed.
  - **New lock** (stabilize.track): max corner error .9 px against known camera motion (the old one was visibly off, ~10 px).
  - Clips in stacked cards stand still. End card and before/after photos of an in-place job keep the part that was dirty.
  - **Scrim sits behind the text.** **Exposure lift for lined-up pairs.** Same reel, visibly brighter wall.
  - New reel page says sideways clips from one spot work too. Tests run in parallel.
- Evidence and its limits: **no real same-spot video pair exists in the bank.** The clips are the real siding pair re-filmed by a
  simulated hand (true rotation + a step forward, noise, breathing exposure), so parallax, rolling shutter, motion blur and
  a person walking through are untested. The gate falls back to two cards when a clip drifts off.
- Self-check notes that changed direction: (a) ~20 min: my first lock (ECC affine) passed the tile gate at .84 and still broke
  the courses; a synthetic wall with sharp lines showed it, the real one's blur hid it; (b) ~35 min: the corner tracker
  jumped 38 px for 8 frames on one clip: only comparing with the known motion frame by frame found it; (c) ~1 h: the
  `*hd` renders made the dark bottom third obvious, which beat everything left on NEXT; (d) the first replacement (a band clear
  below the text) looked like a dirty stripe on the wall, redone as a soft hold to the edge.
  (e) ~1 h 45: watching the deck set at phone resolution (nobody had since run 42 made it) showed a **glued-together hook**:
  two photos from different spots, accepted as aligned by a hair, half of one above half of the other.
- Also shipped after that: **every accepted alignment gets a last look** (align._stands: final frames agree tile by tile,
  nothing moved; that deck pair now gets the cut). **Plain concrete / stucco registers** when the matched points alone
  prove the spot (align._consensus): 28 of 30 test-grime pairs on 10 real photos (was 22), false pairs still 0 of 39. The grime is
  synthetic and the photo behind it is the same one, so expect less on real re-shoots. Render ~8 % faster.
- **Process cards 20 % taller** (968 x 774) on a livelier backdrop (was near-black).
- Tests: 496 pass, 5 skipped (web built and run); 10.5 min with 3 workers. CI was red on two of tonight's pushes: one limit
  set to my machine (1.3 px here, 2.05 there, limit 2.0 -> 3.0; a broken lock reads 5 to > 100) and the guided camera's timer
  test starved beside the renders, so the web tests now run on their own after the rest.
- Grade: A (holds). Same-spot clips get the best reveal, the lock under every filmed reel is finally tight, the clean surface
  isn't in the dark any more, and one embarrassing bug is gone. Held back from more by what it always is: no real customer
  footage, nothing online. 0 ElevenLabs credits.

## 2026-12-18 — run 44 (00:39 "daily build"; no push again: saved as a patch, applied by run 45)
- No uploads in the Project. Claimed NEXT #5 (method plate) in the handoff doc at 00:40 so the 01:13 run picks other work.
- Self-review (roofhd, drivehd, then deckhd / windowshd / stuccohd). Weakest: (1) **the method plate sat on the surface cleaner**
  for ~2 s of the real roof's step 2 (one zone for both steps, decided by step 1); (2) **on windows step 2 it covers the
  worker's head**: the subject finder sees rare colours (the blue bucket), not people; (3) still no real customer footage,
  and tonight no push either.
- Shipped: plate + rail take a zone per step, move on the cut and rise back in; a plate that barely crosses a cut ends on it.
  roofhd: step 1 high over the blurred ground, step 2 low over the leaves, the cleaner clear the whole time. Deck, stucco
  unchanged where the steps agree.
- Not fixed: (2). Tried OpenCV saliency on the 7 phone-size process photos: no better than the current finder. No cascades here.
- Tests: 482 pass, 25 skipped (web not built). New: 6 in test_templates (zone per step x4 templates, re-entry, tail rule).
  0 ElevenLabs credits.
- Grade: A (holds). A real, visible fix on the main flow's process section, but small; the person-under-the-plate case is
  still there and nothing is online.

## 2026-12-18 — run 45 (01:13 "nightly build"; push worked; run 44's patch applied)
- No uploads in the Project. Claimed NEXT #11 / #7 in the handoff doc at 01:20; run 44 had the method plate. Nothing built twice.
- Self-review (roofhd, deckhd, windowshd; later drivehd, stuccohd, fencehd, roof, fence, deck). Weakest:
  (1) **windowshd cleaned the glass through the washer**: the pair was accepted as one picture (tiles .68) though he had
  climbed between the photos; his bucket now hung where his leg was, so the flip test (pale -> dark *and* dark -> pale) saw
  little, and the squeegee pull cut him in two, boot on one side, bucket on the other. The "looks fake" failure.
  (2) **the stacked end card's tiles were half brick chimney** (real roof, web size): tiles were centred where the 9:16 window
  sat, i.e. where the two visits share structure — what wasn't cleaned. (3) unaligned result holds on blank or lawn-heavy
  afters (stuccohd: 3 s of a beige wall; fencehd: 60 % lawn under "Same day. No damage.") — composition of these CC photos,
  left alone after looking (the fence after has the fence in its top 40 % only).
- Shipped:
  - **align.arrived**: colour edges (Lab a / b) that appear between visits, with the colour changed under them = something
    moved. In register_wide (photos and clips), _stands (every accepted alignment) and holds() (frame by frame through clips:
    someone walking into the after clip half-way). Colour because a grey-edge version rejected 7 of 15 "sun moved, dappled
    shade" tests; the colour one 0. windowshd / windows now two cards, nobody sliced.
  - **Stacked end card tiles framed per picture** (P.endFx, focus.card_framing at tile shape, like the hook's peek): roof end
    card now streaked shingles | clean shingles. Join unchanged (starts from the after card's framing). Fence / deck: same
    or no change.
  - Run 44's patch (method plate per step) applied by hand; its tests pass on main.
  - **Lined-up deck card washed board by board** (NEXT #7): seams found on the registered picture (boards.seams), one band per
    board pair between seams, staggered top first, each wiped along the boards; the hook teaser cleans one whole band instead
    of a lane across the boards. Checked on a synthetic deck pair (8 bands, edges on the seams) — no real same-spot deck pair
    exists. Windows pane-by-pane not done.
  - Tried and dropped: hold the weak unaligned result on the job (card_framing at the hold's zoom) instead of the detail
    points: on fencehd it framed lower (.41) than the detail points did (.31); the lawn is the photo's composition. Reverted.
  - Tried for NEXT #5: OpenCV's built-in HOG people detector finds nobody in the process photos (a washer seen from below);
    YuNet face model is on GitHub (opencv_zoo), which this run can't reach.
- Evidence and its limits: 1 real moved pair (windows), 3 real same-spot pairs, 56 real photos with synthetic grime, 15 with
  synthetic shade, synthetic figures. No real clip with someone walking through exists. A grey figure on a grey wall could
  still pass arrived (colour), only the flip test catches that.
- Self-check notes that changed direction: (a) ~40 min: first version measured grey edges; the shade test (written to check it,
  not because anything failed) rejected half the bank -> switched to colour; (b) ~1 h 50: the first walking-clip test passed
  without the change (the flip test already caught a vest on a beige wall), rewritten to the windows case (bucket over the leg)
  so it fails without it.
- Tests: 492 pass, 25 skipped (web not built), 11 min with 2 workers. New: 4 in test_registered, 5 in test_stacked, 1 in test_video_pair (+ run 44's 6). 0 ElevenLabs credits.
- Grade: A (holds). Two visible fixes on real bank photos, one of them the most damaging kind of artefact (a person cut in
  two in the money shot). Not higher: no real customer footage, nothing online, and the fixes are on the bank I tune on.

## 2026-12-19 — run 46 (00:39 "daily build"; no push again: saved as a patch, code applied by run 47)
- No uploads in the Project. Claimed NEXT #6 in the handoff doc at 00:45 so the 01:13 run picks other work.
- Self-review (stuccohd, fencehd; then drivehd, roofhd, deckhd, windowshd, sidinghd). Weakest: (1) **the reveal of a sharp
  unaligned pair with a plain after held ~3 s of blank beige wall** (stuccohd) or 60 % lawn (fencehd) under the result line:
  the money shot showed no change at all; (2) the hook's AFTER peek on stucco is a blank card; (3) fencehd opens "Green
  siding?" over a fence (hook copy is per template). Plus, as always: no real customer footage, nothing online.
- Shipped:
  - **Blank after -> stacked**: a sharp landscape pair whose after slice has no detail is shown as the two stacked cards
    (whole pictures) like a soft pair. stuccohd: streaked wall above, clean wall below, "Same day. No damage." between;
    fencehd: the whole fence both times. deckhd also stacks now; the other hd sets are unchanged (drivehd is portrait).
  - **Its end card keeps the 9:16 proof tiles** (window_tile -> endFx + endTile, endcard.js): the first version framed the
    tiles afresh on the wide pictures and the stucco before tile lost the streaks (plain wall | plain wall); now identical
    to the full-bleed end card (streaks | clean; fence lattice | lattice).
- Not done: the peek (NEXT #6 now), a by-eye deckhd before/after comparison.
- Tests: 495 pass, 25 skipped (web not built), 11.7 min with 2 workers. New: weak-stack rule, window_tile, endTile in 2
  templates. 0 ElevenLabs credits.
- Grade: A (holds). The worst remaining frame on two phone-size jobs (a blank wall as the pay-off) is now the clearest
  proof in the reel; small, and on the bank I tune on. Not higher: no real customer footage, nothing online, no push.

## 2026-12-19 — run 47 (01:13 "nightly build"; push worked; run 46's patch applied)
- No uploads in the Project. Claimed NEXT #5 (people under the plate) in the handoff doc at 01:16; run 46 had #6.
- Self-review (windowshd, then stuccohd, roofhd, sidingvid). Weakest: (1) **windowshd step 2: the method plate on the
  washer's head** for the whole step; (2) **"Crystal clear. Inside and out." across his face** in the result hold, and the
  hook partly over his silhouette; (3) (after applying run 46) **the hook's AFTER peek is a dim grey card** on stucco: the
  scrim sits over it, so the clean wall showed at half brightness on a dirty grey wall — no promise at all.
- Shipped:
  - **render/people.py**: a vendored person detector (NanoDet-Plus, OpenCV Zoo ONNX, Apache 2.0, 3.8 MB) through cv2.dnn,
    our own decoding. Found: the washer (.67) and nothing else in the bank's 50 photos at >= .5. Run 45 thought the zoo
    unreachable: github.com is refused (403), but raw.githubusercontent.com and media.githubusercontent.com (LFS) work.
  - Method plate / rail, hooks / result lines and filmed process clips keep off people (half the profile's weight, heads
    double). windowshd: plate below him in step 2, result line off his face.
  - align.people_moved in arrived(): a person in one visit and not in the same place in the other -> no in-place clean.
    Covers NEXT #9 (grey figure on a grey wall) for people the detector sees.
  - **Peek cuts a hole in the scrim** (all five templates): stuccohd's peek now reads as a bright cream card on the
    streaked wall; roofhd's as crisp clean shingles.
  - Run 46's patch applied (blank after -> stacked; end tiles keep the 9:16 proof framing); the peek on that stack keeps
    the proof framing too (window_tile at the peek's shape).
- Not fixed: the backlit washer in the windows *before* scores .40 (silhouette), so the hook still sits partly over him;
  the result line now sits over his bucket (only two zones). The person detector has only seen one real person.
- Self-check notes that changed direction: (a) ~10 min: the first detector run was blocked (imported the zoo's demo code
  from a download) -> wrote the decoding ourselves from the model's layout, model file as data only; (b) the model has 3
  strides, not the 4 the demo lists, and OpenCV returns the 6 outputs grouped, not interleaved: the demo's decoding would
  have been wrong here; (c) ~1 h 50: after applying run 46 the peek still looked empty with the right framing: measured the
  pixels, the scrim was the cause, not the framing.
- Tests: 511 pass, 25 skipped (web not built), 12 min with 2 workers; new: 12 in test_people, 5 in test_templates (scrim hole), 1 in
  test_stacked (+ run 46's). 0 ElevenLabs credits.
- Grade: A (holds). Three visible fixes, two on the one real person in the bank (text on a face is the most amateur look
  there is) and one on every unaligned reel's first 2 s. Not higher: no real customer footage, nothing online.

## 2026-12-20 — run 48 (00:39 "daily build"; NO PUSH: patch, applied by run 49)
- No uploads in the Project. Claimed NEXT #6 in the handoff doc at 00:41 (01:13 run: #5).
- Self-review (fencehd, stuccohd hooks + method plates at phone size). Weakest: (1) **the fence reel opened on "Green
  siding?" and the voice said "This house ... Safe on siding"** over a fence; stuccohd's method plate also said "Safe on
  siding"; (2) the backlit washer under the windows hook (NEXT #5, untouched); (3) the bank's house-wash process clips are
  siding, so a fence job shows a siding wall in its steps (bank artifact, not product: a real job has its own clips).
- Shipped:
  - **House wash has surfaces** (siding default, stucco, brick, fence): M.surface swaps in the surface's opening line
    and method; the job form asks "What did you wash?" (also changes the suggestions shown); worker passes `surface`.
  - **The stock voice stays honest and keeps talking (0 credits)**: fence hook plays "Hadn't been washed in years." (skip
    2, caption capitalised), the method line stops at "Low-pressure soft wash." on every non-siding surface (keep 3).
  - fencehd now: "Grimy fence? One visit." + "Safe on fences, tough on algae."; stuccohd: "Stained stucco? One visit."
  - realbank renders stucco / fence sets as those surfaces (`CREWREEL_NO_SURFACE=1` for the old behaviour).
- Tests: 521 pass, 25 skipped (web not built), 12 min with 2 workers; new test_surface.py (10: on-screen copy, VO
  mute / trim per surface, unknown surfaces, web table == template table, the trim on the real take). 0 ElevenLabs credits.
- Grade: A (holds). A wrong word in the first second of a fence or stucco reel is the kind of thing a contractor notices
  instantly; now gone without a new take. Small. Not higher: no real customer footage, nothing online, no push.

## 2026-12-20 — run 49 (01:13 "nightly build"; push worked; run 48's patch applied)
- No uploads in the Project. Applied run 48's patch (house-wash surfaces) with `git am`; its docs merged by hand.
- Self-review (windowshd, fencehd, drivehd; later deckhd, roofhd, sidinghd, stuccohd). Weakest: (1) **windowshd's two "UP
  CLOSE" shots were the washer's legs and his blue bucket** — the proof beat proved nothing; (2) windows hook partly over
  him, result line over the bucket; (3) fencehd's "Detail" step: a soft card with a black notch (bank screenshot source with
  a burnt-in "AFTER" — not product, left alone).
- Shipped:
  - **Close-ups keep off the crew** (people.mask at .35 + detail_points): windowshd now holds the clean after calmly instead
    of punching in on legs; stays full bleed (new crew_only path, not the blank-after stack — the first try stacked it).
  - **iPhone HEIC photos render** (pillow-heif). The upload form accepted .heic, but every such job failed at the first
    Image.open: an end-to-end blocker for the most common phone. HEIC reel = JPEG reel (0.6/255), EXIF rotation once.
  - **Job form**: web build verified for run 48's untested form change; surface select styled like the other fields;
    job-name example per job; HEIC preview says "Photo added" in Chrome instead of a broken image.
  - Checked, no change needed: 48 MP photos (94 s, 1.2 GB); HDR video was already tone-mapped; end card layout (content
    above IG's bottom UI on purpose); deckhd stacked beats full bleed (NEXT #7 closed).
- Self-check notes that changed direction: (a) ~25 min: the ".40 backlit silhouette" NEXT #5a wanted to catch is his
  shadow on the curtain — dropped lowering the gate; (b) ~40 min: the first close-up fix flipped windowshd into stacked
  cards (empty focus read as "blank after") — split the two cases; (c) ~1 h 20: bank reels all looked right, so switched
  from tuning on the bank to what a real phone sends -> found HEIC.
- Tests: 545 pass, 5 skipped (web built this run), 11 min with 2 workers; new: 2 in test_people (mask, close-ups off a figure) + 1 real-bank windows test,
  1 in test_ingest (HEIC = JPEG, EXIF rotated). 0 ElevenLabs credits.
- Grade: A. One visible fix on the one real crew photo, and one real blocker removed from the job -> reel flow (an iPhone
  user's first reel would have failed). Not higher: still no real customer footage, nothing online.


## 2026-12-21 — run 50 (00:39 "daily build"; NO PUSH: patch)
- No uploads in the Project. Claimed NEXT #2 (real phone input, round 2) in the handoff doc.
- Self-review (what an iPhone really sends, measured, not looked at). Weakest: (1) **every HDR clip came out grey**: diffuse
  white at 193 of 255 (ffmpeg's hable), and iPhones film HDR by default; (2) **a clip was always used from its first
  second**: a 30-60 s clip showed the phone coming up, never the spray; (3) a house wash / roof / deck / windows job with
  only some of its (optional) process shots failed after the whole overlay was drawn: "missing footage: action2".
- Shipped:
  - **Real colours from phones** (render/color.py): HDR (HLG, PQ) through one 3D table: mid tones within 2 levels of an SDR
    camera, clean white 238, highlights roll off. Display P3 photos (every iPhone photo) converted; they were read as sRGB.
  - **4K60 HDR ingest 5x faster**: 5 s of clip took 103 s, now 20 s (crop, fps and scale run before the colour table).
  - **Best seconds of a clip** (render/moment.py): clips over 9.5 s are cut, without re-encoding, to the 8 s with the
    most work held steady (process) or the first calm sharp seconds (before / after). Real 57 s Houston take: 41.7 s in,
    dirty water running down the wall, instead of the lift standing still.
  - **Any subset of process shots makes a reel** (M.process): the section is shared by the shots there are, each under its own
    step name; one shot alone gets 4.8 s and a title without "01".
- Checked, no change needed: iPhone spatial audio (a second, undecodable `apac` track): ffmpeg takes the AAC one.
- Limits: HDR was checked on clips made to the BT.2408 standard, not on a real iPhone file (no open one found); the moment
  picker has seen one real long take plus a synthetic one. A 4K HDR siding job rendered in 504 s here (376 s of it the
  overlay, 3x slower than usual in this sandbox); before, it was still ingesting after 10 min.
- Tests: 560 pass, 5 skipped (web built), 13 min with 2 workers; new: test_phone_color (8), test_moment (6), test_partial_process (1, every subset x 4 templates).
  0 ElevenLabs credits.
- Grade: A. Two of the three hit nearly every iPhone job; all invisible on the bank, whose photos and clips are plain sRGB and
  short. Not higher: still no real customer footage, nothing online, no push.

## 2026-12-21 — run 51 (01:13 "nightly build"; push worked; run 50's patch applied)
- No uploads in the Project. Claimed "the job -> reel flow as a contractor meets it on a phone" (run 50 had phone input).
- Self-review (walked the app at phone size with real photos through the real worker; drivehd, roofhd, deckhd, windowshd).
  Weakest: (1) **"Try again" on a failed reel did nothing**: the claim's lock file stayed, the job waited forever; and a typo
  in a finished reel meant sending every clip again (the phone's copies are deleted on send); (2) **the driveway's money shot
  was the darkest shot in the reel**: "Same morning." pulled the bottom scrim over the just-cleaned concrete for the whole
  reveal, 61 % of its brightness, darker than the dirty before; result lines did the same to roofs (~60 % up top);
  (3) **invented facts**: every driveway reel said "8 years of grime. Gone in one morning.", on screen and spoken.
- Shipped:
  - **Clean surfaces at full light**: captions and result lines sit on their own plate, no scrim over the after; the scrim
    leaves completely where no text needs it. drivehd's reveal: mean 95 -> 127 (the before: 131).
  - **Change a reel after seeing it** (/jobs/<id>/edit): words, one shot, leave a step out; only what's new is uploaded, the last
    version stays up until the new one is done, 5 changes per reel, none cost a reel.
  - **Failures that can be fixed**: retry works; a render whose worker died starts again once; the page names the shot that
    didn't open and leads to swapping it (was "one of the clips" for any crash).
  - **Honest driveway copy** + surfaces (driveway / patio / walkway / pool deck), new VO take: "Years of grime, gone in one
    visit. ... Same day." Caption, Google post and review text follow the surface (a fence reel's caption said "Green siding?").
  - **See your words on your own photo before rendering**: opening, method and result line over the picked shots, set by the
    reel's own template, updated while typing (new and edit form).
  - **"Your reel is ready" alert** on the phone (same switch as quote alerts), offered on the waiting page.
  - **Privacy**: the public quote page carried each job's name (often the customer's address; the form says "Only you see
    this") in its HTML. Gone. Source clips are only served signed in.
  - 4:5 feed hook: a pale ghost box under the AFTER card on every unaligned feed cut since run 47 (scrim hole 285 px low).
  - Changing the style after picking photos keeps the before and after. Shot hints: "10 seconds or more: we use the best part."
  - Run 50's patch applied (phone colours, best moment of a clip, any subset of process shots).
- Self-check notes that changed direction: (a) ~10 min: reading the worker before touching the UI found the dead retry; (b)
  ~25 min: first new VO take couldn't be trimmed for other surfaces (no pause after "grime"), so the line was rewritten to be
  true of all of them; (c) ~35 min: the edited reel's contact sheet looked fine until the after was measured against its
  source photo: five runs of looking at sheets had missed it. Measure the pay-off, don't just look.
- Tests: full suite 589 passed, 1 skipped, 1 failed (web built, 14 min, 2 workers); the failure was a 100 ms race in the guided-camera
  test itself, fixed and passed 3 of 3 after. Cloud CI + sample renders green on f9c3ca6 (before the words preview).
  ElevenLabs: 115 credits, ~245 characters (two takes; the first is unused).
- Grade: A. The reveal is the product and it was dimmed on every driveway; and the flow now survives a typo and a bad clip. Not
  higher: still no real customer footage, nothing online.

## 2026-12-22 — run 52 (00:39 "daily build"; NO PUSH: patch, applied by run 53)
- No uploads in the Project. Claimed NEXT #10 (measure the pay-off) and #7(a) (stock lines) in the handoff doc.
- Self-review (bank drivehd / roofhd / stuccohd contact sheets + measured). Weakest: (1) **nothing measured the reveal**: run
  51 found the driveway's after at 61 % by accident, after five runs of sheets; (2) **stock words claimed work a crew may not
  have done**: house wash said "This house hadn't been washed in years." over every job (and "No damage."), windows "frames
  and sills included ... inside and out" (most jobs are outside only), deck "then brighten the wood"; (3) the stacked
  after card (stuccohd) is still a small card on a dark ground, and the hook's before on pale stucco keeps only 68 % of its
  light under the scrim (both seen, not fixed).
- Shipped:
  - **Pay-off audit on every render** (render.Payoff): per sampled frame, the final picture vs the full-frame before / after
    layer's own pixels -> light kept, share under plates, on-screen luma; `payoff:` line + `<reel>.meta.json`. A test now fails
    if a photo-only driveway's after keeps < 90 % or shows darker than its before. Bank: drivehd after 100 % (2.0 s full frame),
    roofhd after 100 % (4.5 s); befores keep 83-85 % under the hook scrim (by design).
  - **Honest stock copy**: house wash opens "Look what one wash does." (new take, true of fences too) and ends "Clean again.
    Same day."; windows "Hand scrub, then the squeegee." / "Crystal clear."; deck "Low-pressure wash, board by board.", steps
    Wash / Rinse. Voice trimmed in the take's own pauses (checked: cuts at -53 to -77 dB); a trimmed caption ends with a full stop.
- Limits: the audit skips cards (stacked reveals, in-place cards): stuccohd's after isn't measured. Nobody has listened to the
  new house-wash take in a reel (timed: voice 0.3-1.9 s, inside the 2.5 s hook).
- Tests: test_payoff (4), test_surface (+4), test_templates + test_noprocess + test_golden 200 passed, 1 skipped; golden
  frames updated (house-wash 12.5, windows 5.5 / 10.5, deck 5.5). Full suite not run (sandbox busy with bank renders).
  ElevenLabs: 72 credits (flow xnHyR1esKNtco8uel55i, session 6tVNqHQhbDBiblZljFzo).
- Grade: A-. Every house-wash, windows and deck reel stopped saying things a crew didn't do, and the reveal is now guarded by a
  number instead of a look. Not higher: no visible change to the picture, no real footage, no push.

## 2026-12-22 — run 53 (01:13 "nightly build"; push worked; run 52's patch applied)
- No uploads in the Project. Applied run 52's patch by hand (f0e5236 + docs c9efc9e; VO take fetched from its flow, goldens
  regenerated: the same four as run 52 reported). Claimed NEXT #10 round 2 in the handoff doc.
- Self-review (7 phone-size bank sets, measured with the new audit + contact sheets). Weakest: (1) **a crew that films the job
  as one long take got one held shot** (house wash: 4.8 s of one moment; driveway 4 s), and the form tells them to film
  "10 seconds or more"; (2) **the audit was blind on 3 of 7 sets** (stuccohd / fencehd / deckhd reveal in stacked cards: no
  after measured at all); (3) **the hook's before played mud grey on pale walls**: the top scrim band took a third of the
  light off 60 % of the frame (stucco keep 67 %), on the first frame a viewer judges.
- Shipped:
  - **Two or three cuts from one long take** (moment.more, render.more_moments, P.moments, Steps merge): the 57 s Houston take
    as a house wash's only clip now cuts 45.0 / 62.0 / 70.0 s under one "Soft wash" title; driveway cuts halfway.
    New bank set `longtake`. Form hint: "From 30 seconds, one clip can give the reel several cuts."
  - **Before + after clips paired on the same spot** (moment.pair_starts). New bank set `sidingpan` (before holds 10 s on
    another part of the wall first): alone -> stacked cards of two different spots; paired -> "registered ... cleaned in place".
  - **Pay-off audit, round 2**: cards measured, screen share reported, META.end in every template; `realbank.py audit` runs
    the bar over the bank (all pass: after keeps 98-100 %, stacked share 27 %).
  - **Scrim as an ellipse around the text**: stucco hook 67 -> 76 %, siding 74 -> 83 %, driveway 85 -> 89 %, windows 78 -> 81 %;
    text ground within ~5 luma of before.
  - Settings' service-area example is neutral.
- Self-check notes that changed direction: (a) ~25 min: started on stacked-card size; measured the reels safe area first —
  two cards + the text gap already fill it, so dropped it for the long-take cuts; (b) ~1 h 10: the pairing test reel showed
  that, unpaired, the stacked comparison was of two *different* parts of the wall: a dishonest-looking before/after, not just
  a weaker one — made it a bank set; (c) ~1 h 20: the hook frame compared side by side, not on a sheet: the stucco was mud.
- Limits: no real long phone take or real same-wall clip pair has been through any of this (Houston take + re-filmed
  photos only); nobody has listened to the new house-wash take in a reel.
- Tests: full suite 609 passed, 1 skipped (web built), 10.5 min with 2 workers; new: test_moments (9), test_payoff (+2).
  0 ElevenLabs credits.
- Grade: A. Long takes (likely the commonest real upload) now edit like a pro cut, a panning before no longer fakes a
  comparison, and every hook is brighter. Not higher: still no real customer footage, nothing online.

## 2026-12-23 — run 54 (00:39 "daily build"; NO PUSH: patch, applied by run 55)
- No uploads in the Project. Claimed NEXT #6 (scrim round 2) in the handoff doc.
- Self-review (drivehd / windowshd / sidinghd / roofhd / stuccohd rendered from a clean baseline worktree, payoff lines,
  contact sheets, frame strips at 10 fps). Weakest: (1) **the result line's plate arrived empty**: on real siding a blank grey
  box sat over the just-cleaned wall for 0.1-0.2 s before "Clean again." (every plated result line, every template); (2) the
  hook scrim was centred at a fixed x 380 whatever the words' width; (3) hook befores still keep 81-89 % of their light,
  and the bank has no dark footage to test a lighter scrim on.
- Shipped:
  - **Plate opens with its words**, left to right, edge just ahead of the word arriving; no frame shows a plate without a
    word (tested on all four plated templates, every frame). Checked in the real sidinghd render at 10 fps.
  - **Scrim ellipse centred on the measured text box** (stock hooks 327-446 px; right-set text follows).
  - **Lighter scrim where every clip is dark** under the text (down to 60 %). Triggers on no bank set (all >= .53).
- Measured: payoff numbers unchanged within 1 % on drivehd / windowshd / sidinghd (before 88 / 81 / 83 %). The scrim work is
  a small, honest correction, not a visible jump; the plate fix is the visible one.
- Bug caught by the goldens: a first seek straight into the reveal measured the hidden #big (68 px sliver); fixed.
- Tests: new tests/test_scrim.py (18); test_templates + golden + stacked + endcard + noprocess + payoff + surface 266 passed,
  1 skipped before the golden regen; goldens regenerated (12 frames; roof_12.00 / house-wash_12.50 checked by eye).
  Full suite 601 passed, 26 skipped (web not built), 15 min. 0 ElevenLabs credits.
- Grade: B+. One real flaw a viewer would notice is gone (empty box at the pay-off); the rest is small. Not higher: no
  real footage, nothing online, no push, and the dark-ground scrim is untested on real footage.

## 2026-12-23 — run 55 (01:13 "nightly build"; push worked; run 54's patch applied)
- No uploads in the Project. Claimed NEXT #7 (people, round 3) in the handoff doc; applied run 54's patch (3 code commits +
  docs; its 12 goldens regenerated here, test_scrim + test_golden green) once it was saved.
- Self-review (windowshd / drivehd at phone size first, then roofhd / stuccohd / fencehd / deckhd / sidinghd / longtake, end
  cards at full size, longtake moments frame by frame, feed cuts). Weakest: (1) **the windows end card was two pictures of a
  man's legs and a bucket** (both tiles, and the hook's AFTER peek), no head — reads as a framing mistake on the frame held
  longest; (2) **the long take's 2nd and 3rd cuts were the same framing** back to back (a jump cut); (3) **the 4:5 feed cut
  of a reel with a crew in it lost their heads** (the band drops the top 285 px: the reveal was legs again).
- Shipped:
  - **Card framing keeps people whole or out** (focus.people_cut in card_framing): windowshd end tiles and peek now show
    the washer head to bucket, squeegee at the glass. Peek framed on its own shape when someone is in the after
    (P.peekFrame). No other bank set has a person in its card pictures: their cards are unchanged.
  - **Long-take moments prefer another framing** (moment.ALIKE on heavily blurred frames): Houston take 45 / 64 / 72 ->
    45 / 64 / 77 s (likeness .63 -> all < .1). A tripod take keeps its moments.
  - **Feed cut keeps heads** (render.feed_shifts / lower, plan.feedShift): the full-bleed before / after is lowered up to
    285 px when a head is above the 4:5 band; busy profiles follow. windowshd feed reveal: legs -> his face and arms.
  - `realbank.py render --feed` renders the feed cut of any set; `realbank.py audit`: all 8 sets pass.
- Self-check notes that changed direction: (a) ~20 min: the first cost (halved body = mild) still chose the legs, because
  the full-body box can't be left out of a tile: "body without its head" became the main cost; (b) ~1 h 05: started on
  levelling the end tiles (sidinghd's two halves slope apart) — the log said the pair is *registered*: the chevron is the
  wall's own perspective, so nothing to fix; dropped it before writing code; (c) ~1 h 20: the feed check (new) found the
  headless reveal again, in a format nobody had looked at on real footage.
- Feed shift extended to process shots (first + middle frame of a clip): windowshd feed "02 Squeegee" now shows his face.
- Limits: the before / after feed shift reads their first frame only. The
  hook's before on windowshd: its person scores .40, under the .5 gate, so not lowered.
- Tests: full suite 605 passed, 26 skipped (web not built) after the people + moments + run-54 commits (19.5 min, renders
  alongside); then test_templates + golden + focus + registered + stacked 299 passed; endcard + feed + registered + stacked + still + video_pair + pipeline + payoff 132 passed after the feed change.
  Final full suite on everything: 609 passed, 26 skipped (web not built), 15.5 min.
  New: test_focus (+2), test_moments (+2), test_stacked peekFrame, test_feed_shift (4). 0 ElevenLabs credits.
- Grade: A-. Three things a viewer would notice are fixed on real footage (a headless end card + peek, a jump cut in a long
  take, a headless feed reveal), and run 54's work is live. Not higher: only one bank set has a crew in its pictures, so the
  people work is proven on one real pair; still no customer footage, nothing online.

## 2026-12-24 — run 56 (00:39 "daily build"; NO PUSH: patch, applied by run 57)
- No uploads in the Project. Claimed NEXT #2(a) (long takes: never a card) in the handoff doc.
- Self-review (Houston take sheet every 4 s, picks on cut-down copies of it as a before / an after, longtake reel at 2 fps).
  Weakest: (1) **a before clip that opens on a logo / title card picked the card** (score 1.00: still + sharp + calm is the
  old score's ideal), and an after ending on an outro picked the closing logo; any clip a contractor exports from an editor
  or downloads from their own channel does this; (2) the long take's 3rd moment (77 s) ran into the logo fade within the
  seconds a template reads; (3) moment.scan reads frames that phaseCorrelate has windowed in place (found today, see below).
- Shipped:
  - **Cards are never a moment** (moment.graphic + padding + a 2 s tail past the scored window; fewest-card fallback). Before
    opening on 20 s of cards: 2.0 s (logo) -> 22.1 s (footage). After ending on the outro: 82 s (logo) -> footage. Houston
    take: cards 0-21.3 + 80.4-89.9 s detected, none in the job; moments 45 / 62 / 77 -> 45 / 62 / 75 s.
  - Checked: no bank photo reads as a graphic (max flat .21 vs card .60+); a half or two-thirds blown-out sky doesn't either.
- Found, not changed: cv2.phaseCorrelate multiplies its inputs by the window in place, so scan's work / sharp / luma and
  more() / pair_starts' likeness all read vignetted frames; every threshold was tuned on that. Fixing it moved the Houston
  pick 62 -> 57 s (.89 -> .40): needs its own run with re-tuning (NEXT #3). Commented in the code.
- Self-check that changed direction: ~35 min, the Houston test failed on 8.4-11.9 s, debugging showed "dark" frames: that was
  the in-place window (my debug read frames after scan), and separately a lower-third banner (bottom third .19 flat) that
  the top-and-bottom rule missed; a "frozen frame" cue failed (the banner's text animates), a structural rule replaced it.
- Tests: new tests/test_cards.py (7, two on the real bank). Full suite 616 passed, 26 skipped (web not built), 13.5 min.
  0 ElevenLabs credits.
- Grade: B+. A failure a real customer would hit on their first exported clip (a logo as the "before") is gone, proven on a
  real edited upload; plus a latent measurement bug is documented. Not higher: invisible on the current bank reels (no set
  opens on a card), no real customer footage, nothing online, no push.

## 2026-12-24 — run 57 (01:13 "nightly build"; push works; run 56's patch applied)
- No uploads in the Project. Applied run 56's patch (cards are never a moment; 2b161f2) and marked it in the handoff doc.
  Fresh container lacked pillow-heif and pytest-xdist (installed; NEXT #0 says so).
- Self-review (drivehd / windowshd / sidinghd / longtake / roofhd rendered, contact sheets, Houston moments frame by frame,
  exits at 15 fps). Weakest: (1) **the moment picker scored texture, not spray** (phaseCorrelate's in-place window: the
  long take's first moment, 45 s, had no visible spray in any frame); (2) **every text exit ghosted**: hook .3 s, peek .35 s,
  result line .3 s, method plate .4 s — 4-10 frames of half-transparent, washed-out words over the picture on every reel;
  (3) 8-9.5 s clips were never scanned, so one opening on the phone swinging up showed the swing.
- Shipped:
  - **Scan reads true frames** (copies to phaseCorrelate) + re-tune (WORK_FLOOR 1.5, AS_GOOD .55). Houston take 45 / 62 / 75
    -> 36 / 57 / 66 s, judged by eye: the jet is visible in every frame of the new 57 s window. sidingpan's before now picks
    the after's spot on its own (still registered, cleaned in place). New test pins the bug (frames untouched, true luma).
  - **One exit language** (M.TEXT_OUT / M.leave): hook + byline + AFTER peek rise 22 px and go in the last 0.16 s, ending on
    the cut; result line + plate, method plate, close-up labels, AFTER tag, the ad template's lines and notification card
    leave crisply the same way. Ghost frames per exit: 4-10 -> 2. tests/test_text_out.py (19).
  - **Clips from 7.5 s are scanned** (MIN_SCAN), cut only when clearly better and never below 6.5 s.
- Self-check notes that changed direction: (a) ~25 min: the in-place fix alone gave 2 moments with no visible gain on the
  numbers (.89 -> .40); looked at the frames before deciding: the old picks were the ones without spray, so kept the fix and
  re-tuned instead of reverting; (b) ~1 h 10: after fixing the hook, a 15 fps strip showed the peek card still ghosting
  next to crisp words — one exit language for everything rather than patching the hook alone; (c) considered filling an
  empty slot from a non-adjacent long take (NEXT 2c): would put "Soft wash" after "Rinse", dropped.
- Limits: the re-tune rests on one real take (Houston); MIN_SCAN is proven on synthetic clips only.
- Tests: full suite 638 passed, 26 skipped (web not built), 13 min; plus templates / golden / text_out after the ad change.
  New: test_text_out (19), test_moment (+3), test_moments (2 rewritten for the new picks). Goldens unchanged.
  0 ElevenLabs credits.
- Final check: 8 phone sets re-rendered with everything, `realbank.py audit` all 9 pass (after keeps 98-100 %).
- Grade: A-. Every reel looks more finished (no washed-out text on any exit: the most visible "template" tell in a cut),
  and long takes now cut to the spraying, proven by eye on the one real take. Not higher: still no customer footage, the
  re-tune rests on one take, nothing online.

## 2026-12-25 — run 58 (00:39 "daily build"; NO PUSH: patch, applied by run 59 by hand)
- No uploads in the Project. Claimed NEXT #7 (text motion, round 3).
- Weakest found: (1) driveway BEFORE / AFTER chips on unaligned reels and the stacked chips everywhere still faded linearly
  over .3 s; (2) plates and labels sank as they left while the hook rose; (3) captions faded linearly and were never audited.
- Shipped: M.show(el, k, dy, out) (leaving text rises 22 px), every chip leaves with M.leave, captions outExpo in /
  crisp-then-rise out / end on a cut in their tail (Captions.tailEnd). tests/test_text_family.py (9).
- Tests (run 58): full suite 647 passed, 26 skipped (web not built). 0 ElevenLabs credits.
- Grade: B+. A finish pass, not a new capability. No push.

## 2026-12-25 — run 59 (01:13 "nightly build"; push works; run 58's patch applied)
- No uploads in the Project. Claimed NEXT #6 (people, round 4) in the handoff doc; applied run 58's patch by hand once it
  appeared (816cc92 + dfbbd9e: every text exit rises, captions crisp; tests/test_text_family.py).
- Self-review (fresh container: realbank fetch; drivehd / windowshd rendered, contact sheets, hook at full size; full
  suite 638 passed, 26 skipped at start). Weakest: (1) **the windows hook sat on the washer's face** (his score .40, under
  the .5 text gate); (2) **the driveway's one process photo was held 4 s** as a near-still (four identical sheet frames);
  (3) the windows feed cut lost his head at the top of the hook.
- Shipped:
  - **people.standing**: a tall weak find counts for text and the feed cut. windowshd hook: text moved low, his face clear;
    feed cut lowers the before 91 px (head inside the band). Only the windows befores (+ deck's real leg) change on the bank.
  - **M.peekX**: the AFTER peek takes the corner off the crew — once the hook moved, the card sat on his face; now it is
    top-left on the sky. Stacked hook too (windows low-res set: the card covered him inside the before card; now the left
    side of the card, he is whole). tests/test_peek_side.py (2).
  - **Detail shot from a lone process photo**: wide, then a 1.6x crop on the tool (driveway: the surface cleaner from
    4.8 s). Then checked house wash with one photo (a new private test set): held 4.8 s, so every template gets it;
    P.detail keeps the reel's length (18.3 s, was 20 s on the first try).
    Bank sets driveone / sidingone / roofone / deckone (realbank fetch): detail on drive + siding; roof (1667 px crop)
    and deck (a leg in the photo) are held, as designed.
- Self-check notes that changed direction: (a) ~25 min: second opinions for the detector (padded crop, mirror) didn't
  separate him from a leaf; looked at the false finds themselves — all squat or tiny — so shape became the rule; (b) ~40
  min: the hook fix looked done on the numbers, the full-size frame showed the peek now on his face: fixed that before
  committing; (c) ~1 h 50: the `windows` set (low-res) turned out to be the stacked pair with a person NEXT asked for —
  rendering it found the same peek problem inside the card.
- Limits: the standing rule rests on one real photo of a person cut off by a frame; the detail shot is judged on an
  upscaled bank photo (soft), never on a real 12 MP one.
- Tests: final full suite 659 passed, 26 skipped (web not built), 12 min, everything on main (653 before the detail shot
  went to every template + the feed exit test). New: test_peek_side (2),
  test_people (+2), test_feed_shift (+1), test_photo_pan (+1). 0 ElevenLabs credits.
- Final check: windowshd / sidingpan re-rendered with everything; `realbank.py audit` all 10 sets pass.
- Grade: A-. The one bank reel with a person no longer opens with words and a card over his face (9:16, 4:5 and the
  stacked low-res cut), and the driveway's method section is two shots instead of a 4 s near-still; run 58's text work is
  live. Not higher: proven on one real person photo and an upscaled process photo; still no customer footage, nothing online.

## 2026-12-26 — run 60 (00:39 "daily build"; NO PUSH: patch, applied by run 61)
- No uploads in the Project. Claimed NEXT #5a (people round 5: stacked windows end tiles) in the handoff doc.
- Self-review (fresh container: realbank fetch, `windows` rendered, end card + hook + join frames at phone size):
  (1) **the low-res windows end card was curtain in both tiles** (before x .65, after x .57), the washer sliced at a tile
  edge — the proof card showed no window being washed; (2) **the only "person" found on the whole windows before was his
  shadow on the curtain** (.40, tall): run 59's standing rule counted it, so the stacked hook's AFTER peek kept off the
  curtain and onto him (cramped); (3) still no real customer footage (unchanged).
- Shipped:
  - **End tiles on the person the after is of** (focus.subject_person / subject_tiles): after tile centred on him, before
    tile on the same pane through the camera offset. windows end card: x .44 / .41, both tiles the same pane dirty |
    clean, him whole in both; the join into the card stays continuous (checked at 10.8 / 11.4 / 12.0 s).
  - **people.shadow**: a weak find that is one colour in shades is dropped. windows: the stacked hook's peek now sits on
    the curtain, he is whole in the before card. windowshd unchanged (its 9:16 find is him, .45; hook text low, peek
    top-left as run 59 left it).
- Self-check notes that changed direction: (a) ~15 min: I first read the 9.0 s stacked cards as cutting him at the edge;
  measured, he sits mid-card (the 5:3 card shows the 4:3 photo's full width), so I left the cards alone; (b) ~25 min:
  run 59's test "sees the washer through the frame" read the whole photo — where the find is the shadow — so the test
  was re-pointed at the reel's 9:16 window, where the find is the man.
- Limits: the shadow rule rests on one real shadow (a soft cast on a curtain); a hard grey shadow on concrete is
  untested. subject_tiles changes only `windows` on the bank.
- Tests: full suite 663 passed, 26 skipped (web not built), 15.7 min. New: test_people (+4). Goldens unchanged.
  `realbank.py audit` all pass. 0 ElevenLabs credits.
- Grade: B+. The windows proof card now shows the window being washed instead of a curtain, and a false person is gone;
  a narrow fix for one (real) photo type. Still no customer footage, nothing online. No push.

## 2026-12-26 — run 61 (01:13 "nightly build"; push works; run 60's patch applied)
- No uploads in the Project. Claimed NEXT #4c + #6 in the handoff doc; applied run 60's patch once it appeared (bcad011,
  0c3dd98 via git am; docs by hand in d022f53).
- Self-review (fresh container: realbank fetch; driveone / sidingone / drivehd / roofhd rendered, sheets + full-size frames).
  Weakest: (1) **the driveway's method plate sat on the surface cleaner** — its handle in the wide and its rim in the close
  (the zone was chosen on both shots summed); (2) **the roof's spray photo frames the spray, not the nozzle**: the pan shows
  the nozzle only in its last frames, and a lone photo's close (12 MP copy of roofone) is a soft blur of spray; (3) the
  text-exit tests only ever ran on placeholder params.
- Shipped:
  - **The close of a lone process photo carries no text** (every template): the plate takes the wide's zone, reads over
    the wide and ends on the cut; the close comes in once the plate is read (M.detailAt, 1-1.4 s before the section ends).
    driveone: plate over the water, off the cleaner, ~2.65 s; the close is clean. Checked on sidingone (house wash) and a
    12 MP roofone copy too.
  - **Text exits probed on every real bank reel** (render.py writes `<reel>.page.json`; test_real_bank_text_leaves_crisply).
    It found two exits no placeholder test reached: the in-place BEFORE chip (4 washed frames, sidingpan) and the process
    rail (sank and washed out for 3-4 frames on 8 of 13 reels). Both crisp and rising now; new placeholder test for the rail.
  - Checked, no change: dark footage (a gamma-1.9 copy of drivehd) and the 4:5 feed cut's scrim read fine by eye; the web
    app built, its 26 tests pass, and the job form / business / reels pages look clean on an iPhone 13 screenshot.
- Tried and dropped (DECISIONS run 61): a wand-head finder (Hough lines from the border) for (2): it also found a gutter,
  a deck board and a window frame; a thin-bar test lost the real wand. A spray-fan apex finder: the spray doesn't separate
  from pale concrete. (2) stays open as NEXT #2.
- Self-check notes that changed direction: (a) ~30 min: the plate fix on the driveway alone left the other four templates
  with the same overlap on a lone photo's close: generalised it in M.process / M.plateSteps before moving on; (b) ~1 h: after
  two detectors failed on the bank, stopped rather than ship a heuristic that frames a reel on a gutter; (c) ~1 h 40: the
  probe idea paid off immediately (two real exits), so extended it to byline / peek chip / rail before writing docs.
- Tests: full suite 694 passed, 1 skipped (web built), 12 min; `realbank.py audit` all 10 pass; real-bank probe green on 13 reels. New: test_photo_pan (+1, 3 cases), test_text_family (+5: real-bank probe, rail x4).
  0 ElevenLabs credits.
- Grade: B+. Every reel with process shots now leaves its numbered rail cleanly, and a reel made from one process photo
  no longer puts the method plate on the tool; the probe turns the real bank into a standing check for text exits. Not
  higher: the roof nozzle framing (the most visible weakness found) is still open after two failed detectors; still no
  customer footage, nothing online.

## 2026-12-27 — run 62 (00:39 "daily build"; NO PUSH: patch, applied by run 63)
- No uploads in the Project. Claimed NEXT #2 (nozzle on spray photos) in the handoff doc.
- Self-review (fresh container: realbank fetch; sidingone / roofone / deckone rendered, sheets + full-size frames):
  (1) **the roof's spray photo showed spray, not the tool**: the pan reached the nozzle only in its last frames, and the
  close of a 12 MP copy was a blur of spray; (2) sidingone's house-wash close moves off the ladder onto plain wall and a
  window (no tool in that photo: NEXT #5c); (3) still no customer footage, nothing online.
- Shipped:
  - **The nozzle stays in frame on a spray photo** (ingest.photo_tip, photo_pan(tip=), photo_detail): quick-connect
    nozzle tips are colour-coded (red / yellow / green / white / black), so on a muted photo the one compact vivid blob
    is the tip. The pan now starts with the tip at .42 of the 9:16 window and travels along the fan, ending with the tip
    at .2: nozzle + fan in every frame (roofone 3.6-7.4 s, was spray only until ~7 s). The close (12 MP copy) is the
    brass nozzle, green tip and fan (was spray blur). Every other process photo on the bank finds no tip (leaves, grass,
    sky, a blue surface cleaner, a ladder): their framing is unchanged.
- Self-check notes: (a) first close put the tip near the top edge (cy clamp ±.3 of the crop) -> ±.15; (b) the bank has
  only ONE distinct spray photo with a coloured tip (roof / door / fence / siding step 2 share it), so the rule rests on
  one real photo plus synthetic red / yellow / green tips and flipped photos in tests.
- Limits: a white (40°) or black (soap) tip is not vivid, so it is not found (old framing). One lone vivid leaf next to
  a wand would be taken for a tip (the driveway's single orange leaf is under the area / chroma floor, 2e-4 / 42). The
  method plate now sits over the wand's barrel at the top of roofone's wide (the tip and fan stay clear).
- Tests: new tests/test_nozzle.py (+10). Full suite 679 passed, 26 skipped (web not built), 17.8 min; goldens unchanged
  (no placeholder has a coloured tip); real-bank text probe green; `realbank.py audit` pass on sidingone / roofone / deckone.
  0 ElevenLabs credits.
- Grade: B+ (same as yesterday). Every reel built from a spray photo now shows the nozzle and the spray coming out of it
  for the whole method shot instead of a blur of water, a visible step up for roof / house-wash / fence step photos.
  Not higher: it rests on one real photo; still no customer footage, nothing online, no push.

## 2026-12-27 — run 63 (01:13 "nightly build"; push works; run 62's patch applied)
- No uploads in the Project. Claimed "not ingest.py / focus.py" in the handoff doc while run 62 worked; its patch arrived
  at ~01:15 and is applied (11c1c55 via git am, docs by hand in fba8b7c).
- Self-review (fresh container: realbank fetch; stuccohd / deckhd / windowshd / longtake / fencehd rendered, sheets + full
  size frames + loudness). Weakest: (1) **windowshd's payoff cut the washer's head**: his cap is at the after photo's top,
  and the reveal push (x1.07), the zoom-through and the end card's start sliced it (the close view at fy .5 had no idea he
  was there; P.crewAt only knew the before); (2) **the delivered sound broke the standing mix target**: windowshd -1.1 dBTP
  (spec under -1.5), and after a fix sidingone still reached -0.6 (ffmpeg's AAC at 192k overshoots noise transients);
  (3) stacked reveals show the after at 27 % of the screen with dark space around — checked against DECISIONS run 53
  (decided: the safe area is full), left alone.
- Shipped:
  - **Heads stay in** (M.headroom + P.crewAt.after for every template's close view, zoom-through and REVEAL_END;
    still.view(heads) for the poster / 4:3 / 4:5 photos; focus.headroom for the end card's tiles + landing). windowshd's
    reveal now shows his cap; on an upright crop of the pair (new bank set windowsport) the poster, the end tiles and the
    4:3 / 4:5 photos showed his boot and the bucket — now him, head in, in all four.
  - **Legs count**: focus.people_cut reads a person box ending above .6 of the picture as going on below it (the detector
    boxes a seated washer's upper body; his legs were "free" to frame). This is what moved windowsport's tiles onto him.
  - **Sound to spec, measured on the mp4**: true-peak limiter (4x oversampled), AAC 256k, render.py re-checks the delivered
    true peak (320k, then turn down, as fallbacks). Every bank reel now -14.1..-14.2 LUFS, -2.0..-2.5 dBTP (were up to -0.6).
    `realbank.py audit` checks loudness and true peak too.
  - **A set-up photo is held, not closed in on** (ingest.photo_conc < 1.1): sidingone (a ladder against the wall, no tool)
    no longer cuts to plain siding; tool photos (1.33-1.93) still get their close.
  - Bank sets windowsport / deckport (upright phone photos; fetch builds them).
  - **The crew is looked for twice in a 9:16 frame** (people.tall_look: whole frame + top / bottom squares) for P.crewAt and
    the 4:5 feed shift: windowsport's washer (scored .34 at its window, under the .35 gate) is found now, so the hook's
    AFTER peek moves off him and the 4:5 hook keeps his head (lowered 95 px; was cut off at the band's top).
- Self-check notes that changed direction: (a) ~25 min: the headroom fix was going to be one template's close view; the
  after is also drawn by the zoom-through and REVEAL_END on every template, so it went into motion.js once; (b) ~40 min:
  measuring loudness was a side check and found the reel out of spec, so sound became the second item; turning the mix
  down after a bad encode was tried first and lost 1.2 LU (AAC is not linear here), so the fix became the bitrate; (c) ~1 h:
  upright photos had never been tried on the windows template; that single test found the worst framing of the night
  (headless proof tiles + poster), so it became the third item and a standing bank set.
- Limits: LEGS_Y and the head rule rest on one real person (the windows washer, two crops); a hard case — a standing crew
  member on a driveway, boxed short — is untested. The DETAIL_CONC gate rests on 8 distinct photos. The end tile of
  windowsport still trims his cap (the tile already sits on the photo's top).
- Tests: full suite 687 passed, 26 skipped (web not built), 11.6 min; new tests/test_headroom.py (+6), test_audio (+1),
  test_photo_pan (+1). Goldens unchanged (no placeholder has a person or a hot transient). `realbank.py audit` all 16 reels
  pass (payoff + sound); real-bank text probe green. 0 ElevenLabs credits.
- Grade: B+. Reels with a crew member in the picture no longer lose his head in the payoff, the proof card or the poster
  (worst case: an upright windows pair whose every proof showed a boot), every reel's sound now meets the mix spec as
  delivered, and a photo with no tool no longer cuts to blank wall. Not higher: all of it proven on bank footage (one real
  person), still no customer footage, nothing online.

## 2026-12-28 — run 64 (00:39 "daily build"; NO PUSH: patch, applied by run 65)
- Self-review (fresh container; realbank fetch; windowshd / windowsport / fencehd / stuccohd rendered; hook frames at full
  size). Weakest: (1) **the hook's AFTER peek card trimmed the washer's cap** on windowshd / windowsport (peekFrame fy .354:
  at the card's end-of-hook zoom x1.16 its top sat 1.2 % of the photo under his cap; framed by card_framing with no head
  rule, run 63 put headroom everywhere else) — small, checked against a baseline render of 099982a;
  (2) **the hook's before push / pull had no headroom** on any template (house wash x1.12 at fy .45, roof's ridge tilt from
  fy .3 x1.14): no bank set cuts a head there yet, but an upright photo with the crew near the top would lose his head in
  the first second; (3) the windowsport end tile still trims his cap (NEXT #2c, needs a smaller zoom: left).
- Shipped: **the peek card keeps heads** (render.py: peekFrame, or the proofAfter it falls back on, goes through
  focus.headroom at the card's tightest zoom, za + PEEK_PUSH; windowshd / windowsport peekFrame fy .354 -> .342 = the card's
  top on the photo's top, cap in); **every template's hook push on the before keeps heads** (M.headroom on house wash / roof /
  driveway `wide`, so the rinse lane moves with it; deck / windows only without an in-place teaser, whose after pass is drawn
  at fy .5). Tests: test_headroom (+2: hook on all five templates incl. "nobody high = exactly the old framing"; peek card),
  both fail without the change.
- Limits: deck / windows with an in-place teaser still push at fy .5 (an aligned pair with a head at the top: untested on
  the bank); the stacked hook's peek (P.peekWide) has no head rule.
- Tests: test_templates / golden / peek_side / text_family / stacked / feed_shift / headroom 256 passed, 3 skipped; goldens
  unchanged; `realbank.py audit` windowshd / windowsport / fencehd / stuccohd all ok (-14.1..-14.3 LUFS, -2.4..-2.5 dBTP);
  real-bank text probe green. Full suite not run. 0 ElevenLabs credits.
- Grade: B+ (same as yesterday). The last places a crew member's head could be cut in the first two seconds (hook push,
  AFTER peek) now follow the head rule; on the bank the visible gain is a few pixels of cap. Small, finished. Still no
  customer footage, nothing online.

## 2026-12-28 — run 65 (01:13 "nightly build"; push works; run 64's patch applied)
- No uploads in the Project. Run 64's patch (00:39, no push) applied by hand at the start (d7ee42d: hook before push +
  AFTER peek keep heads; code, tests, LOG / DECISIONS).
- Self-review (fresh container: realbank fetch; drivehd / roofhd / sidinghd / deckport / longtake rendered, sheets + full
  size end card + the brick detail card): the bank reels are at their plateau (heads, plates, sound all to spec). Weakest,
  honestly: (1) **every bank photo is a clean web photo or a clean upscale; nothing has ever tested how a crew's photos
  actually arrive**; (2) sidinghd's brick detail card shows a black notch at its top right (the bank photo is a video
  screenshot: a one-sided partial bar); (3) the detail card of a low-res photo sits small in a dark void (decided, left).
  Direction changed to (1): a camera-roll sweep (new scripts/roll.py) of the bank's real jobs as a phone hands them over.
- What the sweep found and what shipped:
  - **Gallery screenshots put black bars and the clock into the reel** (dark mode: hook, AFTER peek, end tile; light mode
    wasn't cropped at all) -> color.screen_box in load_photo: every consumer gets the photo. 0 crops on the 332 other bank
    images. Screenshot reel = the original photo's reel (card framing identical, payoff luma 119 / 131 vs 118 / 131).
  - **Screen recordings** (a video re-recorded off the gallery: status bar, date, scrubber) were read as a portrait clip
    with bars (rows 26..728 of 778) -> detect_bars tests the median frame as a screen; same box as before on every bank clip.
    The screen-recorded siding pair now registers and is cleaned in place like the original clips.
  - **A past job usually lives in the camera roll as ONE before / after collage** (the format of 9 of the bank's own source
    pictures) and a job needed two files -> render/collage.py splits a lone before photo (gutter or butted seam; all 9
    real collages within 8 px of their join; also an Instagram 1080 square) before labels.py runs, so the burned BEFORE /
    AFTER goes too. Job form + API accept a lone before photo ("Only have a before / after collage? Put it in Before"); a
    lone photo that doesn't split stops render.py with a message the worker turns into "add the after photo".
  - **Before | during | after strips** (3-4 panels in a row) split into the pair + the middle as the process photo
    (collage.panels; the 9 real 2-photo collages stay 2 panels).
  - **Label banners**: a contractor's red / green corner triangles stayed after the letters were cut -> labels.banner grows
    the crop over the flat shape the letters sit on (up to 26 %). The siding collage's after, whose label used to be KEPT,
    is now cleared too.
  - **A partial black bar on a process photo's edge is shaved** (ingest.notch inside hairline(bars=True); a flat
    video-black run >= 6 % of the edge that stays in place, 0.5-3 % deep): sidinghd's brick detail card lost its black
    notch. Process photos only: a flat dark band also sits on windowshd's before (top) and the siding after (bottom),
    and trimming a pair would move its registration — judged later on the whole bank (NEXT #2d).
  - **Bank fidelity**: drive / stucco were cut at the middle of their collages, 34 / 28 px off the real join: a strip of the
    after sat in the before (visible as a strip at the edge of drive's before). Cut at the measured dividers now.
  - Checked, fine (and now in the sweep): a screenshot of the crew's own Facebook post, light / dark (avatar, caption,
    reactions, buttons: the photo is the longest run of picture rows) -> registered and cleaned in place as the original;
    mixed orientation (upright after, landscape before), EXIF-sideways iPhone photos, PNG with alpha, a
    720 px roof set (cards + stacked reveal), WhatsApp 1600 px (16:9 -> framed card path, as decided), burned text.
    Underexposed after: renders, but undersells (after luma 105 vs before 146): NEXT #2a.
- Self-check notes that changed direction: (a) ~20 min: the self-review found only more framing nits on bank footage, which
  is what the last ten runs polished; the honest weakest thing was that no input had ever looked like a phone's -> the sweep;
  (b) ~1 h: after the screenshot fix, asked "what else does a crew's camera roll hold?" -> collages, which is what a past job
  looks like and what Aron's first test photos will most likely be; (c) ~1 h 40: the door collage showed the banners; a
  small fix in the same area, done before moving on.
- Tests: full suite 734 passed, 2 skipped (web built) on the final main (8fdff16); new tests/test_screenshot.py (+8), tests/test_collage.py (+11), test_labels (+1),
  test_web_api (+1). `realbank.py audit` on 7 bank sets + `roll.py audit` on 13 camera-roll / collage reels: all pass
  (payoff + -14.1..-14.2 LUFS, -2.2..-2.5 dBTP). 0 ElevenLabs credits.
- Grade: A- (up from B+). Not a polish night: three ways a crew's very first upload would have come out broken or
  impossible are fixed (gallery screenshots with bars and a clock in the reel, screen-recorded clips, a past job that only
  exists as a before / after collage), plus the label banners; each one proven on the bank's real jobs and kept honest by
  a standing sweep. Not an A: still no customer footage; the collage gate rests on "the pair is one picture" because a
  window frame splits too; nothing online.

## 2026-12-29 — run 66 (00:39 "daily build"; NO PUSH: patch, applied by run 67 by hand)
- Self-review: (1) an underexposed after comes out of every reel duller than the dirty before (roll_dark: after luma
  103 vs before 133 on screen) and the crew is never told why or how to fix it; (2) roll_dark's stacked after card shows
  the photo's own burned AFTER next to our chip — a fixture artifact (roll.darker greys the label too), NEXT #2h;
  (3) the bank's process photos are stock: no change possible without real footage.
- Shipped: **a dark after gets a crew hint** (match.dim_after, `dark_after` warning, second on the job page after
  not_lined_up). The after's median, 75th and 98th percentile all <= .80 of the before's after every lift, highlights
  < 200 and 25+ under. A highlights-only first version caught two honest false alarms (sidingpo, door) in the audit.
  `realbank.py audit` / `roll.py audit` FAIL if the hint fires on any set but roll_dark or misses it.
- Tests: new tests/test_dark_after.py (+8). 0 ElevenLabs credits. Grade: B+.

## 2026-12-29 — run 67 (01:13 "nightly build"; push works)
- No uploads in the Project. Run 66 (00:39, no push) claimed NEXT #2a (dark-after hint: render.py payoff / worker);
  stayed out of those files; its patch arrived 01:50 and was applied by hand at ~03:10 (code + tests + docs).
- Self-review (fresh container: realbank fetch): went straight at the camera-roll path, because Aron's first real upload
  is most likely a collage. Weakest, honestly: (1) **a 2 x 2 grid (a collage app's "4 photos") came out with a "before"
  that was two photos stacked with the gutter between them** (proved with a probe: panels() split the halves only one
  way); (2) a before / after VIDEO (CapCut's stacked or side-by-side export) as the only upload was refused; (3) a
  butted grid with weak seams isn't detected (left, NEXT #2b).
- Shipped:
  - **collage.grid**: a 2 x 2 is four photos. The cross line is looked for only near where the picture shows it
    (`_cut_near`), so a window frame 17 % away no longer wins. Cells pair by burned BEFORE / AFTER, else `likeness`
    (edge strength + signed edges, best shift <= 8 %), else the single most alike pair, else top = before. The reel uses
    the pair that lines up best; the log says which cells and why. Measured on 11 real jobs cut into two spots, both
    layouts: no likeness decision wrong; stucco / picket fence fall to the convention (their labels fix them).
  - **collage.split_video**: a stacked or side-by-side before / after video is cut into its two clips (divider on the
    median of 7 frames; sound, 10-bit and colour tags kept). The side-by-side siding video even registers and is
    cleaned in place, like the original clips.
  - **collage._trim**: the soft residue of a gutter is shaved off each half (a 12 px white strip stayed on one half of a
    test video). All 5 existing collage reels re-rendered: same dividers, audits pass.
  - roll.py: collage_grid_rows / _cols / _labels, collage_vidstack / _vidside; the job form copy is unchanged (a grid or a
    video goes in Before like a collage).
- Frames looked at: grid_cols — the hook is one curtain photo (was two stacked), AFTER peek and end tiles single photos;
  grid_rows — walkway before / after of the same spot; vidstack — no white strip, clean BEFORE / AFTER cards.
- Self-check notes: (a) ~40 min: edge-strength likeness was confidently wrong on the picket fence; adding signed edges
  and a "one clear pair" fallback beat tuning a threshold; (b) ~1 h 35: grids done and pushed; picked videos next over
  butted-grid seams, because a butted weak seam falls back to an acceptable reel while a video was refused outright.
- Tests: test_collage 31 passed (+13: grids synthetic / labels / split_sources / real bank 2-panel not grids / 10 real
  job grids; videos split / not split); collage + labels + screenshot + ingest + noprocess 77 passed. `roll.py audit`
  on 10 collage reels all pass (-14.1..-14.3 LUFS, -2.2..-2.5 dBTP). Full suite not run. 0 ElevenLabs credits.
- Grade: A- (same as run 65). Two more ways a crew's first upload broke or was refused are fixed and measured on real
  jobs; honest limits written down (butted weak-seam grids, white-surface labels, flat / repetitive surfaces without
  labels). Not an A: still no customer footage, nothing online.


## 2026-12-30 — run 68 (00:39 run, NO PUSH: patch saved to the Project; applied by run 69 with git am, docs by hand)
- Self-review, 3 weakest: (1) roll_dark, the one test of an underexposed after, kept the photo's own burned AFTER in
  the reel: run 66's fixture darkened the letters to grey and labels.find reads white / black only; (2) with the label
  honest (white), the dark-after hint stopped firing: median .86 / 75th .81 / 98th .74 in render space vs a flat .80 gate;
  (3) still no real customer picture (NEEDS_ARON #1; no Project uploads tonight).
- Shipped (NEXT #2a):
  - **roll.darker / burned_back**: the exposure slip, then the white letters of each burned label put back (text box
    padded by an eighth of its height; a third reached stuccohd's collage gutter, stamped a white bar on the R and
    dropped OCR to 71). roll_dark's AFTER is found again, at the same box as the original, and cropped.
  - **match.DIM_RATIO = .90 / .83 / .80** (median / 75th / 98th), was .80 for all three: one exposure slip comes out of
    level()'s gamma as a ramp (mids lifted more than highlights). Probed all 56 bank / roll / collage sets in render
    space (temporary probe exit after the exposure step, not committed): only roll_dark fires. Closest honest: the siding
    clips (sidingvid / sidingpan / collage_vidside .86 / .84 / .82-.84), kept out on two measures (75th and 98th).
- Frames looked at: roll_dark contact sheet: no burned AFTER on any after card (only our chips), crew hint printed
  ("dark after: highlights 155 vs 210").
- Tests: test_dark_after 9 passed (+2). `roll.py audit dark` ok (hint fires, -14.1 LUFS, -2.4 dBTP). Full suite not run.
  0 ElevenLabs credits.
- Grade: A- (same as run 67). Small and finished: the only underexposed-after test is now honest and both its checks
  (label cropped, hint fires) hold. Not an A: no customer footage, nothing online.

## 2026-12-30 — run 69 (01:13 "nightly build"; push works)
- No uploads in the Project. Run 68 (00:39, no push) saved its patch at 01:24; applied at ~01:45 (code by git am, docs by
  hand in 35a4449). It touched roll.darker / match.DIM_RATIO; I stayed in labels.py / collage.py.
- Self-review (fresh container, realbank fetch + roll make; drivehd, windowshd, collage_door, roll_whatsapp rendered):
  the bank reels look finished; the honest weakest things are still about what a crew's first upload looks like:
  (1) **a white stroked AFTER on clean concrete was not read** at WhatsApp / 2000 px sizes (probe: 4 of 40 bank labels
  missed) -> the photo's own label next to our chip on the payoff; (2) a butted 2 x 2 left as two wide halves (NEXT
  #2b); (3) the bank's process photos are stock: nothing to change without real footage.
- Shipped (all measured on the bank, each with a standing roll set + audit):
  - **White labels on light surfaces** (labels.find third pass, V > 240): 4 / 40 missed -> 0 / 40; same hits on all 117
    bank photos. roll_burnedwa; `audit` fails if a burned roll set keeps a label.
  - **Butted 2 x 2 grids** (collage._shared_cut / _butted): 7 of 11 bank jobs in the columns layout (and drivehd with no
    divider at all) went through as two wide halves (the before = two photos side by side); now all 22 butted layouts
    give one photo per slot, pairs decided as before; 0 of 136 photos / straight collages flagged. collage_grid_butted.
  - **Instagram post screenshot**: the carousel counter pill ("1/2", top right of the photo) is cropped like a label.
    The 9:16 window happened to leave it out; the 4:5 feed cut and the end card show the whole width. roll_igpost.
  - **Labels on clips**: a CapCut before / after video's BEFORE / AFTER is read on the clip's median still and the clip
    cropped (crf 14, sound and colour kept). collage_vidlabels: both labels gone, and the pair then registers and is
    cleaned in place. No hits on the bank's 12 real clips.
  - **Diagonal collages** (collage.slanted / split_slant): a slanted gutter -> the biggest straight rectangle each side.
    Was one photo and a refused job ("the before is not a before / after collage"). 21 / 21 bank diagonals incl. stacked;
    0 hits on 136 photos / straight collages. collage_diagonal. Not seen: gutters under ~.5 % of the width, butted
    diagonals (can't be told from a photo's own edges).
- Frames looked at: roll_burnedwa after card at full size (only our AFTER chip); collage_grid_butted sheet (single photos,
  no seam); roll_igpost 9:16 + feed sheets (no pill); collage_vidlabels (no burned labels, in-place clean);
  collage_diagonal (no gutter in either photo); windowsport end card (after tile's cap = source edge, closed).
- Self-check notes: (a) ~25 min: picked labels over the queued grid item because a missed label sits on the payoff
  shot, the one frame that sells; (b) ~1 h: three fixes in, all camera roll; asked whether to switch to reel visuals:
  the bank reels' frames hold up and their remaining nits are source-limited (windowsport cap), so kept to inputs that
  break a first reel outright; (c) ~1 h 40: diagonal collages chosen over 2 x 3 grids because a diagonal was a REFUSED
  job, a 2 x 3 is rare. Process note: a background probe that ran `git stash` raced my own stash; never stash in a
  background job again.
- Tests: full suite 776 passed, 1 skipped (web built) at 9d7c56a; afterwards test_labels 17 + test_collage 54 green
  (+1 / +23 since run 67: concrete label, carousel counter, clip label; butted grids x8, no shared seam in real photos,
  split_sources of a butted grid, diagonals x12, no slant in real photos). 0 ElevenLabs credits.
- Camera-roll sweep on the final code: `roll.py make / render / audit` on all 27 roll + collage sets: all ok (payoff,
  -14.1..-14.3 LUFS, -2.1..-2.5 dBTP, dark-after hint only on roll_dark, burned labels cropped on roll_burned /
  roll_burnedwa / roll_igpost / collage_vidlabels).
- Grade: A- (same as runs 67 / 68). Five ways a crew's first upload came out wrong or was refused are fixed, each
  measured on the bank's real jobs with zero new false hits, and each now a standing sweep set; one was a refused job
  (diagonal collage), two put a foreign label on the payoff shot. Not an A: still no customer footage, nothing online,
  and the camera-roll work is reaching its long tail (NEXT #2's remaining items are rarer inputs).

## 2026-12-31 — run 70 (00:39 "daily build", NO PUSH: patch run70-2026-12-31.patch, applied by run 71 via git am)
- Shipped: stacked cards keep heads (M.wideHead, crewAt.*Wide heads >= .25, CARD_HEADROOM .06): the real windows hook's
  before card no longer cuts the washer at the hairline; in-place teaser (deck / windows) crop keeps heads of both
  pictures; P.peekWide through focus.headroom (bank windows y .50 -> .48).
- Tests: test_headroom +4; targeted suites 286 passed, 1 skipped (goldens unchanged). Full suite / roll sweep not run. 0 credits.
- Grade: A- (same). Small, measured; still no customer footage, nothing online.

## 2026-12-31 — run 71 (01:13 "nightly build"; push works)
- No uploads in the Project. Applied run 70's patch (00:39, no push) by git am (ab2aad2, c327c4f; docs by hand f2b9dff).
- Self-review (fresh container, realbank fetch; drivehd, roofhd, windowshd, deckhd, sidinghd rendered, frames at full
  size): (1) **roofhd's "Up close" = 2 s of blurred shingles**, and its full-bleed after a soft grey patch: the bank's
  12 MP photos are 4-8x upscales and the pipeline trusted pixel count; a crew's zoomed / resized / out-of-focus photo
  would get the same; (2) roof reels show the stock surface-cleaner photo as "Rinse" (bank-limited, not product);
  (3) end cards / hooks hold up at full size.
- Shipped:
  - **ingest.real_share** (pixels that hold detail; shrink-and-restore loss vs a 160 px shrink): bank *hd .13-.32,
    originals .75-1.0. meta real_px. Close-ups held wide on a soft after; photo close needs 1700 real px (NEXT #4d);
    detail_k capped; crew hint soft_photo. tests/test_real_px.py +7; photo_pan fixture gets sensor grain.
  - **render.px** in the stacked decision: a blown-up landscape pair gets stacked cards like a low-res one. roofhd's
    reveal now shows the streaked roof above the clean roof, chimney and all (was a grey blur at full bleed); 16.8 ->
    14.8 s without the mushy close.
- Frames looked at: roofhd before (10.6-13.2 s: result -> end card, no close) and after the stacking change (0.6 s hook
  card, 10.5 s stacked reveal) at 540 px; contact sheets of every re-rendered set.
- Self-check notes: (a) ~40 min: chose this over NEXT #2's camera-roll long tail because it changed what the payoff
  shot looks like, and the earlier attempt (run 60) had failed for a known reason I could test against; (b) ~1 h 50:
  extended it to the stacked decision only after comparing roof (stacked) with roofhd (full bleed) on screen; (c) burned
  the Openverse quota hunting a native 12 MP job photo (15 queries in a burst): one query per run from now on.
- Tests: test_real_px +7; targeted suites (stacked, noprocess, payoff, worker, ingest, detail, partial_process,
  screenshot, collage, labels, dark_after, registered, headroom, pipeline) 232 passed, 1 failed -> fixed: the "sharp"
  pair in test_photo_pair_end_to_end was itself a cubic upscale (now has grain; passes). Full suite and camera-roll sweep
  NOT run (out of time; next run: run both, the roll sets go through ingest). `realbank.py audit` on the 11 re-rendered
  sets (roofhd windowshd sidinghd longtake drivehd stuccohd fencehd deckhd sidingpan windows driveone): all ok, -14.1..-14.2
  LUFS, -2.3..-2.5 dBTP. sidingone / windowsport / deckport were still rendering at the end. 0 ElevenLabs credits.
- Grade: A- (same as runs 67-70) but the most visible change in a while: the bank's soft reels no longer punch in on
  mush or fill the screen with a 4x blow-up, and the same rule protects a crew's first zoomed / resized photo. Not an A:
  still no customer footage, nothing online, full suite not run.

## 2027-01-01 — run 72 (00:39 "daily build", NO PUSH: patch run72-2027-01-01.patch, applied by hand by run 73)
- No uploads in the Project. Openverse search skipped (throttled by the fetch's own downloads; NEXT #2 now says search first).
- Self-review (fresh container, realbank fetch, full suite on main bbf5a9e: **772 passed, 29 skipped**, web not built):
  (1) **clips still counted pixels**: bank sidingvid4k (a ~700 px photo filmed at 3840) measured real share .18 but
  played as a registered full-bleed reveal at ~5x blow-up with 4 s of "Up close" punch-ins of mush (20 s reel);
  (2) real_share for photos rests on no real phone file (NEXT #1); (3) roof "Rinse" stock photo (bank-limited).
- Shipped: **ingest.clip_share** (sharpest of 3 full-size frames; only a clear loss <= .32 counts, because x264 smooths
  honest 1080p texture to .42-.56, e.g. the placeholder pavers) -> real_px on every clip; render.px() treats a missing
  real_px as src_px; detail_scale uses px(); crew hint soft_clip. sidingvid4k now: card cleaned in place, stacked,
  close-ups held wide, end card on screen, 17 s. Honest clips (720p siding, Houston, placeholders) unchanged (1.0).
- Frames looked at: sidingvid4k before / after contact sheets (1 fps, 16 frames each).
- Tests: test_real_px +6. First try used the photo gate (.55) and failed 3 tests on the placeholder footage (soft_clip on
  an honest 1080p render): that is what set CLIP_SOFT .32. Targeted suites green after the fix. Roll sweep not run. 0 credits.
- Grade: A- (same). A real but narrow fix: the same "don't punch in on mush" rule now protects a crew's re-saved or
  zoomed clip. Not an A: still no customer footage, nothing online.

## 2027-01-01 — run 73 (01:13 "nightly build"; push works)
- No uploads in the Project. Openverse search still throttled (429, ~13 h left at 01:20): NEXT #2 skipped. Run 72's patch
  (00:39, no push) applied by hand at ~02:20 (170a63d).
- Self-review, done differently this time: instead of rendering bank sets (runs 67-72 did, and their frames hold up), I
  **walked the crew's own path**: `next start` + Playwright on an iPhone 13 page + Chromium's fake camera fed from bank
  photos, then `worker.py --once`, then the job page and the reel. Full suite first on bbf5a9e + my first commit:
  **799 passed, 3 skipped** (web built). Weakest things found: (1) a camera-roll before PHOTO + an after FILMED on its
  ghost ("Lined up — hold it there") came out **"not lined up, use the Film button"**; (2) a crew that DID use the Film
  button and pressed record on "Step back a little" was told to use the Film button; (3) photo uploads (the form's own
  suggestion) got clip advice ("This clip is low resolution ... Film in 1080p or 4K").
- Shipped:
  - **worker.photo_words** (d69cdc5): photo hints speak of photos; untitled jobs no longer say their style twice.
  - **ingest.footprint_window** (e3ee828): a landscape + a portrait picture -> the landscape window goes where the portrait
    view was taken. Job above: before window .38 -> .50, align ok=False -> ok=True .92, no "not lined up" hint. Roll set
    roll_guided (sidingpo before photo + a shaky 9:16 after clip; there the old window .45 already aligned at zoom 1.15,
    now 1.095) with an audit check. tests/test_footprint.py +7.
  - **tests/test_film_flow.py** (f5c870d): the Film button end to end with a fake camera (tip direction, record, use,
    upload, window placed).
  - **job.filmed + worker.guided_words** (c6aa483): the take carries the guide's state at record time in its file name;
    a guided after that missed is told what the guide said ("... the camera said "Step back a little" ... move until the
    guide turns green, then press record").
- Also checked, no change needed: clips kept on the phone come back on each of three visits (before on arrival, Step 1
  mid-job, after at the end); the fake mic's beep never reaches the reel (nat_clip keeps 0 % of a tone); handheld sway
  ±2.5 % reads "Lined up" 23 / 24 times, ±5.5 % says left / right as it swings; a before + after both filmed with sway
  align .94 and stabilise locks both; a guided after 14 % too close is refused by the 10 % scale cap (kept, DECISIONS).
- Frames looked at: the driveway job's reel (8 frames: hook, method card, AFTER, end card) and job page / reels list /
  quote page at phone size; windows job before / after the footprint fix; roll_guided contact sheet (in-place rinse);
  the three-visit house-wash job (hook, Soft wash plate, BEFORE / AFTER cut, end card).
- Self-check notes: (a) ~20 min: NEXT #2 blocked; chose the crew's flow over the camera-roll long tail because no run had
  ever filmed through the app's own camera; (b) ~55 min: the footprint bug was real on the windows pair but the roll set
  I first built (sidingpo) didn't show it (still_window happened to land near the middle); kept it as a guard and said so
  rather than picking a set that flatters the fix; (c) ~1 h 10: stopped short of loosening align's scale cap for a crew
  that ignored the guide; fixed what they're told instead.
  - **Dark-after hint on stacked pairs** (326ead8): the camera-roll sweep (28 roll / collage sets on the final ingest)
    had one FAIL: roll_dark lost its dark-after hint. Cause: run 71 made stuccohd stacked; the lift came from the whole
    after, dim_after read the 9:16 slice. Stacked pairs are now judged on the two lifted whole pictures (what the reel
    shows, and what test_dark_after already measured). roll_dark fires again (157 vs 202); small / png / sideways /
    collage_stucco stay quiet. Lesson: run 71 skipped the sweep; it would have caught this a night earlier.
  - **job.filmed on the change-a-shot page** (83952aa).
- Tests: full suite 799 passed, 3 skipped (web built) early in the run; afterwards test_footprint 7, test_film_flow 2,
  test_web_api + lineup + worker 43, test_real_px 13, stacked + dark_after + noprocess 39, footprint / stacked /
  registered / video_pair / screenshot / pipeline / worker / ingest / headroom 157 — all green. Camera-roll sweep: all 29
  sets rendered and audited on the final ingest (28 ok, roll_dark FAIL -> fixed, re-audited ok). Bank sets re-rendered on
  the final code (stuccohd fencehd roofhd sidingvid4k drivehd windowshd sidingpo): `realbank.py audit` all ok, -14.1..-14.2
  LUFS, -2.3..-2.5 dBTP, no dark-after hint on any honest set. 0 ElevenLabs credits.
- Grade: A- (same as runs 67-72), but the first run to film a job through the app's own camera, and it found three
  ways the crew's own path told them something wrong or threw away a lined-up reveal. Not an A: still no customer
  footage, nothing online, and the fake camera plays stills (a real hand, real light and real HEVC are still untested).

## 2027-01-02 — run 74 (00:39 "daily build"; NO push: patch run74-2027-01-02.patch, applied by hand by run 75)
- No uploads in the Project. NEXT #2 blocked again: Openverse 429 ("available in 71346 s", ~20 h, longer than run 73's
  estimate) and the Wikimedia Commons API 429 from this sandbox too.
- Self-review: rendered deckport / sidingone / roofhd (hold up: stacked cards, held-wide close-ups, end cards on screen),
  then probed the camera roll's next shape: **a six-photo grid** (three before / afters in one post, the common
  contractor collage after the 2 x 2). Weakest things: (1) every 2 x 3 / 3 x 2 grid (18 / 18 from six bank jobs, gutter or
  butted) was read as a 2 x 2 and the reel's before was **two photos with a gutter between them**; (2) a butted 3 x 2 of
  three look-alike spots still can't be read (3 / 12); (3) still no real phone photo in the pipeline.
- Shipped: **collage.multi()** (2 x 3 / 3 x 2 / 2 x 4 / 4 x 2; every line must show, one gutter kind, seam-at-gutter-edge
  widened, finer grid refused; rows or columns pair by shape, labels turn a pair round, best-lined-up pair first) tried
  before grid(); render prints "collage: 2 x 3 grid ...". roll sets collage_grid6_rows / cols / butted / labels.
- Frames looked at: grid6_rows (walkway: hook, surface-cleaner method, BEFORE -> AFTER full bleed, end card join) and
  grid6_labels (roof: stacked before / after cards, one photo each, burned labels gone) contact sheets; the split cells
  of drivehd_rows3 before the fix (two photos stacked in the before).
- Tests: tests/test_collage.py 77 passed (+22: synthetic 2 x 3 / 3 x 2 / 2 x 4 / 4 x 2 gutter + butted, not-a-grid for
  2 x 2 / 2-panel / 3-panel / 1 x 6, labels, split_sources, 136 real bank / raw pictures never read as a grid, real jobs
  12 / 12 with a gutter, butted read right or left alone). `roll.py audit` on the new sets + collage_grid_rows: all ok,
  -14.1..-14.2 LUFS. Full suite on the final code: 812 passed, 31 skipped (web not built). 0 ElevenLabs credits.
- Grade: A- (same). A real crew's six-photo post now makes a clean reel instead of a broken one; narrow, and still no
  customer footage or anything online.

## 2027-01-02 — run 75 (01:13 "nightly build"; push works)
- No uploads in the Project. NEXT #2 still blocked (run 74: don't query Openverse / Commons before 2027-01-03). Run 74's
  patch (00:39, no push) applied by hand at ~02:00 (331162e code + tests, 0faa8f5 docs): git am needs a file and the
  Projects read returns text, so it was written out and `git apply`d; 77 collage tests green.
- Self-review, aimed at NEXT #3 (the guided camera) since run 74 held the camera roll: **measured the live guide on real
  photos** for the first time (run 73 used synthetic walls and one fake-camera scene). A sweep of 14 bank befores x 55
  live views with known shift / zoom (and later roll), plus 4 real same-spot siding pairs (the after lined up by
  register_wide, + sensor noise). Weakest things found: (1) **a crew standing exactly where the before was taken was
  told "Aim a little left" / "Step a little closer"** on siding, roof and door (68 / 770 wrong tips; 4 / 4 real pairs
  wrong at exact alignment): the coarse search grid (every 2nd offset from -11 / -13) held odd offsets only and never
  tried "no shift"; (2) a phone rolled 3-6 degrees against the before sent the aim tip left / right (14 / 32 views);
  (3) a darker after (dusk, shade) was only mentioned on the job page after the reel was made.
- Shipped (web/lib/lineup.ts unless said):
  - **d8ba5e5 aim fixed**: coarse offsets anchored at 0 (every 3rd, blurred edges), full score on the 3 x 3 around the 4
    best peaks, the before's edges cached; grey() draws at 4x and block-averages (a one-step drawImage of a video frame
    samples it: an aligned siding view .49 vs .93). Wrong tips 68 / 770 -> 4 (all "closer" at 3 % too far); real pairs
    32 / 220 -> 11 (same kind). test_lineup +3.
  - **4301af1 light**: once lined up, match.dim_after's rule runs live: amber "Lined up — but darker than the before"
    (still records "ok"). No honest bank after fires; 27 / 29 at 60 % exposure do. test_lineup +1, test_film_flow +1
    (fake camera at 60 % gain). A global `.warn` class had turned the tip amber-on-amber: caught on the screenshot.
  - **ba5ce5a roll**: turn read from edge-direction histograms, three turns up to it tried, kept only when the view
    lines up clearly better; "Tilt the phone's top a little left / right" from 3 degrees on a clear match (codes
    tiltleft / tiltright, worker GUIDE_SAID). Rolled views: 14 / 32 wrong -> 1 / 80 (gravel drive). test_lineup +1.
  - **d52ab73 cost halved**: far zooms only past a near one that won: ~15 ms a read (was ~27 before this run).
  - **9a90330** the gravity level line steps aside while the tilt tip shows (one cue for the angle).
  - **1f842cb** test: every guide code has job-page words, the same the crew saw; **9a913a9** the tilt tip end to end in
    the browser (fake camera rolled +-5 degrees).
  - **ee587a2** roll tried at the zoom the flat search liked: rolled + stepped views 1 / 40 -> 0 / 40.
- Also measured, no change needed: the guide calls "ok" only within +-3-4 % of scale (renderer cap 10 %); guide-ok views
  (+-2 % shift, +-3 % zoom, 2.5 degrees) register 54 / 54 on three real same-spot pairs — NEXT #3a (make the renderer
  trust job.filmed) isn't needed; the "find" threshold (.18) stays: unrelated bank pairs reach .27 but a same-image
  driveway view already drops to .44 and a real dirty -> clean driveway is unmeasured.
- Walkthrough (fake camera, real photos): camera-roll sidingpo before + its real after filmed on the ghost -> guide said
  "Step back a little" (true: the after photo is 9.5 % closer), the worker aligned it anyway (homography, zoom 1.08) and
  made the full-bleed in-place reveal; the same two photos from the camera roll make a small landscape card reel
  (24 % of the screen). The guided path is the one that makes the best reels. Job page + quote page looked at (clean).
- Frames looked at: grid6 cols / labels / rows (run 74's sets: ok; the 3 x 2 windows probe picks a curtain pair —
  NEXT #4h), sidingpo (card, in-place), windowshd, the walkthrough reel (hook, BEFORE chip, wipe, result line, end card)
  and its job page; camera screenshots of ok / aim / dim tips at phone size.
- Self-check notes: (a) ~20 min: (d) "zoom tolerance" turned into the real bug — the sweep's first line was the guide
  failing on identical frames; dropped the planned y4m zoom steps for the photo sweep, which measures the same thing
  on 14 real photos instead of one; (b) ~45 min: the roll fix's first version (histogram peak alone) fixed fence / door
  but wrongly turned roof views 8.5 degrees: made it a candidate the picture has to confirm; (c) ~1 h 15: stopped
  before re-ranking grid pairs by "visible change" — only probe slices to judge on, written as NEXT #4h instead.
- Tests: full suite on 1f842cb (web built, bank fetched): **849 passed, 1 skipped** (an earlier full run on d8ba5e5: 820
  passed, 3 skipped); after that test_lineup 10, test_film_flow 4 (tilt e2e added), test_worker guide tests green.
  Camera-roll sweep on the final renderer (run 74's collage change in): **32 / 32 ok** (`roll.py audit`, -14.1..-14.3
  LUFS, <= -2.2 dBTP). `roll.py audit` on run 74's four grid6 sets ok. 0 ElevenLabs credits.
- Grade: A- (same as runs 67-74). The guided camera — the path that makes the best reels (full-bleed in-place reveal) —
  was telling crews who stood in exactly the right spot to move, on the commonest surface (siding); now its tips are
  right on 766 / 770 real-photo views and it speaks to light and roll. Not an A: no customer footage, nothing online,
  and no real phone has run the guide (Safari, real hand, auto-exposure).
