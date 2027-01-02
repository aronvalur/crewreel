# Decisions

Aron's standing instruction (2026-11-26): "be independent". The builder makes every product, design,
technical and prioritisation decision and records it here. Only things that physically need Aron go to
NEEDS_ARON.md: creating accounts, paying, payment details, publishing anything public, messaging anyone.
Every run reads this file and follows it. Reverse a decision only with a written reason below.

## Standing
- **Schedule:** Aron doesn't care when; the goal is a few hours of building every day. The nightly
  task ("Crewreel nightly build", 01:13 Reykjavík) runs ~3 h. A second, older task ("Crewreel daily build",
  00:39) also fires; harmless as long as every run does `git pull --rebase` before pushing.
- **Render host: GitHub Actions** (free for a private repo, 2,000 min/month ≈ 700+ reels/month at ~2.5 min).
  Render's free tier (0.1 CPU / 512 MB) can't render. The web app can live on Render free once there is
  durable storage. Revisit when paying customers exist (then a paid worker is cheap relative to revenue).
- **Voice: "Blain – Conversational Ad Voice"** (ElevenLabs voice_id `jHprmvvyQreWpRuutdmV`, model `eleven_v4`).
  Calm, confident, made for Reels, not salesy — matches "contractor's trusted friend", not "infomercial".
  Templates' VO lines are written for this read (short, plain, one idea per line).
- **ElevenLabs credit budget:** the account is shared with Aron's daily Short (≈1,500 chars/day, uses voice
  "Michael C. Vincent" — never touch that). Crewreel may spend **at most 400 characters per run, only while
  more than 8,000 characters remain** in the billing period, always `generations_count: 1`, never retry a
  generation. Check `account_get_usage` first. Cache every take in `assets/vo/` so it is never paid twice.
- **Test footage:** placeholder generator + CC-licensed clips from Wikimedia Commons, for internal testing
  only, never in customer reels or ads (gitignored). Attribution kept in LOG.
- **Job store:** file-based (`data/`, atomic JSON) until deployed; then Postgres behind the same interface.
- **Uploads:** streamed per clip to disk (no buffering); direct-to-bucket once a bucket exists.
- **Captions:** shown only for VO lines that on-screen text doesn't already say (templates are text-led;
  doubling text clutters the frame). Word timing from the VO audio itself.
- **Stock VO per template:** template VO lines are generic (no business name), so one cached take per
  template (`assets/vo/<template>_blain.mp3`) serves every customer for free. The worker uses it
  automatically. Per-job custom VO (business name, area) waits for a product API key.
- **Mix targets:** voice −18 dBFS RMS, music bed −26 dBFS alone and ducked a further 8 dB under the voice
  (≈15 dB below speech), echo on music/fx only (never on the voice), output −14 LUFS, true peak < −1.5 dBTP.

## Run 7 (2026-11-27)
- **Close-ups aim at the clean-up, not at fixed coordinates.** `render/focus.py` compares the aligned
  before/after first frames (Lab, exposure-shift tolerant) and passes `P.focus` (up to 2 points) to templates.
  Labels on close-ups are generic ("Up close") because we can't know what object is there.
- **Text avoids the subject on still-ish shots.** `P.busy[before|after]` (edges + texture + distinct objects
  per band); hooks and result lines drop to the lower zone (with a deeper bottom scrim) when the top band is
  clearly busier. For hooks the after frame counts too when aligned (structure reads better without grime).
- **Third template = Roof soft wash**, not window cleaning: roofs are the most dramatic before/after and the
  highest-ticket job these contractors sell. Its reveal is a top-to-bottom rinse wipe (vmask), the way a roof
  is actually rinsed. Stock VO take cost 210 credits (budget ≤400/run kept; account showed 11,814 left before it).
- **Remote render hand-off = GitHub pre-release as a mailbox** (`worker/remote.py`, `render-job.yml`): the
  web box uploads clips, dispatches the workflow, polls, downloads the reel and deletes the release + tag.
  Outbound HTTPS only. A bucket replaces the release later; the dispatch stays.
- **Going online needs durable storage.** Render free's disk is ephemeral and the service sleeps after 15 min,
  so uploads and job records would vanish. Not worth deploying without a bucket; the bucket (Cloudflare R2,
  needs an account + card) is the one true blocker → NEEDS_ARON.
- **Wikimedia Commons rate-limits this sandbox (HTTP 429)** on both API and uploads. Don't spend run time on
  it; placeholder footage per surface (pavers, siding, roof) covers tests, real clips come from Aron.
- **Pre-upload footage check** in the web form uses the renderer's rules (min seconds per slot, sideways, low
  res) and warns, never blocks.

## Run 8 (2026-11-28)
- **End card = proof + one action.** Before|after proof card (footage drawn by the compositor in a rounded box at
  the focus point), logo + name row, a full-width accent CTA button readable by 0.8 s. Default CTA copy is an
  action: "Get a free quote". Background after-frame blurred hard (no ghosting of windows/doors).
- **Driveway** = 2.8 s hook, 4 s action, 3.6 s split, 1.6 s up-close wipe, 3 s end card. VO re-timed, no new take.
- **Fourth template = Window cleaning** (third trade in the one-liner). Signature reveal: a squeegee pulled across
  the glass (crisp edge, drawn blade). Stock VO take 184 credits (budget kept: ≤400/run, 11,111 left before).
- **render-samples runs on manual dispatch only.** Every run dispatches it once at the end. Free Actions minutes
  (2,000/month) are for customer reels.
- **Built-in quote page** (`/q`) is the default destination of every reel (end card shows `<host>/q`, captions
  carry `?r=<reel>`). A contractor's own quote URL still wins if set. Leads are files in `data/leads/` until
  Postgres. Unknown `?r` ids are dropped. Honeypot, no captcha (friction kills conversions).
- **Sign-in before going online:** one password per deployment (`CREWREEL_PASSWORD`, HMAC-signed cookie, 60 days).
  Public: `/q`, `POST /api/leads`, finished reels and posters (they're made to be posted; ids unguessable).
  Real accounts come with multi-tenancy.
- **Guided camera in the browser**, not a native app: MediaRecorder, no audio (the reel replaces it), clips kept in
  IndexedDB for 3 days so before/after can be filmed hours apart; the before frame is the ghost for the after.
- **4:5 feed version = layout via safe zones, then crop** (band y 285..1635 of the 9:16 canvas). One template serves
  both; opt-in per job because it doubles render minutes.
- **Foley:** synthesised reveal sounds (squeegee, rinse) via `meta.sfx`, kept ~6–10 dB under the voice;
  FX peak −14 dBFS; whooshes band-limited to ≤4.5 kHz.
- **Byline under every hook** (logo + business name): most viewers never reach the end card.
- **No ElevenLabs music** for the bed: it would blow the 400-credit/run budget. Synth bed stays for now (NEXT #4).
- **Quote alerts = Web Push first** (free, no accounts; VAPID keys in the data folder). Email/SMS later as fallback.
- **Fifth template = Deck cleaning.** Reveal = board-by-board cascade (eight bands). Stock VO 183 credits; this run
  spent 367 of the 400-credit budget.

## Run 9 (2026-11-29)
- **Process section = rail + plate.** Step number/name and a per-clip progress bar sit directly above the method
  plate (one column). Templates with one action clip (driveway) get no rail; a single segment says nothing.
- **Close-ups read the original upload** when it has >= 1.25x the canvas resolution (cap 2x for memory/runner
  time). Portrait video and photos only; landscape (pan-cropped) clips keep the mezzanine. `CREWREEL_NO_DETAIL=1`
  turns it off. Cost measured: ~+5% render time on 4K input.
- **Colour pipeline is BT.709 everywhere** (convert with `out_color_matrix=bt709`, tag 709, tv range). Untagged
  HD input is assumed 709. HDR keeps the zscale tonemap.
- **Uploads are resumable**: 8 MB chunks, server-side offsets, no client-side upload library. Whole-file PUT still
  accepted (older clients/tests). When a bucket arrives, this maps onto S3 multipart with the same client loop.
- **No third-party music from archive.org/ccMixter** for customer reels: provenance can't be verified and a
  Rights Manager claim on a contractor's ad is worse than a plain bed. Revisit with a licensed library when
  there is revenue.
- **Music is arranged on the edit, not looped** (`render/music.py`, run 9b, applied run 11): bar downbeat phased
  onto the reveal (`impacts[0]`), tempo 96–112 chosen so the end card (`cuts[-1]`) lands on a beat; filtered intro →
  one-bar build → drop with kick/clap/hats/bass + gentle sidechain → drums out under the CTA. Stereo bed, voice +
  thump centred, whooshes sweep across. Per-job variety seeded by job id. Keep the META convention in new templates.
- **Landing page lives at `/start`** in the same Next app (public, like /q); the app home stays behind sign-in.
  Split hosts later (marketing domain vs app) when there are accounts. Its look has its own tokens (`app/start/start.css`).
- **Landing page shows only real customer reels**, listed by hand in `web/public/showcase/showcase.json` with
  `permission: true`. With none, the hero explains the reel as an edit timeline — no test footage, no stock, no AI.
- **Trial sign-ups = interest capture until Stripe**: stored with utm_*/fbclid, listed at `/signups`; Aron sets each
  one up and emails the login himself. No card asked, so the page may say "No card needed for the trial" — change
  that line the day Stripe asks for one.

## Run 11 (2026-11-30)
- **End-card backdrop is graded, not dimmed**: `tone: {luma: 34, sat: 1.35, fall: .4, lift: accent}` — every reel's
  last frame has the same deep backdrop whatever the footage. Use `tone` for any future text-over-footage backdrop.
- **Close-up framing penalises crops that slice through objects** (windows/doors judged on both frames). Weight .7
  at a border objectness of .35; change-score still decides between clean views.
- **Result VO line starts 0.1–1.0 s after the reveal impact** in every template (test enforces).
- **Before/after are colour-matched from unchanged pixels**, halfway, capped ±25 % exposure / ±12 % WB; no grade
  when the stable set's log-ratio spread (p90–p10) ≥ 0.30, full at ≤ 0.12; the clean-up keeps ≥ 60 % of its
  lightness change. Conservative on purpose: an un-matched reel looks amateur, a mis-matched one lies.
  `CREWREEL_NO_MATCH=1` disables.
- **Plan = env per deployment until accounts** (`CREWREEL_PLAN`, `CREWREEL_ENFORCE_LIMITS`). Counted: queued /
  rendering / done in the UTC calendar month; failed renders and drafts don't count. Usage always visible.
- **Commons media is test-only** if it ever downloads: CC BY/BY-SA clips may be used to tune the pipeline, never in
  customer reels, ads or the landing page.
- No ElevenLabs credits spent this run (0 / 400).

## Run 12 (2026-12-01)
- **Deck bands follow the real boards** (`render/boards.py`): seams = thin gaps darker than both sides (≥ 12
  levels, multi-width), must cross ≥ 35 % of the frame as a line, slope searched ±14°, spacing regular (neighbour
  ratio 0.6–1.6). ≥ 3 seams or no seam bands; > 12 boards are grouped (cuts still on seams). Boards across the
  frame wipe left→right top-first; boards running away from the camera wipe top→bottom left-first. Band ends on
  seams are 6 px crisp (hidden in the gap); even fallback bands keep the 40 px soft ends.
- Seam masks are measured at the alignment zoom; the renderer rescales them when the tripod lock crops further.
- No ElevenLabs credits spent this run.

## Run 13 (2026-12-01)
- **Window reveal = one squeegee per real pane** (`render/panes.py`): a bar is a pair of long parallel edges
  (≥ 45 % of the frame) 0.8–9 % of the frame apart whose inside differs from both sides by ≥ 14 levels the same
  way (white or dark frames); slope searched ±4.5°; only bars both visits agree on; > 3 bars on an axis = a
  pattern (siding, blinds) → no grid; panes < 12 % of a side are dropped. 2–12 panes, reading order, one blade at
  a time (next pull starts at 80 % of the last) with a lift-off fade; pane mask edges in the bar's middle, blade
  ends at the bar's edge. The pull still ends at the same moment (impact + result VO unchanged); more panes start
  earlier (span 1.3–1.65 s). One squeegee sound per pane.
- **Roof rinse = a water front**: compositor `ragged` (fixed wavy sheet + narrow runs, ±110 px) and `wet` sheen
  (+16 % toward white, 150 px falloff) replace the 260 px feather and the white CSS band. Front follows the
  shingle-course slope from `boards.seams` (axis h, |slope| ≤ .25), else level.
- **Windows close-up** centres on the pane holding the strongest change (grid known); faint change (focus score
  < 3) pushes in 1.32→1.42x instead of 1.6→1.75x.
- Tripod-lock rescale of measured masks works for zoomed close-ups too (`rescale_cut`, footage space).
- Commons API unreachable from the build machine this run (empty response); no footage fetched.
- No ElevenLabs credits spent this run.

## Run 14 (2026-12-02)
- **Every reveal and close-up copies the real tool.** No soft sideways blur wipes and no light-bar sweeps anywhere.
  House wash = top-down water front (walls are rinsed top-down), same as roof; close-ups of house/roof rinse,
  deck close-up wipes the boards in view on their seams, driveway close-up = surface-cleaner passes.
- **Surface-cleaner passes** (compositor `passes: {r, feather, strokes: [[cx, from, to]]}`): swath radius 200 px at
  ~1.65x zoom (~1/3 of the frame), 3 serpentine passes, 0.38 s each, ~20 px overlap. Sound kind `surface`.
- **Water front shape**: smooth sheet (≤ 3 slow sines) + 4–6 runs as half-ellipses 7–15 px wide (round drip
  tips), edge 22 px; median of the front sits on the line. Run 19: the surface is clean only where the **sheet**
  has passed; a run ahead of it **wets the dirt** (16 % darker, sides fade over 24 px of lead), it doesn't reveal
  clean surface (whitened runs read as icicles on siding and white spikes on glass). The wet film trails the sheet
  and reads **darker + 18 % richer** over 150 px with a 3 px lip of light (+7 %), never a white glow. Runs and film
  are gated by where after differs from the layer under it (lum diff 6→18, blurred ~16 px): no streaks on the lawn
  past the gutter, no wet sky. Pace 0.4·linear + 0.6·inOutSine over the rinse window.
- House wash: rinse W0 = action+0.6 → W1 = action+2.3, impact W1−0.1, result VO moved 10.9 → 11.5 s (same take,
  split on pauses, no new credits).
- Don't `npm install` at the repo root on the build machine: the pinned playwright doesn't match the preinstalled
  browser; the global playwright works.
- No ElevenLabs credits spent this run.

## Run 15 (2026-12-03)
- **Hooks tease the result, they don't spend it**: during the hook one unit of the real clean-up happens (driveway:
  one surface-cleaner stripe; deck: one board), at ~1.0 s, through the focus point, then holds to the cut. The full
  reveal still comes later. Only when before/after are aligned; deck only on measured seams (a band cut mid-board
  would give it away). Next: windows (one pane pull), house/roof (a single rinse run), same rule.
- No ElevenLabs credits spent this run.

## Run 16 (2026-12-03)
- **All five hooks tease the result** (run 15's rule, finished): windows — the squeegee pulls once across the pane
  under the focus (only on a measured grid; a full-frame blade would be the reveal itself); house wash + roof — one
  lane ~1/5 of the frame rinses top-down through the focus (`M.rinseLane`: the template's water front at 70 px runs,
  36 px soft sides because rinse water fans out, lane follows the footage under the hook's zoom). At 1.0 s, ~0.6–0.9 s
  long, holds to the cut, with its sound. Only when aligned.
- **Edges that sit in a bar's middle cross-fade over ~90 % of the bar** (compositor `feathers` / `vfeathers`, per
  edge). Frames and glass get wiped separately in real life, so a hard line down a mullion reads as a seam; the
  moving blade edge stays crisp (6 px).
- **End card proof keeps a slow push** (zoom 1.15 → 1.22, 1.2–3.2 s into the card) so the reel never sits still at
  its end; small and slow so the eye stays on the CTA.
- Push access works again (run 15's patch applied first). Commons still 429 (one try).
- No ElevenLabs credits spent this run.
- **The end card grows out of the last shot** (run 17). The full-frame close-up shrinks into the proof card — box,
  corner radius and framing (zoom eased in log space, focus) move together, cubic-bezier(.35, 0, .05, 1) over
  .65 s — while the blurred backdrop opens around it; the before then wipes in from the left to the middle. The
  old hard cut to an empty dark frame (card fading in over 0.3 s) read as the reel ending early. Templates pass the
  close-up's last framing (`EndCard.layers(t, start, from)`); clip time stays the card's own so each sequential
  decoder sees one time per frame (before/after are tripod-locked, the jump doesn't show). Scrim fades with the
  "Up close" label over the last .3 s so nothing pops at the join.
- Push denied again in run 17 (repo not in the run's authorized set); commits saved as a patch in the claude.ai project.

## Run 18 (2026-12-04)
- **The text scrim stays on across the end-card join** and fades with the card's landing (`EndCard.entrance`),
  replacing run 17's "scrim fades with the label over the last .3 s": lifting it before the cut brightened the last
  shot ~50 % (house wash luma 122 → 185) right before the backdrop darkened it again (→ 81), a visible pump. Now the
  join is monotonic (120 → 123 → … → 89).
- **The end-card proof has its own framing** (`focus.proof_point` → `P.proof`): the card is a wide, short view
  (1080/z × 681/z px at z 1.22) split down the middle, so a view scores by the *weaker* half's change (both halves
  must show the clean-up), with a harder slice penalty than close-ups (.85: it's the longest-held frame) and the
  divider kept ≥ 4 % of the width off vertical bars (a divider beside a mullion reads as a double line). Falls back
  to the close-up point when nothing scores.
- **Hook teaser continuity**: when the reveal returns to the hook's shot, the unit the hook cleaned is still clean —
  deck board (cascade + sheen skip it), window pane (the squeegee skips it, no blade, no sound), house/roof lane
  (held under the rinse sheet). Driveway's labelled before|after split stays pure before on its left: it's a
  comparison, not the process.
- **Proof clip time carries on** from the close-up's last frame (`from.t`, +0.3 s per second); the after clip may
  need ~5.4 s (roof) — shorter clips get gentle slow motion, which beats a jump back in time at the join.
- **Poster = `META.poster`** from each template (half clean mid-reveal when aligned; the settled after when not),
  written by render.py to `<reel>.meta.json`; worker falls back to the fixed `POSTER_AT`.
- **`scripts/cutaudit.py`** is the join check for every real-footage render (cuts vs moves vs glitches, pumps).
- Push access worked this run; run 17's patch applied first. No ElevenLabs credits spent.
- **Unaligned reveal = zoom-through cut, never a crossfade** (`M.zoomThrough(t, TC, base)`): before zooms +30 % with
  blur up to 36 px over .22 s, cut at `TC` (the reveal's impact; driveway T.action + 1.2), after settles over .35 s.
  Tags switch on the cut; AFTER held .7 s past the wipe end. Unaligned META.sfx = one whoosh ending on the cut
  (`audio.SFX["whoosh"]`), no tool sounds over a still before.
- **Unaligned end card** frames its after-only proof with `focus.card_framing` (cleanest wide view: nothing sliced by
  the card's edges, near the middle) instead of the default centre.

## Run 20 (2026-12-05)
- **Real-footage bank, test only** (`scripts/realbank.py fetch|render` → `footage_cc/`, gitignored): openly licensed
  contractor photos via the Openverse API thumbnail proxy (CC BY / BY-SA, Flickr) + one public-domain-marked
  archive.org high-rise wash clip. Never in customer reels, ads, the landing page or the showcase. Commons still 429.
- **Finding: real before/after pairs are NOT shot from the same spot.** Of 6 real pairs, none truly lines up
  (different viewpoint/storey/zoom; see the tile gate below). The unaligned path (zoom-through cut) is the main path, not a fallback,
  and gets first-class design: side-by-side end card, detail-aware close-ups.
- **Landscape before/after share one still window** (`ingest.pair_window`): camera offset by orientation agreement on
  a quarter-size grid (saturating edge weights; phase correlation locked onto the lift's boom), window = structure
  agreement × change × calm (nothing that moves in either clip) × not lawn/sky × mild centre. If no offset agrees
  (≥ .15), each clip gets `still_window` (texture away from motion and scenery). Photos too. The window is kept even
  when alignment then fails: the cut still compares the same subject. Action clips keep following the action.
- **Action crop**: camera move removed (phase correlation between frames) before motion; motion above a noise floor;
  texture normalised per frame and weighted .25 so it only breaks ties (raw edge sums were 3–4x motion on real
  footage: the crop parked on the boom and a logo).
- **Alignment gate**: absolute floor `MIN_SCORE = .12` (a different-storey pair scored .06 and got a split that sliced
  the boom; placeholder pairs score .20–.75). Identity that already scores ≥ `LINED_UP = .3` counts as aligned
  (a shared window or a tripod; "must beat identity by .03" only guards the low end).
- **Tile agreement gate** (`align.tile_agreement`, `MIN_TILES = .15`): after the global gates, edge orientations
  must agree tile by tile (median of a 3x5 grid). The global score is half low-pass luminance and passed two real
  pairs shot from another spot (walkway .38, deck .56) whose split broke the path at the divider; their tiles agree
  at .02/.07 vs .31–.80 for true pairs. With it, **0 of 6 real pairs align** — the line-up check in the camera is
  how aligned reveals will happen.
- **Scenery** (`ingest.scenery`: green or bright-blue) is never the subject: windows, unaligned close-ups and card
  framing all discount it.
- **Unaligned close-ups** (`focus.detail_points`): well-exposed detail (local contrast capped at 14: concrete grain
  or an edge is enough), no plants/sky, nothing sliced, centre prior .6. When the best scores < 3, or the after's
  source is low-res (src_px < .55), `P.closeScale = .35` and every template's punch-in (`M.close`) becomes a calm
  ~1.2x result hold instead of 1.6x into blank wall or mush.
- **Unaligned end card = side by side**: the after lands framed so its subject sits in the card's right half
  (`card_framing(view_w=.5)`), then the before wipes in behind the same divider in its own tile (left half + corner
  radius) with its own framing (`P.proofBefore`) and its own slow push. Same chips. The format contractors post
  themselves; the after-only card dropped the comparison where viewers decide.
- **Guided camera line-up** (`web/lib/lineup.ts`): 54x96 grey, orientation agreement over shifts ±20 % x / ±14 % y
  (coarse step 2 + 3x3 refine) at 5 zooms .86–1.15; near-ties go to zoom 1. Hints: score < .18 "Find the spot…",
  zoom > 1.05 "Step a little closer", < .95 "Step back a little", offset ≥ 3.5 % "Aim a little left/right/higher/
  lower", else green "Lined up — hold it there". Runs ~3x/s only while framing the after (not while recording); a
  new hint shows after it comes up twice in a row.
- Held-wide close-ups are labelled "The result" (house wash: "The result" / "Finished").
- Low-res hint no longer repeats "hold the phone upright" (the landscape hint says it); a held landscape crop says
  "framed it on the surface" instead of "followed the action".
- Push access worked; run 19's patch applied first. No ElevenLabs credits spent.

## Run 21 (2026-12-06)
- **Pair window offset includes scale**: `ingest._offset` returns (s, dx, dy); scales .86/.9/.94/1/1.06/1.11/1.17
  (same range as the guided camera's line-up check); a scale other than 1 must beat 1 by 6 %. The after still keeps
  its own aspect (it was resized to the before's shape — a few % squash on photo pairs of different heights).
- **Gentle affine** after the similarity in `align.estimate`: accepted when singular values within 6 %, shear < 4 %,
  corr +.015 and tile agreement no worse. Everything downstream already used warpAffine; `meet_halfway` now takes
  the principal 2x2 square root (exact for similarities too). Homography stays on NEXT for bigger view changes.
- **Rinse runs taper**: `run_strength(along) = RUN_WET * (1 - .65 * along^1.3)`, sides blurred 9 px horizontally.
- Real bank set `siding` (ppressurewash, Flickr, CC BY-SA 2.0; + waynewalterberry siding/ladder, CC BY-SA 2.0).
  Test only, never ads/landing/showcase. Composite splits accept a measured divider row (`top:500`).
- No push this run (see NEEDS_ARON #0); saved as `claude/crewreel-patches/run21-2026-12-06.patch`.

## Run 22 (2026-12-06)
- Run 21's patch applied from the project first (push works this run).
- **Held-wide close-ups never replay the reveal** (`P.closeScale` set): aligned roof / deck / windows / house wash
  hold the after (no second rinse / board wipe / squeegee, no tool sound) — at ~1.2x the close-up is nearly the
  reveal's own framing and the wall visibly got dirty and clean again (real siding reel, 14–15 s). Driveway keeps its
  surface-cleaner passes: there the reveal is a split, the passes are the only process shot.
- **House wash held wide = one result shot, end card 1.5 s sooner** (T.details 17 → 15.5, reel 20 → 18.5 s, CTA VO
  17.3 → 15.8 s, same take). Two "details" of the same still after kept it on screen 11.2 → 17 s on real unaligned
  footage. The end card grows out of the one result shot (same framing across the join; cutaudit: a move, no spike).
- **Card framing judges slicing against the best the job allows** (`focus.card_framing`): slice penalty measured
  above the lowest edge-cut of any non-scenery view. A subject bigger than the card (a fence) slices something in
  every view; without this the real fence card framed the lawn, the only view that sliced nothing.
- **Shaded lawn is scenery on after frames** (`ingest.scenery(shade=True)`: dark olive, Lab a < 126, b > 134,
  L < 125). After frames only (card after tile, unaligned close-ups): on before frames moss/algae — the dirt — is
  dark olive too.
- **Ground templates (driveway, deck) frame the end-card after tile on the surface** (`ground=True`): centre prior
  at y .62, no slice penalty, no reward for doors/windows, away from plants/sky/deep shadow. The real walkway card
  showed shrubs and a front door; now it's walkway | walkway.
- `ALIGN_DEBUG=1` prints the alignment gate inputs (identity score, best score, angle, scale, shift).
- Real bank +3 composites (fence, deck2, door; ppressurewash, CC BY-SA 2.0, test only). None aligns: all shot from
  another spot on inspection (fence ~6 % wider and lower; deck2 rotated; door a step aside).
- **BEFORE/AFTER chips never share a zone with the result line** (`M.chipsAway`, called after relayout): on an
  unaligned reveal both chips sit in the zone the result line isn't in and swap in place on the cut (the AFTER chip
  covered "Same day." for ~.7 s in house wash, roof, deck, windows). Aligned: tags finish fading by W1+.2, before
  the first word rises. Test sweeps every frame of every template (reel, feed, aligned) for chip/text overlap.
  Unaligned chips share one spot (the first chip's left edge) so the swap reads as one chip flipping.
- **Homography is a diagnostic first** (`align.estimate_homography`: SIFT 4000, ratio .75, RANSAC 4 px seeded,
  ≥ 8 inliers, same tile gate, cover ≥ .75). Printed by `realbank render` (`CREWREEL_HOMOG=1`) for every pair the
  renderer can't align; not used for reels until the warp runs through Clip / stabilize / focus and a door-like
  pair's rinse reads clean at full res. Bank: it would align the door pair (.55) only.
- No ElevenLabs credits spent this run.

## Run 23 (2026-12-07)
- **Crop borders are the last rows/columns inside the view** (`edge_cut`): a view flush with the frame's edge is judged
  on what that edge cuts, like any other border.
- **Only things a view could hold whole can be sliced** (`focus.fits`, card framing only): a fence, a wall of siding
  wider and taller than the card is the subject. Close-up/proof points keep plain objectness (unchanged behaviour).
- **The before tile shows what the after tile shows** when the two visits share structure (`ingest._offset` score
  >= .12): the after tile's height mapped into the before is a prior (x(1 - 1.2*|dy|)), not a lock. Different views
  keep their own framing. Ground templates frame both tiles as ground.

## Run 24 (2026-12-07)
- **Side-by-side tiles at equal scale**: unaligned end card = after lands alone on the card, then slides into its own
  tile (`proofAfter`) as the before wipes in; each tile shows a whole frame width at `TILE_ZOOM` 1.12. Matched
  visits: the visit shot from further back is magnified by the measured scale, capped 1.3 (`focus.tile_zooms`).
  The card's landing framing is pulled toward the after tile's subject.
- **Held wide = no close-up shot** (all templates except driveway, whose passes are its process shot): the end card
  grows from the reveal's last frame; CTA VO line shifts with it. Templates' listed lengths become ranges.
- No ElevenLabs credits spent this run.

## Run 25 (2026-12-08, applied from the project patch by run 26)
- **Driveway held wide too, when unaligned**: no "The result" shot of the same still; the card grows from the
  reveal's last frame (13.4 s). Aligned driveway keeps its surface-cleaner close-up even when held (new picture).
  Listed length "13–15 s".
- **Footage never freezes before the card**: every layer's footage clock advances (driveway's unaligned reveal read
  a fixed t=1.5 s). Guarded by a whole-reel scan test for all five templates.
- **Card landing sits inside the after tile's view** (`card_framing(inside=)`), on top of the near_fy pull.
- No ElevenLabs credits spent this run.

## Run 26 (2026-12-08)
- **Side-by-side end card is one move** (supersedes run 24's "after lands alone, then slides into its tile"): the
  divider rides the card's entrance (`divX = .5·cardK` when proofBefore + proofAfter), the after shrinks from the
  last shot's framing straight into its tile while the before slides in. Reason: a wide card can show only ~.29 of a
  9:16 frame's height, the tile ~.58 — the two-step landing zoomed in and back out (fence lattice gone ~.8 s).
  Rule: the after never shows less of its frame than its tile does; its scale only falls (tested).
  `params.proof` is no longer what the viewer sees on side-by-side cards (kept: legacy proofBefore-only path).
- **No colour match on unaligned pairs, even "matched" ones**: tried warping the after by the `_offset` similarity
  and running `match.estimate` on the overlap — real pairs misregister too much (door ~.2 of the frame: a step
  aside needs perspective); ratio spread .54–.69 per pixel, ≥ .72 blurred, vs the .30 gate, so every bank pair
  backs off. Not shipped. Revisit only with homography alignment (NEXT).
- **Delivered audio ≤ -1 dBTP**: limiter ceiling -2.6 dBFS (AAC adds up to ~1.1 dB; driveway was -0.9 dBTP).
  Loudness stays -14 LUFS.
- **Tile zoom is not capped by source resolution** (dropped NEXT #6): the tile upsamples less than the full-frame
  shots of the same source, so it is never the softest frame of a reel.
- Landing says "13–20 second reel".
- No ElevenLabs credits spent this run.

## Run 27 (2026-12-09)
- **Before|after photo per job (`render/still.py` → `photo.jpg`)**, 1080x810 (4:3): Google shows post photos 4:3,
  so the 9:16 poster (540 px wide, reel text on it) lost most of itself as the Google Business post image.
  Aligned = one view split down the middle on the proof point (zoom 1: the render space already carries the
  alignment's crop zoom); unaligned = the end card's proofBefore / proofAfter framings as two 2:3 tiles. Only
  BEFORE / AFTER chips (end-card style, 30 px — a size up, they carry the message in a still); no logo, CTA or
  text: Google shows the business name on the post. Real frames only (same first frames the card uses).
- photo.jpg is private (signed-in), like feed.mp4: it is the contractor's asset, not public proof.
- The job page shows it inside the Google Business post card with a download; the row button reads
  "Before/after photo" (poster button kept only for jobs rendered before this run).
- Reel-only (`--frame reel`): the feed render doesn't write a second copy. An error there never sinks the reel.

## Run 28 (2026-12-09)
- **4:5 before|after photo per job (`still.make_feed` → `photo-feed.jpg`, 1080x1350)** for a Facebook / Instagram
  photo post (4:5 = the tallest feed photo both show). Stacked, before above / after below, each half full width
  (a 2:5 side-by-side tile is too narrow to read at feed size). Aligned = **the same landscape window on the proof
  point in both halves** — not one view split across the middle: on the siding pair that put the clean-up above
  the divider and the lattice below it. Unaligned = each visit on its own card framing. Chips bottom-left of each
  half (same style/size as the 4:3). Private (signed-in), like photo.jpg. Shown in the job page's Caption card
  ("Post it with the reel, or as a photo post with this before/after"), max 300 px wide.
- Unaligned reveal chips: `M.chipsAway` reads the lead chip's x from the stylesheet (`getComputedStyle().left`),
  never `offsetLeft` of a hidden element. Rule: no layout read from an element while it is display:none.
- No ElevenLabs credits spent this run.

## Run 29 (2026-12-10)
- Templates: `seek(t)` must give the same frame whatever was seeked before (tested on all five templates, aligned
  and not). Deck / windows aligned BEFORE/AFTER tags are made visible before they are measured.
- Text keeps 40 px off every frame edge at every 0.1 s with the web form's longest allowed copy (tested).
- **Homography alignment**: tried when no similarity aligns the pair, and also when the similarity is accepted but
  a homography agrees clearly better tile by tile (+.05). Split: after-only, half-way (matrix square root,
  Denman–Beavers — no scipy on the render boxes) or before-only, whichever magnifies least; accepted only at
  crop <= 1.2x, peak magnification (crop included) <= 1.3x, and no more than .08 extra crop over the similarity.
  Real siding pair now goes through it: SIFT-match residual median 4.1 -> 1.2 px, p90 7.7 -> 3.6 px at 1080;
  crop 1.165 -> 1.18. Real 'door' pair (shot from much farther back) needs >= 1.44x either way: stays the cut —
  a soft upscaled half beside a sharp one is worse than the zoom-through.
- Known gap: landscape pairs pick their 9:16 window with a similarity offset (`ingest.pair_window`), so a
  perspective-shifted landscape after can lose the pair before alignment sees it (synthetic 'sidestep' set).
- No ElevenLabs credits spent this run.

## Run 30 (2026-12-10)
- Push worked; run 29's patch applied first (git am from the project copy), then pushed.
- **Landscape pair window through a homography** (`ingest.pair_window`): SIFT on 2x stills (720 px wide; 33 -> 164
  inliers on the siding pair); used over the camera offset when its edge agreement is > .05 better. With a
  perspective warp, windows are weighted toward where the two visits are at the same local scale
  (exp(-(log s)^2 diff / .004)) — align caps magnification at 1.3x, so that's where the split can line up. The
  window's centre maps into the after through the warp. Degenerate guard only (.4–2.5x local scale).
- **4:5 feed photo = side by side** (before left, after right, full height), reversing run 28's stacked layout:
  from upright footage the stacked landscape tiles kept ~30 % of each shot (chimney -> brick corner); side by side
  keeps ~70 %. The run-28 worry ("2:5 tile too narrow") didn't hold when compared at feed size. Unaligned tiles —
  4:3 and 4:5 — keep only the ratio of the card zooms (wider visit at 1x).
- **Unaligned hook peek** (`M.peek`): the after slides in as a 340x480 rounded card + AFTER chip (own framing =
  proofAfter) in the corner away from the hook text, from min(1, .38·hook) s to the hook's end; soft 'peek' sfx
  (.6x whoosh). Never over text (tested, longest copy, reel + feed). Aligned reels keep their in-place teasers.
- **Unaligned poster = made 9:16 stacked before|after** (`still.make_poster`, chips 46 px) — the reels grid and
  the quote page's recent work showed the after alone. Aligned keeps the reel's half-clean frame.
- Driveway unaligned chips share one spot (top-left), like the other four.
- Peek rule: any hook without an in-place teaser gets the peek (unaligned reels; aligned deck without seams,
  aligned windows without a pane grid). Framing: proofAfter, else the aligned proof point.
- **Unlined visits get a re-shoot tip** on the after (`not_lined_up`, job page "For next time"): film the after
  with Film (ghost + line-up hint) to get the split reveal.
- **Honest stock VO** (`M.honestVo`): VO lines carry `field` (hook / method / result); if the crew rewrote that
  field the line is muted + uncaptioned (whitespace / *accent* changes don't count). The take still splits over
  all lines. Form text tells crews.
- Quote page play button top-right (it sat on the poster's divider).
- **Default copy makes no claim a crew may not stand behind.** Driveway's stock VO method line is cut after
  "soft rinse." (`keep: 6`, cut in the take's pause) — "No harsh chemicals" is false for most crews (post-treat).
  On-screen default: "Surface clean + soft rinse. An even finish, edge to edge." Windows' stock line started
  "Pure water, ..." then the squeegee — two methods (water-fed pole vs traditional); the reel's reveal is a
  squeegee pull, so the take skips its first two words (`skip: 2`): "A scrub, then the squeegee, frames and sills
  included." On-screen default: "Hand scrub, then the squeegee. Frames and sills detailed."
- No ElevenLabs credits spent: the account had 5,872 characters left (< the 8,000 floor), so no new takes.

## Run 32 (2026-12-11)
- Push worked; run 31's patch (music lift under muted VO lines) applied first with `git am`, then pushed.
- **Text over pale ground is measured, not guessed.** `focus.light_profile` (85th-pct luma per band, text column) per
  clip (first + middle frame) -> `P.light`. Captions get a soft dark radial pool behind the words (strength 0 at
  luma .45 -> .5 at .75; brightest clip under the caption counts). The scrim deepens top / bottom independently
  (`M.scrimFit`, extra gradient fades in from luma .6 -> .85 in that text zone). Dark footage is unchanged. Real
  'pool' caption read grey-on-grey; real deck hook over pale sky: sky behind the text 133 -> 98.
- **Feed (4:5) scrim sits on the feed band** (285..1635): its dark edges were being cropped off.
- Hook peek card: 3 px .58 white edge + wider, deeper shadow (.55) — concrete-on-concrete cards vanished.
- **`*word*.` accents work with trailing punctuation** (stars showed in "a *reel*."): applies to crews' hooks too.
- **Ad A is a template** (`templates/ad-reel-sells`, `scripts/make_ad.py`): customer reel in a phone over its own
  blurred colour, quote-request alert on its screen, offer card ("Film the job. Get the reel." / Start free trial /
  "7 days free · then $49/month"). Hook default makes no number claim ("Your best job this week. Now it's a reel.").
  Only a real customer's reel, with their OK, ever goes in (test renders use the CC bank, never published).
  No VO yet (credit floor). Not in the worker's template list.
- **Ad B = same template, `concept: "B"`** + `scripts/capture_film.py`: DevTools screencast (crisp JPEG frames,
  held until the next change, stitched at 30 fps) instead of Playwright recordVideo (soft VP8). Viewport 405x720
  at 8/3 dpr = exactly 1080x1920, so the phone screen needs no crop. Capture plays at 1.8x (a ~17 s capture fits
  the 9 s slot with no slow-down); the reel enters 2 s before its poster frame.
- **Job page hints grouped** by message, filming order, "Every clip" when all; line-up tip first. Reels list counts
  distinct tips.
- **Quote page preselects the reel's service** (?r=<roof reel> -> Roof).
- **Natural sound (the crew's spray) under process shots.** Where an action clip fills the frame at 1x, its own
  audio from the clip time shown plays under the music: band-limited 180 Hz–10 kHz, gated by spectral flatness
  (300 Hz–8 kHz; keep .15 -> .30) so only noise-like sound passes — the real houston clip measures intro music
  .07–.12 vs washing .41–.44 — levelled to −30 dB RMS (under the −26 bed), ducked a further 12 dB under the voice,
  peaks ≤ −12 dBFS, 120 ms fades. None for slowed clips, photos, or clips under 20 % noise-like (talk / radio).
  Reason: pressure-washing content lives on that sound; a radio or crew chatter must never reach a reel (copyright
  mutes, swearing). realbank keeps houston's audio now.
- ElevenLabs: 5,628 characters left (< 8,000 floor; resets 2026-12-13 17:09 UTC) — no spend.
- **Framed process shots (run 33).** A process clip (action*) that is landscape and either low-res (source height
  < 960 px: 720p video, web-size photos) or wider than 2:1 is no longer pan-cropped to 9:16 — that showed a narrow
  slice at 2–4x upscale (real bank: a 1024x435 spray photo became a 245 px slice at 4.4x, wand cropped off; the
  640x360 houston lift became grey mush). It is shown whole as a sharp rounded card (56 px margins, radius 28,
  centred at 57 % height, soft shadow) over a blurred, dimmed, slightly desaturated copy of itself. 1080p+ landscape
  keeps the action-following pan; before/after keep the shared pair window (the reveal needs full bleed). The crew
  gets "Filmed sideways: the reel shows the whole shot as a card…" instead of the low-res hint.

## Run 34 (2026-12-12)
- **One card for every framed process shot.** Run 33's cards took each source's own aspect, so the real door set's
  4:3, 3:2 and 2.35:1 photos gave three card sizes at three heights and the method section jumped at every cut.
  Now every framed shot is a 968x646 (3:2) card at the same spot; the source is cover-cropped to 3:2 around its
  detail + motion (`ingest.card_focus`: Sobel energy, frame differences x3 when the clip moves, pulled 30 % to the
  middle). Background fill still uses the whole frame. Meta: `card_crop`.
- **Durable storage on the repo: built, NOT shipped.** `worker/durable.py` (mirror DATA to a `data` branch +
  `data-store` release assets, restore on boot) + Dockerfile / render.yaml / deploy/start.sh, all tested against a
  fake GitHub incl. a real web build restoring a wiped box. The commit was blocked by the session's safety check
  (customer data — leads with phone numbers, push keys — copied into git, where history keeps deleted leads
  forever). Saved as Project doc claude/crewreel-patches/run34-durable-storage-PROPOSAL.patch for Aron. If revived:
  keep PII (leads, sign-ups) and keys out of git history (assets only, or env vars), then ask Aron first.
- ElevenLabs: 5,351 characters left (< 8,000 floor; resets 2026-12-13) — no spend.

## Run 36 (2026-12-13)
- **Scrim follows the text.** Each half of the frame (top / bottom, split at the scrim's middle) is only as dark as
  the text in it needs: full where unplated text sits (hooks, result lines, captions, process rail), `SCRIM_FLOOR`
  = 0.3 elsewhere (a little stays for the app's own UI). Text on a plate/chip (background alpha >= .3) needs none.
  Depth changes on a cut within 1.2 s of the text (META.cuts + plan-derived base-footage changes), else 0.5 s in /
  0.8 s out; gaps < 1.6 s stay dark. Measured once per layout by seeking at 10 Hz (`M.scrimAt(t)` in every
  template's seek; `scrimFit` resets it). Reason: the reveal is the product; a constant scrim took 50-75 % off the
  after's top and bottom with nothing written there. The pale-ground deepening (run 31) still applies, scaled too.
- Real bank gets a **windows** set (stevendamron + aqua.mech, CC BY 2.0, test-only like the rest).
- ElevenLabs: 5,109 characters left (< 8,000 floor; resets 2026-12-13 17:09 UTC) — no spend.

## Run 37 (2026-12-14)
- **Ad A has a voice.** Blain, one take (`assets/vo/ad-reel-sells_blain.mp3`, 108 credits, eleven_v4, `[pause]` tags
  between lines so the take splits on them): "You did the work. / Crewreel makes it look like it. / Film the job on
  your phone, and get back a finished reel with your name on it. / Then see which reels bring in quotes. / Seven days
  free." on the hook / reel / alert / offer beats. Not captioned (every beat already has its line on screen for
  muted viewing). B and C stay without VO until they get their own takes (their copy differs).
- **Ad A cues the reel so the quote alert lands on its poster frame** (`make_ad.a_reel_from`: reel from
  posterAt - 9 s, capped so the phone never runs off the reel). Played from 0, a long reel put its before under
  "New quote request" (real roof reel: reveal 1.4 s after the alert). The ad's story is result -> quote; the cost is
  the reel's own hook, which the ad's hook covers. The phone shows the reel's own "Get a free quote" end card as it
  drops away — on message, kept.
- **Stacked before/after for landscape footage that would be soft full-bleed.** When the visits don't align and
  both are landscape (w/h > 1.15) with min src_px < 0.8 (gallery photos, 720p/1080p landscape video; 4K landscape
  keeps full bleed), the reveal is two 968x580 cards (before above, after below) over the end card's dark blurred
  backdrop, read from native-aspect copies (`ingest`: `<clip>.wide.png` for photos, `wide_pre` re-decode for video,
  capped at 2160 wide; render: `before@wide` / `after@wide` readers, `into_box` now cover-crops any aspect). The
  before opens alone near the process card's spot; on the reveal cut it slides up while the after rises in; chips
  inside each card; templates with a result line put it in a 268 px gap between the cards. The after card then
  grows straight into the end card's proof card (`EndCard.from`) and the proof tiles stay on the wide readers.
  Close-ups are held (the cards are the result shot). 4:5 feed: cards scale to the crop band. Reason: a 9:16 slice
  of a landscape photo threw away ~60 % of the picture and blew the rest up 3-5x (real roof 851x506: fine detail in
  the after 3.2x higher stacked, Laplacian 71 vs 22, and the whole roof + chimney in view instead of a brick
  slice). It is also the format contractors already post. Aligned pairs keep their in-place wipes (the better
  reveal). `CREWREEL_NO_STACK=1` turns it off.
- ElevenLabs: 34,699 characters left before this run (reset 2026-12-13); this run spent 202 credits / 399 chars
  (ad A + ad B takes). The parallel 00:39 run spent ~176 credits (its ad A take, unused; its windows take, applied).
- **Stacked reels have no scrim from the reveal on.** The text sits on the dark blurred backdrop between the cards;
  the scrim only dimmed the pictures (after card 50 % of source). The end card brings its own backdrop.
- **Stacked hook** (`stackHook`, render: stacked and min src_px < .45): the hook opens on the before card in the
  reveal's starting box over the dark backdrop, hook line on top (calmZone -> 0), peek card kept, no scrim; zoom
  1.06 -> 1.0 so it hands over to the reveal without a jump. Between .45 and .8 the hook stays full bleed (a 1080p
  landscape slice at 1.8x still reads; the immersive full frame stops the thumb better).
- **The parallel run's patch is superseded, not applied** (handoff updated); only its paid windows take was taken.
  While two tasks overlap, a run that sees fresh commits from the other picks different work.
- **Stacked reels' outputs:** poster = the reel's own frame at posterAt (cards + result line; the made 9:16 poster
  was two 4x slices); 4:5 photo post = stacked tiles from the wide originals (run 28's rejection of stacked 4:5 was
  about upright footage; landscape fills a 1080x672 tile almost whole); 4:3 stays side by side, read from the wide
  originals. Crew hint (`stacked`) replaces "will look soft" and points to filming upright with the Film button.
- **A past job's camera roll makes a reel.** Every slot takes a photo (process photos already render as drifting
  framed cards), and process shots are optional: with none uploaded, render sets `noProcess` and every template
  collapses its process section (`M.dropProcess`: later beats move up, the method VO line is kept in the list so
  the stock take still splits but is never mixed / captioned / given a lifted bed — audio `drop`). Unaligned
  photo-only reels cut to the after .6 s into the reveal (the hook already held the before ~2.7 s); the result
  line follows .7 s later. Reels run ~9.5–11 s. Reason: a trial user's fastest first reel is a before + after
  already on their phone; requiring a process clip meant "go film a job first". The Film flow still asks for the
  process shots and they still make the better reel (motion, sound, the method line).

## 2026-12-15 — burned-in labels (run 38)
- Gallery photos stamped "BEFORE" / "AFTER" (or a watermark URL) are cropped clean before ingest, not inpainted:
  inpainting a 200 px word leaves a smudge and edits the real picture; a crop only removes an edge. Cheapest single
  side per label, ≤ 22 % of the width or height; a same-shape before/after pair shares one crop (matching stacked
  cards, aligned pairs stay registered). Detection: tesseract on near-white and near-black binarised copies,
  confident (≥ 80) BEFORE/AFTER-like words or ≥ 85 long words, outer 30 % only (text in the middle belongs to the
  subject: a van, a sign). No tesseract -> nothing changes.
- A label too big to crop stays: our chip for that side is hidden (P.ownLabel) and the crew is told to upload the
  original. One label, theirs, beats two.

## 2026-12-15 — stacked motion, stacked peek, Ad C voice (run 39)
- **Stacked cards move at constant speed** from the stacked hook's first frame to the end card (motion.js
  stackPush: 1.035 + 0.011/s, the after card 1.45x faster, capped at 1.12). No eased starts or stops: an eased
  pull-out meeting an eased push is a visible freeze. Kept small because gallery photos are often ~850 px wide
  (already ~1.14x in the 968 px card).
- **The stacked peek reads the wide after**, framed on the wide picture by focus.card_framing (default scoring;
  ground scoring only for driveway / deck, as elsewhere — ground mode framed lawn on the fence). The 9:16 slice is
  chosen where both visits share structure, which on a cleaning job is often the part that wasn't cleaned.
- **Ad C has a voice** (Blain, 89 credits). C holds its hook to 4.2 s and starts its note beat at 9.0 s so each
  spoken line sits on its own on-screen line; A and B timings unchanged.
- **Two nightly tasks**: the 00:39 run's patch is applied by the 01:13 run each night it can't push (handoff
  doc in the Project). Keep doing that until Aron turns one task off.

## 2026-12-16 — cleaned in place (run 40)
- **Photo pairs are registered as whole pictures** (align.register_wide), not only as 9:16 slices. Candidates: SIFT
  homography, SIFT affine, the edge / ECC estimate, each polished with ECC. Gate: median tile agreement >= .5 measured
  against the plainer picture (mould adds edges), shared rectangle >= 55 % of the photo, magnification <= 1.7x, and
  nothing "moved" (pale -> dark and dark -> pale each on > 1 % of the picture; a clean-up turns one way). Strict on
  purpose: inside one card any misfit shows; a miss only costs the two-card layout. `CREWREEL_NO_REGISTER=1` = off.
- **Soft landscape + registered = one card cleaned with the trade's tool** (motion.js regWipe), in the hook card's own
  box; replaces both the two cards and the 3-5x blown-up aligned slice. Deck rinses, windows get one squeegee pull.
- **Sharp photos + registered = a full-screen window where the most dirt came off**, also when the centred slices
  align by themselves.
- **Light match, registered pairs:** read off the brightest quarter of the before (trim, least dirty), median, cap
  +-35 %. Only when the after is the darker one; a brighter after uses the old conservative rule (most of it is the work).
- **Exposure lift for unaligned pairs** (match.level): 98th percentile to 225, at most +35 % light, the same rule for
  each photo on its own, never relative to the other, no colour change. A normal edit, not a flattering one.
- **Unaligned reels: impact, music drop and result line follow the actual cut** (M.syncVo; not before 1.4 s into a
  photo-only reveal, the longest hook line is still finishing).
- **Unaligned with process shots: the after .9 s in**, the section shorter by the time saved (house / roof 1.2, deck .9,
  windows .8, driveway .3 s). VO lines are matched to a section by T.*, never by a literal second.
- Scrim gaps under 1.6 s are bridged, except when both ends sit on cuts >= .8 s apart.
- The parallel run 40's M.leadIn is superseded by M.tightStack + M.syncVo (its tests are in test_reveal_beat).
- **Every run re-reads the handoff doc and the patch list again before building**, not only at the start of the run:
  the 00:39 task writes its patch around 01:25.
- Text above or between cards shrinks to fit (down to 60 %) rather than overlap the picture.
- No ElevenLabs credits spent.

## Run 42 (2026-12-17): photos at a phone's resolution
- **A process photo is a camera move** (ingest.photo_pan): a 9:16 window travels 12 % of the width and pushes in 6 %, with the
  subject in frame throughout. Subject = rare colour x a centre prior (photo_subject). Texture picks gravel and suds.
- **Photo profiles carry `still`**: quietZone uses them as they are, no "action is central" prior.
- **Unaligned landscape pairs**: the shared-structure window only matters while the pair might line up; after that it
  moves half-way to the middle (render.recentre). Tried and dropped: focus.card_framing at 9:16 (loses the stucco
  stain, frames a curtain on the windows job) and "colours that vanished between the visits" as a dirt map (a change of light
  moves grass and brick as much as dirt).
- **Caption on pale ground = a plate** in the chips' shape, not a blurred ellipse (it read as a smudge on clean concrete).

## 2026-12-17 — clips cleaned in place, steadier lock, lighter scrim (run 43)
- **Same-spot landscape clips are registered like photos** (render.register_pair / register_full over `Take`): each clip is
  locked to its own first frame, the first frames are registered as whole pictures, the fit is checked once a second
  through both clips (`holds`: tiles >= .4, nothing moved), then both are baked into one crop. A mix of photo + clip works
  too. A clip that doesn't hold falls back to two cards. < 4K = in-place card, 4K = full screen.
- **The tripod lock follows the surface** (stabilize.track, all before/after video): corners (LK, always against frame 0)
  + RANSAC homography, polished on the whole picture (ECC), and a fit only leads when it explains the frame better than
  standing still. Replaces drift + roll only, kept as `_track_rigid` for surfaces with no corners. Against known camera
  motion (4 s with a step forward): max corner error .9 px of 1080; the rigid lock broke every siding course.
- **In-place card up to 968 x 820** when the cut has >= 717 source px across (1080p clips, photos >= ~1100 px high), cut
  around the dirt. Below that it stays 3:2 or wider: a small sharp card beats a big soft one.
- **Stacked clips stand still too** (lock_wide, crop <= 1.12; a deliberate pan is left alone).
- **Scrim: darkest behind the text, not at the empty edge.** Measured text box per half; top .38 (pale .50) holding to the
  edge with a 600 px falloff, bottom .36 (pale .48) easing to about half. Tried and dropped: a symmetric band that clears completely below the
  text (it showed as a dark stripe across a clean wall).
- **Lined-up pairs get the same exposure lift as unaligned ones** (match.lift_pair), one gain for both visits, from the
  brighter one.
- **Tests run in parallel** (pytest-xdist, `-n 3 --dist loadfile`).
- No ElevenLabs credits spent.
- **An accepted alignment must survive a last look** (align._stands: final tiles >= .22, < 2 % flipped both ways). In-place
  wipes are the only layout where a wrong answer is ugly, so doubt means the zoom-through cut.
- **Matches can prove a spot where edges can't** (align._consensus: >= 45 distinct points within 1.5 px, >= 35 % of all matches,
  >= 5 of 12 cells): tile gate .2 instead of .5. Then the SIFT fit is used as is; polishing on edge maps pulled it up to 3 px off.
- Placeholder footage is cached between tests (CREWREEL_PH_CACHE, tests/conftest.py).
- **Process cards are 5:4** (968 x 774, was 3:2, 646) for every framed shot; backdrop .55 / saturation .9 (was .42 / .7).
- CI runs the web tests on their own after the parallel suite (real-time camera timers).

## Run 44 (2026-12-18, 00:39 task, no push; applied by run 45)
- **Method plate + process rail: one zone per step** (M.plateSteps, Steps.layoutSteps). The single zone was chosen on all
  clips' activity summed; at phone resolution the real roof's step 1 (nozzle low) outvoted step 2 (surface cleaner high) and
  the plate covered the cleaner for ~2 s. Each step now picks from its own clip; an unmeasured clip keeps the previous zone.
- **The column moves on the cut and rises back in** (Steps.enter, .4 s outExpo, rail and plate together). No blink when the
  zone doesn't change. Rejected: sliding the column across the frame (1,000 px of travel over the work).
- **A plate that would cross a cut by < .9 s ends on the cut** (PLATE_TAIL), once it has been up 1.8 s (PLATE_MIN).
- Known miss, not fixed: a person in the shot (windowshd step 2, the worker's head under the plate). photo_subject finds rare
  colours, not people; this OpenCV build ships no Haar cascades, and spectral-residual saliency was no better on the 7 photos.

## Run 45 (2026-12-18, 01:13 task)
- **Nothing gets cleaned through a person.** A registered pair (photos or clips, card or full screen) and every accepted
  plan_alignment must also pass align.arrived: colour edges (Lab a / b) that appear where the before had none, with the colour
  changed under them, on > 1.5 % of the picture (or vanish on > 8 %) = something moved. Colour, not brightness: the sun moving
  between visits throws new shadow edges and a shadow keeps its hue (grey-edge version rejected 7 of 15 dappled-shade tests;
  the colour one 0). Real windows pair .067 -> two cards; real same-spot pairs and test grime on 56 real photos <= .003.
  A grey figure on a grey wall can still slip through (the flip test is the other net). A false "moved" costs two cards, a
  false "same" costs a sliced person: the gate leans to two cards.
- **Clips are checked frame by frame for it too** (render.holds: align.arrived on each colour frame pair, 1 / s): someone
  walking into the after clip half-way through refuses the in-place card.
- **Stacked end card tiles are framed per picture** (render: P.endFx via focus.card_framing at the tile's shape 444 x 560
  and zoom 1.12, like the hook's peek). The join still starts from the after card's own framing and slides to the tile's.
  Tiles keep fy .5 (at x1.12 there is only ~±5 % of vertical room).
- No ElevenLabs credits spent.
- **A lined-up deck card is washed board by board** when seams are found on the registered picture (P.registered.boards,
  motion.js boardLayers: bands between seams under the card's push, 0.6 s each, staggered over the wash, fronts along the
  boards; seams tilt about the card's centre lines). The hook teaser then cleans one band near the dirt's middle. No seams:
  the rinse sheet as before. Windows keep one squeegee pull (pane-by-pane not built).

## 2026-12-19 — stacked when the after's slice is blank (run 46; applied from its patch by run 47)
- **A sharp landscape pair is stacked too when the after's 9:16 slice has nothing to show** (render: `weak` = unaligned
  and no detail point scores 3; `stack_pair(..., weak=True)`). Full bleed held a plain clean surface for the whole reveal
  (stuccohd 12 MP: ~3 s of blank beige wall under "Same day. No damage.", the streaks it removed never on screen with
  it; fencehd: 60 % lawn). Two cards show the dirty and the clean visit at once: that is the proof. Not for aligned or
  registered pairs (they have the in-place reveal), not for portrait uploads (no wide copy: drivehd unchanged).
  The hook stays full bleed (src_px is fine). Crew hint: "The after is mostly plain clean surface... take both from the
  same spot." On the bank: stuccohd, fencehd, deckhd change; roofhd, windowshd, sidinghd, drivehd don't.
- **Its end card keeps the 9:16 proof tiles** (render.window_tile -> P.endFx + P.endTile {zoom, fy}; endcard.js wide
  tiles take them): framed afresh on the wide picture (run 45's per-picture framing) the stucco before tile was plain wall
  (x .34); the 9:16 tile (matched between visits) had the streaks. Same view height: zoom x END_TILE_ASPECT / (9/16).
  Soft stacked pairs (the original case) keep run 45's per-picture framing (the roof chimney fix).
- Tried nothing else on the hook's AFTER peek: on stuccohd it is still a blank beige card (it was before too).

## 2026-12-19 — people in the picture (run 47)
- **A person detector ships with the worker**: NanoDet-Plus m 1.5x 416 (COCO; Apache 2.0; OpenCV Zoo's ONNX, 3.8 MB) vendored
  at assets/models/nanodet_plus_m_416.onnx, run through cv2.dnn by render/people.py (our own pre / post code; the zoo's
  demo code is not used). Person class only, score >= .5 (bank: the washer .67; a shoe .44, a wet leaf .36, hands .25).
  Missing model -> nobody found, everything falls back to the colour cues. Chosen over a face model (YuNet): the crew is
  often seen from below or behind. Fetched once from media.githubusercontent.com (reachable from a nightly run).
- **Method plate / rail** (process photos): half the subject profile's weight goes on people, heads (top 40 % of a box)
  double (ingest.photo_subject, PEOPLE_SHARE .5). Filmed process clips: the same fold on the clip's middle frame.
- **Hook / result line** (calmZone): busy profiles of the before / after get the same fold (render: people.fold).
  windowshd: "Crystal clear." moved off the washer's face to the low zone (over the bucket: a face under text is worse).
- **In-place clean refuses a pair where a person is in one visit and not in the same place in the other**
  (align.people_moved inside align.arrived: box IoU < .3). Someone standing still in both passes. Bank: the real
  same-spot pairs (siding, fence, deck2, sidinghd) unchanged; windows refused (already by colour).
- **The hook's AFTER peek cuts a hole in the scrim** (motion.js peek: an SVG mask the card's shape on #scrim, opacity
  following the card). The scrim is DOM over every footage layer, so the clean after showed at ~55 % (stucco: 116 on an 89
  wall; raw 210). The peek is the promise; it must look as clean as it is. Its shadow stays under the scrim.
- **Blank-after stack: the peek keeps the 9:16 proof framing** (window_tile(..., aspect=PEEK_ASPECT)), like run 46's end tiles.

## 2026-12-20 — hook copy follows the surface (run 48, 00:39 run, no push; applied by run 49)
- **House wash knows what was washed**: `P.surface` (siding default, stucco, brick, fence) from the job form ("What did
  you wash?", web/lib/templates.ts `surfaces`, worker passes it). `M.surface(DEF, SURFACES, name)` swaps the surface's
  hook + method into DEF *before* P is built, so honestVo compares against the surface's own defaults: they are not
  "rewritten" lines and stay voiced. Unknown names (incl. `toString`) leave the template as it was.
- **No new VO take: the stock take is trimmed to what is true** (0 credits). Fence: the hook line plays from "Hadn't been
  washed in years." (`skip: 2`, caption capitalised in audio._skip_words); every non-siding surface: the method line stops
  at "Low-pressure soft wash." (`keep: 3`) — "Safe on siding" is never said over stucco or a fence. A house wall keeps
  "This house hadn't been washed in years." A crew-rewritten line is still muted as before.
- **Copy makes no colour claim the picture may not back**: "Stained stucco?", "Stained brick?", "Grimy fence?" (fencehd
  is grey, not green). Siding keeps "Green siding?" (the template's original, and what the stock take was written for).
- Only house wash has surfaces: the other templates' hooks are surface-neutral already (driveway "8 years of grime",
  roof, deck, windows). Text-only change, so no golden frames move (default params = siding = unchanged).

## 2026-12-20 — run 49 (01:13 run)
- **Close-ups never land on the crew.** focus.detail_points masks people (people.mask, boxes padded 8 %) and drops views
  more than a quarter on them. Gate .35, lower than text's .5, because the costs differ: a false alarm only moves a
  punch-in (the shadow on the curtain, .40, is a fine thing to avoid too); a miss is "UP CLOSE" of legs and a bucket.
- **"Only the crew had detail" is not "blank after".** When the masked search finds nothing but the unmasked one did, the
  after stays full bleed (not the run-46 stacked cards) and the close-ups become the calm wide hold ("The result").
- **windows result line stays over the bucket**: the other zone is his face; text on equipment beats text on a face.
- **The windows before's .40 "silhouette" is his shadow on the curtain**, not him (box drawn, run 49). Tiling the photo
  finds him at .37 — no better than the shadow — so the text gate stays .5.
- **deckhd stays stacked** (NEXT #7 closed): stacked shows the green-streaked rail over the clean one; full bleed showed
  only the after.
- **HEIC is a first-class photo format**: pillow-heif in requirements, registered where originals are opened (ingest,
  labels). The browser can't preview HEIC; the form says "Photo added" instead of a broken icon.
- 48 MP photos need no special path: 94 s / 1.2 GB peak for a driveway reel (12 MP: 64 s).
- Job-name example follows the job ("Fence, 14 Oak Street"); the surface select is styled like the other fields.
- 0 ElevenLabs credits.


## 2026-12-21 — run 50 (00:39 run)
- **HDR -> SDR is our own 3D table, not ffmpeg's tonemap** (color.to_srgb). 203 nits = diffuse white (BT.2408). Identity up to
  linear .6 (code 203), exponential shoulder above: white 238, 400 nits ~ 253. Half per channel (highlights go to white), half
  by the brightest channel (keeps hue). Written to a per-user temp folder once per machine.
- **The table runs last** (color.last): crop, fps, scale, then colour. Every decode of an original goes through it (ingest.decode,
  render.Clip). Add a new decoder of originals only with color.last.
- **Photos are opened only by color.load_photo** (EXIF, ICC or nclx -> sRGB; a broken profile falls back to the bare pixels).
- **A clip is trimmed before anything reads it**, by stream copy at a keyframe: quality, HDR tags, rotation and sound stay the
  phone's, and picture and sound can't drift apart. A later start must beat the clip's own start by 12 % (process) or
  25 % (before / after); ties go to the earliest. `CREWREEL_NO_MOMENT=1` turns it off.
- **A repeated clip is never shown under another step's name.** With one of three process shots the reel shows one step,
  not the same clip labelled "Soft wash", "Rinse" and "Detail".

## 2026-12-21 — run 51 (01:13 run)
- **Nothing dims the after.** Text over the clean surface brings its own plate (captions: captions.js, always >= .35; result line:
  `#big.plated` + M.resultLine). The scrim is for the hook and the process rail only, and SCRIM_FLOOR is 0 (reverses run
  36's .3 "for the app's own UI": Instagram and TikTok draw their own). Check a reveal change by measuring the after against
  its source photo, not by eye on a contact sheet.
- **Stock copy never states a number or time the crew didn't give** ("8 years", "one morning"). "One visit" / "Same day" stay:
  true of nearly every job, and editable. VO lines are written to be true of every surface, so nothing needs trimming.
- **The driveway take is spliced**: .16 s taken out of the comma pause, .4 s added between lines, so split_take (longest pauses)
  finds the lines. Source: ElevenLabs flow La21nhzXwClXuIu704v8, session qa7h0wkx8ognjOrfCzsO.
- **Changing a reel is free, 5 times per reel**, same job id and month; a failed job can always be changed. Not offered: another
  style (its shots differ; make a new reel). The voice still goes quiet on rewritten lines.
- **Job claim = flock on jobs/<id>/.lock** (released by the kernel when a worker dies), not an O_EXCL file. A job left "rendering"
  with nobody holding it is queued again once, then fails as "our side". `version` = finished versions; the reel's URLs carry ?v=.
- **Renders go to jobs/<id>/new/ and replace the reel only when complete** (worker.publish removes outputs the new one lacks).
- **Reel-ready alerts come from the web server** (instrumentation.ts -> lib/ready.ts, every 5 s, .told per finished version), so
  local and GitHub renders both ring. It also deletes upload drafts older than 3 days, as the phone does with its own copies.
- **The words preview is the template itself** (web/app/api/preview serves templates/ to signed-in users; params travel in the #hash and
  only whitelisted text fields are read), never a lookalike in React: one source for type, line breaks and zones. The web box
  therefore needs the repo's templates/ next to web/ (or CREWREEL_TEMPLATES).
- **Job names never leave the app** (public quote page uses the service's name).
- ElevenLabs: 115 credits.

## 2026-12-22 — run 52 (00:39 run)
- **The pay-off is measured, not eyeballed**: render.Payoff compares each sampled frame with the full-frame before / after
  layer's own pixels (cards, wipe halves, blurred end-card backdrops excluded). Thresholds in the test: after keeps >= 90 %
  (10th percentile >= 80 %), <= 20 % under plates, and is shown brighter than a darker before. The hook's before may lose
  ~15-30 % under its scrim: that is the hook's job.
- **Stock VO is written to be true of any job of that type**: no history ("hadn't been washed in years"), no outcome a crew
  can't promise ("No damage"), no extra step ("brightener", "frames and sills", "inside and out"). Trim with `keep` in the
  take's pauses before paying for a take; house wash needed a new one (Blain, eleven_v4, 72 credits).

## 2026-12-22 — run 53 (01:13 run)
- **One long take is cut like an editor would**: empty process slots take further moments of the nearest long process clip
  (render.more_moments + moment.more): >= 8 s apart (closer reads as a jump cut), >= 60 % of the best window's score, in clip
  order, under the clip's own step name (P.moments; Steps merges equal neighbours into one step: one title, one clock).
  Never invents a step: a deck's "Rinse" slot filled from a long washing take still says "Wash". Driveway (one slot) cuts to
  a second moment halfway through its 4 s action. Only for slots the crew left empty; a filled slot is never replaced.
- **Long before + after clips are paired on the same spot** (moment.pair_starts): calm windows within 75 % of each clip's best
  compete; the pair is changed only when it looks clearly more alike (phase correlation, 1.25x + .02). Picked alone, a
  before that pans along the wall compared two different parts of the wall in stacked cards; paired, it cleans in place.
  `CREWREEL_NO_PAIR=1` turns it off for comparisons.
- **Pay-off audit covers cards** (stacked reveals, in-place cards, the hook's peek) and reports each half's share of the
  screen; the end card is left out by META.end (every template now sets it). Bank bar in `realbank.py audit`: after keeps
  >= 90 % (10th pct >= 80 %), <= 20 % under plates, >= 2 s on screen. Not part of the bar: after darker than before (clean
  wood is darker than grey weathered wood, real fencehd) and screen share (stacked cards are 27 % by design: two cards and
  the text between them fill the reels safe area already).
- **Scrim = a soft ellipse around the text** (x 380, the text is left-aligned), not a full-width band; a light band stays at
  the top edge for the status bar. Hook befores keep 76-89 % of their light (were 67-85 %), the ground behind the text stays
  within ~5 luma of before.
- Roof and driveway stock lines checked (NEXT #7a): true of any job of that type, unchanged.
- ElevenLabs: 0 credits this run (run 52's take recovered from its flow at no cost).

## 2026-12-23 — run 54 (00:39 run)
- **The scrim's ellipse is centred on the words it serves** (motion.js scrimAcross: centre = middle of every text rect seen in
  that zone over the reel, clamped 300..780; horizontal radius >= 1000 px and wide enough that both ends + 40 px sit within
  half of it). Stock hooks measure 327-446 (was a fixed 380); a right-set or full-width line now gets its own ground.
- **Lighter scrim on ground that is dark in every clip** (--slt / --slb: 1 at 50 % 85th-pct luma, 0.6 at 25 % and below). The
  zone's brightest clip decides, as for deepening. Honest note: no bank set triggers it (every real set has a clip >= .53 in
  both zones), so it only matters for dusk / shaded / dark-roof footage. Per-shot depth (the hook's before only) was
  considered and not done: the bank's befores are pale where the hook sits, so it would change nothing measured either.
- **The result line's plate opens with its words** (resultLine: clip-path from the left to just past the word coming in,
  + 30 px lead, never closing while up; fade starts with the first word, not 0.1 s before). Before, the plate arrived whole
  and empty for 0.1-0.2 s (real siding at 10.9 s: a blank grey box over the just-cleaned wall). Captions keep their own
  plate (it always arrives with a whole chunk of words).
- resultLine measures #big laid out even when the template hides it until after the call (first seek straight into the
  reveal: a 68 px sliver; the golden roof_12.00 frame caught it, a sequential-seek test didn't).

## 2026-12-23 — run 55 (01:13 run)
- **Run 54's patch applied on main** (3 code commits + docs + its 12 goldens regenerated here; test_scrim + test_golden green).
- **End card and stacked framing know about people** (focus.people_cut, used by card_framing for every end tile, the hook's
  peek via proofAfter, and the stacked wide framings). Cost per view: a head cut by an edge (1 once a quarter of it is in or
  out), a body shown without its head (.8), someone whole in view (.15), out of view 0; score x (1 - .85 cost). Gate .35 (the
  close-up gate: a false alarm only moves a card). Decision: when the crew can't be left out (the real windows washer fills
  the middle of both pictures), show him whole from the head down — a man with a squeegee at the glass reads as a crew at
  work; his legs and bucket under a card edge read as a mistake. Real windows end card + peek: legs/bucket -> head, squeegee.
  No other bank set has a person in its card pictures (card: lines unchanged; the line prints `crew cut` when one does).
- **Further moments of a long take prefer another framing** (moment.ALIKE .45 on 160 px scan frames blurred at sigma 4, so
  spray and running water don't count; phase-correlation likeness). Unlike moments first, alike ones only for slots left
  (a tripod take still cuts to the work further on). Houston take 45 / 64 / 72 -> 45 / 64 / 77 s (64 / 72 looked .63 alike;
  the new three are all < .1). Blur beat edges as the measure: edges called the lift-lowered 52 s "alike" 45 s (.85).
- **The hook's peek is framed on its own shape when someone is in the after** (P.peekFrame: card_framing at the 340 x 480 peek's
  view, the tile's zoom; M.peek prefers it over proofAfter). Only when people are found (the card: line shows `crew cut`),
  so every other reel is byte-identical. windowshd peek: his legs + bucket -> the whole man, head to bucket, at the glass.
- **Feed (4:5) cut keeps heads** (render.feed_shifts / lower / shift_rows; plan.feedShift; FEED_SHIFT in the compositor):
  the band keeps rows 285..1635 of the 9:16 canvas, so a full-bleed picture can be lowered by up to 285 px without anything
  empty entering the band. When a person (text gate .5) has their head above band + 40 px, that picture is lowered just
  enough (capped at 285); aligned / registered pairs move together (one wipe); the busy profiles follow so the text zones
  stay honest. Process shots too (first + middle frame of a clip, the highest head counts; their activity profile + cy and light profile move with
  them). Reel (9:16) output is untouched.
- `realbank.py render --feed [sets]` writes <set>.feed.mp4 + sheet: the feed cut is judged on real footage from now on.

## 2026-12-24 — run 56 (00:39 run; no push: patch, applied by run 57)
- **A logo / title / text card is never a moment** (moment.graphic on the 160 px scan frames, before anything else touches
  them). A card = 45 %+ of the frame flat (5x5 local sd < 1.5) with its top AND bottom thirds flat and 40 %+ of it within 4
  grey levels of one tone; or a lower-third banner: 60 % flat, 55 % one tone, two thirds 80 % flat, on a tone below 248 (a
  blown-out sky is 255). Real bank photos + footage: flat .01-.21; Houston cards .60-.88. Card steps are padded .6 s each
  side (cross-fades) and a window is refused when its card-free span doesn't run TAIL = 2 s past the scored seconds (the
  template reads on). Why it mattered: a calm, still, sharp card is the *perfect* before / after window by the old score (a
  before opening on a logo picked the logo at 1.00; an after ending on the outro picked the outro). When every window touches
  a card, the one showing the fewest card steps is used. Houston: cards 0-21.3 s + 80.4-89.9 s found, none in 30-70 s; its
  3rd moment 77 -> 75 s (77 + 3 s ran into the logo fade).
- **Found, not changed: cv2.phaseCorrelate multiplies its inputs by the Hann window in place.** In scan() every frame after
  the first is centre-weighted twice before work / sharp / luma are read, and more() / pair_starts' likeness reads those
  frames too. All thresholds (GAIN, ALIKE, lit 12..37, PAIR_*) were tuned on that. Passing copies moves the Houston pick
  62 -> 57 s (.89 -> .40) and drops a moment, so it gets its own run with re-tuning (NEXT #3), not a drive-by fix.

## 2026-12-24 — run 57 (01:13 run; push works; run 56's patch applied)
- **moment.scan passes copies to phaseCorrelate** (it windows its inputs in place at 160 px). `work` now measures movement,
  not the vignette mismatch between a frame windowed once and one windowed twice. Re-tuned on true frames: WORK_FLOOR 3 ->
  1.5 grey levels (at 3 the Houston take's spray scored ~0, median .05), AS_GOOD .6 -> .55 (true work is peakier; its third
  framing scores .58 of the best). Judged by eye at full size: Houston moments 45 / 62 / 75 -> 36 / 57 / 66 s — the old 45 s
  showed no spray in any frame, the new 57 s shows the jet in every frame; sidingpan's before alone now starts on the
  after's spot (0 -> 10 s), so pairing has nothing to change and the reel still cleans in place. `luma` is the true level,
  so the `lit` gate (12..37) now means what it says (a pocket / a thumb), not "ordinary shade".
- **One exit language for every piece of reel text: crisp until the last 0.16 s, then out** (M.TEXT_OUT { outDur .16,
  outRise 22, outEase }, M.leave(t, end) = 1 - q²). Hook words + byline + the AFTER peek card rise 22 px as they go, ending
  on the cut; the result line leaves in its plate (no rise: the plate stays put), its plate with it; method plate,
  close-up labels and the AFTER tag use M.leave. Was: .3 s linear fades (hook, result line), .35 s (peek), .4 s inOutSine
  (plate): 4-10 frames each of half-transparent, washed-out text over the picture. Rejected: a hard cut of the text with
  the picture (a 1-frame pop when the cut and the VO don't line up), and keeping fades for the plate (inconsistent).
  Not changed: tags on aligned reels still fade with the wipe divider (that's position, not an exit); the scrim's
  crossfade into the end card (a backdrop transition, not text).
- **Clips from 7.5 s are scanned** (MIN_SCAN; was KEEP + SLACK = 9.5 s). Up to 9.5 s a clip is only cut when a later start
  is clearly better (GAIN as before) and never below KEEP_MIN 6.5 s; otherwise the crew's own file is used uncut. Why:
  the form asks for ~10 s, so 8-9 s clips are common, and one that opened on the phone still swinging up showed the swing.
- NEXT #2(c) checked, not changed: a long take in action1 + a photo in action2 leaves action3 empty on purpose — a fill
  from a non-adjacent clip would put "Soft wash" after "Rinse" (more_moments only fills from a neighbour).

## Run 58 (2026-12-25, 00:39, no push: patch, applied by run 59)
- **Leaving text always rises** (M.show(el, k, dy, out): out = M.leave(t, end); opacity k * out, rise sqrt(1 - out) *
  TEXT_OUT.outRise = q * 22 px, the hook's path). Plates, close-up labels and the ad's beat lines used to sink by their
  entry distance (28 / 16 / 30 px) as they left while the hook rose: two exit directions in one reel. The result line
  still leaves in place (it sits in its plate).
- **Every BEFORE / AFTER chip leaves with M.leave**: the driveway's unaligned chips and the stacked chips on all five
  templates still used `1 - prog(t, end - .3, end)` — 5 washed-out frames over the after.
- **Captions join the family**: in on outExpo over .3 s rising 18 px (was a linear .1 s fade), out crisp until the last
  .16 s and rising (was a linear .15 s fade); the caption ends on a cut that falls after its last word + .16 s and before
  its .35 s tail (Captions.tailEnd). A cut while the voice still speaks is ignored.
- **Entries left as they are, on purpose**: same curve (outExpo) everywhere; the distance scales with the type (92 px hook
  vs 40 px label), which reads as one family on 15 fps strips.

## Run 59 (2026-12-25, 01:13; push works; run 58's patch applied by hand)
- **A weak person find counts for text when it is shaped like someone standing** (people.standing: score >= .5, or
  >= TALL_SCORE .35 and box >= TALL_ASPECT 1.6x taller than wide in pixels). Used by people.rows (hook / result line /
  plate zones) and render.feed_shifts. The real windows before's washer, cut off by the window frame, scores .40-.42 with
  a 2.8x-tall box; every other bank find in .31-.44 (a shrub, a drain pipe, a leaf, a nozzle) is squat or small. Run 57's
  worry (drivehd's shrub at .36) doesn't apply: it is squat, and it doesn't reach .35 in the 9:16 render-space frame.
  Rejected as second opinions: rescoring a padded crop (.45 for him vs .54 for a leaf) and a mirrored pass (.27 vs .32).
  A real leg at the edge of deck's process photo now counts too (true).
- **The hook's AFTER peek takes the corner off the crew** (M.peekX / peekCover / peekBoxes): right by default; left when
  the crew under the right card (heads double) covers > 8 % of it and the left has under half that. Full bleed reads
  P.crewAt.before (render space, + feedShift); the stacked hook reads P.crewAt.beforeWide (boxes on the wide before +
  its aspect) mapped into the before card (cover-fit at wideFx, the card's slow push ignored). Found because fixing the
  hook moved the text off the washer's face and the card landed on it.
- **A lone process photo gets a closer second shot** (ingest.photo_detail, render PHOTO_DETAIL = every template with a
  process section): a DETAIL_SHARE .62 crop (same aspect) around photo_subject's centre, in slot action2 through the
  long-take path (P.moments.action2 = "action1": one step name, two cuts). Only when it is the job's only process shot,
  the crop keeps >= 1700 px of height (no visible upscale) and nobody is in the photo. Measured first: one photo was held
  4 s on driveway and 4.8 s (M.process SOLO) on house wash. P.detail keeps a lone shot's length in M.process (house wash:
  18.3 s either way; without it the section stretched to 6.5 s); two-slot templates (roof / deck / windows) take their own
  two-shot timing, +.4 s. A sharpness guard (Laplacian ratio at render scale) was tried and
  dropped: it ranked the bank's upscaled roof photo sharper than real web-size originals. The bank's *hd sets are
  upscaled, so the detail looks soft there; a real phone photo is ~1:1.
- **windowshd's result line stays on the bucket**: with the safe zones (IG UI at the bottom, his face at the top) no zone
  is free of him; a mid-left zone isn't worth a third layout for one photo.

## Run 60 (2026-12-26, 00:39, no push: patch, applied by run 61)
- **An after OF someone puts both stacked end tiles on him** (focus.subject_person / subject_tiles, render: stacked,
  not `sharp`): a find at the text gate (MIN_SCORE) at least SUBJECT_H .35 of the picture's height is what the photo
  is of. The after tile centres on his box; the before tile shows the same spot through the wide pictures' camera
  offset (ingest._offset on 640-wide greys, score >= .12), else keeps its own framing. Measured first: the low-res
  windows end card was curtain in both tiles (before x .65, after x .57), him at a tile edge; now x .44 / .41, the
  same pane dirty | clean with him whole in both. Only `windows` on the bank has such an after (windowshd is sharp,
  so full bleed); the old rule (whole person costs .15) still decides everywhere else.
- **A weak find that is one colour in shades is a shadow** (people.shadow, inside people.people for scores < MIN_SCORE):
  Lab a-spread < 2.5 and b-spread < 6.5 inside the box. The whole windows before's only find (.40, tall, x .53-.82)
  was his shadow on the curtain, and people.standing (run 59) counted it: "crew on the before card at x .53-.82", so
  the stacked hook's AFTER peek kept off the curtain and onto him. Every real person find on the bank is 3.5+ / 8.3+
  (backlit too). Run 59's test of the standing rule read the whole photo, i.e. the shadow; it now reads the reel's
  9:16 window, where the find is him (.45). A confident find is never dropped on colour.

## Run 61 (2026-12-26, 01:13; push works)
- **The close of a lone process photo carries no text** (M.detailAt / DETAIL_IN [1.0, 1.4]; driveway DET; M.process det();
  M.plateSteps):
  the close (ingest.photo_detail, run 59) is the tool filling the frame, so no plate zone is free on it. driveone: the
  plate sat on the surface cleaner's handle in the wide AND on its rim in the close (the zone was chosen on both shots'
  profiles summed; the close's rim pulled it to the top, where the wide's handle is). Now the zone comes from the wide
  alone, the plate ends on the cut to the close, and the close comes in once the plate has been read (hook + .35 +
  M.readTime of label + method), clamped to 1.0-1.4 s before the section ends (was halfway). driveway's 11-word plate:
  ~2.65 s up, close 1.0 s; a short method line leaves the close 1.4 s. A 1 s insert of a still is a normal editor's
  cut-in; a plate cut off before it is read is not. A wide shorter than 1.8 s keeps the old split. Long-take moments (P.moments without P.detail) keep the halfway cut and the plate across both.
- **Tried and dropped: finding the wand's head** (Hough lines that run in from the border and stop inside, 10-68 degrees,
  for NEXT #4c: the roof photo's pan shows only spray until its last frame and its close is spray only). The nozzle was found
  on the roof / door / fence photos, but so was the siding photo's gutter end, a deck board edge and the windows photo's
  frame; a thin-bar test (both sides alike) lost the real wand (its Hough line sits on one edge of it), and rare colour
  near the head didn't separate them either (gutter end 2.9 vs nozzle 1.4, p90 2.3). Not shipped: a wrong head would
  frame the shot on a gutter. Needs a real cue (a learned tool detector, or the clip's motion when there is a clip).
- **Checked by eye, no change: dark footage and the 4:5 feed cut's scrim** (NEXT #6a/b). A private copy of drivehd at
  gamma 1.9 x .75 (luma ~45): hook and result line read cleanly on run 54's lighter scrim; drivehd / stuccohd feed cuts:
  the hook moves low and reads, the scrim isn't visible as a band. Not worth a measuring harness until a real dark job.
- **render.py writes `<reel>.page.json` beside every reel** (the exact params the page drew with): the text-exit
  probe (tests/test_text_family::test_real_bank_text_leaves_crisply) runs on every bank reel rendered in the checkout.
- **Two exits the placeholder tests never reached, now crisp** (found by that probe): the in-place (registered) stacked
  BEFORE chip faded over .08 of the clean (4 washed frames on sidingpan) -> .025; the process rail (steps.js) sank 20 px
  over a .25 s sine fade at the section's end on every reel with process shots (3-4 washed frames over the reveal) -> it
  leaves with M.leave and rises like every other piece of text.

## Run 62 (2026-12-27, 00:39, no push: patch, applied by run 63)
- **The nozzle on a spray photo is found by its colour code, not its shape** (ingest.photo_tip): quick-connect tips are
  colour-coded by angle (red 0, yellow 15, green 25, white 40, black soap). On a muted photo (pixels with Lab chroma > 38
  under 2 % of it), exactly one blob of 4e-4..6e-3 of the photo with mean chroma >= 48 is the tip; none or several ->
  nothing. Run 61's two shape cues (Hough wand lines, fan apex) failed on gutters, board edges and pale concrete; colour
  has no false find on the bank's process photos (leaves = many blobs, grass / sky / cleaner = too big a share).
- **With a tip, the pan follows the spray** (photo_pan tip=): the window starts with the tip at TIP_IN[0] .42 across it and
  ends at TIP_IN[1] .2, i.e. it travels from the tool toward the fan's open side (side = sign(subject cx - tip x)), with
  the usual push-in. The close (photo_detail) puts the tip at .42 across and within ±.15 of the crop's middle vertically.
- Accepted: the method plate (zone from the rows profile) sits over the wand's barrel on roofone's wide; the tip and fan
  stay clear, and moving the plate down would cover the fan.

## Run 63 (2026-12-27, 01:13; push works; run 62's patch applied)
- **No zoomed view slices a crew member's head** (one rule in three places: motion.js M.headroom for full-bleed layers,
  still.view(heads=) for the 4:3 / 4:5 / poster photos, focus.headroom for the end card's tiles and landing): the top of
  every person found in that picture (render: P.crewAt.before / .after, people.standing at TALL_SCORE, render space) and
  covering >= 30 % of their box's width in the view stays HEADROOM .025 inside the top edge, or the view sits on the
  picture's top. Only moves up; a push pinned on a head keeps the head's top still while it zooms. Used: every template's
  close view, the unaligned zoom-through (P passed to M.zoomThrough), REVEAL_END. Feet may go; heads may not. Found on
  windowshd: his cap is at the after photo's top and the reveal push (x1.07) and close cut it; on a 3:4 crop of the same
  pair the 4:3 photo cut him at the nose.
- **A person box ending above LEGS_Y .6 goes on below it** (focus.people_cut, only the "body without head" term): the
  detector boxes the upper body of a washer on a bosun chair, so his legs and bucket were "out of view, free" and every
  proof tile + the poster of the upright windows pair framed his boot. Halved-face and whole-person terms keep the box.
  Rests on one man; a standing crew member on a driveway has his box end low, so it doesn't apply there.
- **A lone process photo is closed in on only when its subject is concentrated** (ingest.photo_conc >= DETAIL_CONC 1.1:
  share of the rare-colour mass inside the crop / the crop's share of the area). Bank tool photos 1.33 (surface cleaner)
  to 1.93 (spray), the ladder set-up photo .87 (its close was plain siding and a window). Failing it holds the wide: the
  pre-run-59 behaviour, the safe side.
- **Delivered sound meets the standing mix target, measured on the mp4**: the limiter reads true peak (4x oversampled
  windowed sinc, audio._true_peaks) instead of sample peak (windowshd encoded at -1.1 dBTP); AAC at 256k instead of 192k
  (ffmpeg's AAC at 192k overshot sidingone's rinse noise by 2 dB: -2.6 dBTP mix -> -0.6 delivered; 256k -2.4; ~120 KB a
  reel); render.py measures the delivered true peak and re-encodes at 320k, then with the mix turned down by the excess,
  if still over AAC_TP -1.5. Turning down first was tried: AAC is not linear here (-1.2 dB gain -> -3.4 dBTP and -15.4
  LUFS). `realbank.py audit` now also fails a reel off -14 LUFS by > 1 dB or over -1.5 dBTP.
- **The crew in a before / after is looked for twice** (people.tall_look, used for P.crewAt and the 4:5 feed shift): the
  whole 9:16 frame plus its top and bottom squares (1.8x bigger in the detector's 416 px input), merged by NMS, a box cut
  by a square's edge taking the tallest overlapping extent. The upright windows before scored .34-.40 depending on the
  window's x (missed at .45: the AFTER peek sat on his body and the 4:5 hook cut his head off); in squares .43, the
  after .44 -> .76. On the bank's other frames the only new finds are the hand on the wand in the brick spray photo (a
  real arm; process photos don't use it). Not yet for people.rows (text zones) or close-ups: next run, with the full bank.
- **Bank: upright phone photo sets** windowsport / deckport (3:4 crops of the phone sets, each visit on its own spot):
  most crews hold the phone upright, and every *hd set except drivehd was landscape.
- Checked, no change: stacked cards' 27 % screen share (decided in run 53: the safe area is already full); stuccohd /
  deckhd / fencehd / longtake / roofhd / drivehd sheets at phone size.

## Run 64 (2026-12-28)
- **The hook keeps heads too.** M.headroom wraps the hook's before framing on every template (house wash / roof /
  driveway: the `wide` object, which the in-place rinse lane spreads, so before and lane stay registered). Deck / windows
  draw their in-place teaser pass at a fixed fy .5, so there the before only gets headroom when no teaser is drawn
  (TEASE === null) — moving the before alone would misregister the cleaned board / pane.
- **The AFTER peek card keeps heads**: render.py checks the card's framing (peekFrame, else proofAfter) with
  focus.headroom at zoom + PEEK_PUSH (.04, motion.js peek's push over the hook), view 1 / z wide and 9/16 / PEEK_ASPECT / z
  tall (cover-fit of the 9:16 frame in a 340 x 480 card), and writes peekFrame only when it moved (zoom unchanged).

## Run 65 (2026-12-28): a contractor's camera roll as it really arrives
- **Every photo is cut to the picture when it is loaded** (color.load_photo -> screen_box): a screenshot of the photo in
  the phone's gallery (black or white bars, status bar, toolbar) is the photo. Strict: both opposite edges one flat level
  (near-black or near-white), UI rows = >= 80 % at that level (text strokes are thin), picture = longest run of other
  rows, a real bar on both sides (>= 4 %). 0 crops on the bank's 332 other images. Clips: detect_bars also tests the median
  frame as a screen (the UI is static, the picture moves), so a screen recording is cut to its clip.
- **A before / after collage as the job's only picture is split** (render/collage.py): divider = a flat band in the
  middle 30-70 % of a side (a collage app's gutter, preferred) or one line whose MEDIAN step is >= 6x the picture's typical
  line and 2.5x its neighbours (a seam of two butted photos). Left / top = before. Only when the pair is one picture (no
  after, or the same file twice): two ordinary window photos (a full-height frame edge) also "split", so an ordinary pair
  is never touched. The job form and the API accept a lone before photo; if it doesn't split, render.py stops with
  "not a before / after collage" and the worker asks for the after photo. **Three / four panels in a row** (before |
  during | after): first = before, last = after, the middle ones become action1.. when the crew sent no process photo of
  their own (collage.panels: each piece is split again along the same axis). Grids (2 x 2) are not handled.
- **A burned-in label takes its banner with it** (labels.banner): the bold flat shape the letters sit on (a red / green
  corner triangle, a black bar), found as the text box's own background colour connected to it, extends the crop; such a
  crop may take up to 26 % of a side (BANNER_LOSS; plain labels keep 22 %), else the letters alone are cut as before.
- **Partial black bars are shaved on process photos only** (ingest.notch: flat, std <= 3.5, < 26, >= 6 % of the edge,
  same place line to line, 0.5-3 % deep, + 0.5 %). Pairs keep their pixels until it is judged against registration.
- **WhatsApp-sized 16:9 photos (1600 x 900) stay on the framed-card path** (h < 960 = FRAME_MAX_PX): a 2.1x upscale to
  fill the screen is softer than the card. Checked, unchanged. A 4:3 WhatsApp photo (1600 x 1200) fills the screen.
- **Underexposed after: unchanged.** The +35 % lift cap stays (an honest edit, run 40); a very dark after undersells the
  job, and the fix is the crew's hint, not a stronger edit.
- **Bank**: drive / stucco are cut at their measured dividers (477 / 484 px); the middle cut left a strip of the after
  in the before. `scripts/roll.py make && roll.py render` is the camera-roll sweep (roll_* + collage_* sets).

## Run 66 (2026-12-29; 00:39 run, applied by run 67)
- **A dark after gets a crew hint, not a stronger edit** (match.dim_after, render.py right after the exposure / match
  step, warning code `dark_after`, ranked second on the job page after `not_lined_up`). Judged on the frames the reel
  actually uses, after every lift (level / lift_pair / match): an exposure slip darkens every tone by one ratio, so the
  after's median, 75th and 98th percentile must all be <= .80 of the before's, with highlights < 200 and 25+ levels
  under. One measure alone flags honest pairs: whole-frame luma calls fencehd dark (median 68 vs 149, lawn), highlights
  alone call sidingpo (178 vs 204, same mid-tones) and door (196 vs 225) dark. Closest honest sets in render space:
  sidingpan / sidingvid .86 / .84 / .83, roll_screenrec .90 / .85 / .84; roll_dark .74 / .77 / .74.
  `realbank.py audit` / `roll.py audit` FAIL if it fires on any set but roll_dark, or misses roll_dark.

## Run 67 (2026-12-29): a 2 x 2 collage is four photos, not two
- **Found**: a 2 x 2 grid (two before / afters of one job in one picture, a collage app's default "4 photos") went
  through collage.panels as two halves; each half was two photos stacked with the gutter between them, so the reel's
  "before" was two pictures. Now collage.grid() runs first: a grid = the first divider, and both halves cut the other
  way at the same line (within 3 %). That cross line is looked for in a strip of +-25 % around where the whole picture
  (or either half) shows it (`_cut_near`), so a window frame or a roofline elsewhere in a cell can't win.
- **Which cells pair up**, in order: (1) BEFORE / AFTER burned on the cells (labels.find per cell; all four must say,
  rows or columns); (2) `likeness` (mean of two blurred-edge correlations at the best shift <= 8 %: edge strength, and
  signed x / y edges) summed per pairing, when one pairing wins by >= .25 (GRID_SURE); (3) else the single most alike
  pair when it beats the other pairing's best by >= .05 (GRID_ONE); (4) else the stacked convention, top = before
  (6 of the bank's 9 real collages are stacked). Inside a pair, left / top = before.
- **The reel uses ONE pair: the one that lines up best** (likeness), because that is the one that can be cleaned in
  place. The other pair is not used (no multi-pair reel; a second after is not a process photo). The render log says
  which cells were used and how the pairing was decided.
- **Measured** on 11 real bank jobs, each cut into two spots (left / right 45 %), both layouts, with a gutter: every
  likeness-decided pairing right; the misses are a stucco wall and a picket fence (every spot looks like every other),
  which fall to the convention, and their labels fix them when the crew's app burned BEFORE / AFTER on. Strength-only
  likeness was confidently wrong on the fence (pickets repeat); signed-only on a driveway (dark joints turn light).
- **Limits, left**: a butted 2 x 2 (no gutter) whose two spots meet with a weak seam isn't seen as a grid (5 of the 11
  jobs in the columns layout) and goes through as a two-panel collage of two wide halves; labels on a white surface
  (white text, thin black stroke) aren't read by labels.find. Grids other than 2 x 2 (2 x 3) are not handled.
- 0 credits.
- **A before / after VIDEO as the only upload is cut into its two clips** (collage.split_video; run 67): CapCut /
  InShot exports and reels saved off the crew's page put both clips in one frame (stacked 9:16 or side by side). The
  divider is read on the per-pixel median of 7 frames (the gutter stays, what moves blurs out), two panels only; each
  half is cut out of the whole clip with ffmpeg (x264 crf 14, 10-bit kept, colour tags copied, sound copied to both).
  Same gate as photos: only when the job has no after (or the same file twice). A lone video that doesn't split fails
  as before ("missing footage: after"). Risk accepted as for photos: a lone clip with a hard straight line across its
  middle in every frame (a test pattern did) is cut in two.
- **A gutter's soft residue is shaved off each half** (collage._trim, every split): flat lines on a half's inner edge,
  up to 4 % + the one soft line after them. A scaled / chroma-subsampled gutter was read as a bare seam at one edge and
  the other half kept a 12 px white strip.

- **Dark-after gate is a ramp, .90 / .83 / .80** (median / 75th / 98th of the before's; run 68, was .80 for all three).
  An exposure slip darkens every tone by one ratio, but level()'s gamma lifts mid-tones more than highlights, so the
  measured after is a ramp. Render-space levels of all 56 bank / roll / collage sets: honest sets with highlights
  <= .80 have 75th >= 1.04 (roof / roofhd / roofone / roll_small / collage_grid_labels); honest siding clips
  .86 / .84 / .82-.84 are the closest and fail on two measures. Risk accepted: an honest after .02 darker in the
  75th and highlights than sidingpan would get a hint (a hint, never a refused reel).
- **roll.darker keeps burned labels white** (run 68): a label is stamped after the shot, so the test of a dim after
  must carry white letters. Pad an eighth of the text height, not more (gutter next to the letters).

## Run 69 (2026-12-30): camera roll, round 3
- **labels.find reads a third, paper-white copy (V > 240, S < 35) only when the usual two found no label.** White
  stroked letters on clean concrete / pale siding: at > 205 the surface's bright grain joins the letters. Measured: 4 of 40
  bank labels missed at 1080-4000 px, now 0; 117 bank photos give the same hits as before. Cost: one more OCR pass
  (~1 s) on photos without a label.
- **Instagram's carousel counter ("1/2") is a mark**: digit / digit, conf >= 40 (it reads at 45), only in the top-right
  corner (x >= .75, bottom <= .15 of the height), grown over its dark pill. Cropped like a label.
- **Burned labels are cropped off before / after CLIPS too** (labels.clean_sources reads the clip's median still,
  collage.video_still, 7 frames; the clip is re-encoded at crf 14, sound and colour tags kept). Only before / after, not
  process clips. Report boxes are in the source's own px. A kept label on a clip can't be window-cleared (no photo to
  load): the crew hint fires instead.
- **A butted 2 x 2 (no gutter) is a grid when both halves show the same line at their middle** (collage._shared_cut:
  within 2 % of the middle, rel >= 1.8 over the nearby lines' 95th percentile, seam >= 3x the half's typical line;
  _butted when there is no divider at all: both middle lines, rel >= 1.8). Measured: bank butted grids rel 2.0-57; real
  2-panel collages <= 1.0 and plain photos <= 1.36. Known miss: roof / roofhd columns at 1080 px q70 (rel 1.5).
- **Diagonal collages: only a slanted GUTTER counts** (collage.slanted, flat line + edges >= 5x typical, ends >= 10 %
  apart, in the middle 60 %). A butted diagonal seam can't be told from a photo's own edges (2.6-11.8 vs up to 6.3). The
  photos are the biggest full-height (full-width) rectangles either side, 2 % clear of the line. A slanted gutter beats a
  bare straight seam (a wall corner in one of its photos). Gutters under ~.5 % of the width are not seen.
- **roll sweep sets added**: roll_burnedwa, roll_igpost, collage_grid_butted, collage_vidlabels, collage_diagonal;
  `audit` fails if a burned-label roll set keeps a label (realbank.LABELLED).
- **WhatsApp 16:9 at phone size (old NEXT #2g) is already covered** by roll_whatsapp (sidinghd is 16:9, sent at 1600 px).
- **Heads on windowsport / windowshd after tiles** (old NEXT #3c): the washer's cap touches the photo's own top edge
  (person box y .001); no crop can give him headroom. Closed as source-limited.

## Run 70 (2026-12-31; 00:39 run, NO PUSH: patch saved to the Project, applied by run 71): heads, round 3
- **In-place hook teaser keeps heads (old NEXT #3a)**: deck / windows with an aligned pair drew the hook's before at fy .5
  so the teaser (the after over it, same crop) would line up. Now the crop goes through M.headroom for the before and
  then the after (headroom only moves up, so the chain keeps both heads), and the teaser takes that fy: deck's
  bandY(c, z, f) is the compositor's crop formula (was .5 + (c - .5) z, true only at f .5); windows' panePass already took
  fx / fy. Vertical deck boards: the band is in x, so it keeps f .5.
- **Stacked peek on the wide after (P.peekWide)** runs through focus.headroom at +PEEK_PUSH (render.peek_wide_headroom).
- **Stacked cards keep heads**: M.wideHead (motion.js) frames every stacked card on P.crewAt.beforeWide / afterWide (now
  for every unregistered stacked reel; `heads` = finds >= CARD_HEAD_SCORE .25). CARD_HEADROOM .06 (full bleed keeps .025):
  a weak find's box starts ~.02 under the hair.
- Not fixed: windows' AFTER card cuts his cap: his head is at the photo's top (box y .005), source-limited.

## Run 71 (2026-12-31, 01:13 run, push works): pixels that hold detail
- **ingest.real_share(photo)**: the share of a photo's long side that holds real detail. Shrink to a smaller long side,
  blow back up, mean squared loss; compared with the loss of a 160 px shrink (REAL_BASE) it is content-normalised.
  Steps .75 / .56 / .42 / .32 / .24 / .18 / .13 of the long side; the smallest step still losing < REAL_TAU .05 of the
  160 px loss is the share. Why it works where run 60's Laplacian ratio failed: it asks "is there anything at this
  scale" relative to the photo's own content, not "how sharp in absolute terms". Bank: every *hd photo .13-.32 (= its web
  source's size: roofhd .18 x 4032 = 726 vs 851), web originals .75-1.0, separation 2x+ either side of .05; synthetic 1/f
  photo 1.0, its JPEG q80 1.0, a 6x upscale .17, a sigma-5 blur <= .32. 0.2 s on 12 MP. Photos only (clips untouched).
- **meta real_px = src_px x real_share** for every photo path (full bleed, framed card, process photo). **render.px(r) =
  min(src_px, real_px)** decides: stacked cards (stack_pair, STACK_PX .8), the stacked hook (STACK_HOOK_PX), close-ups
  held wide (< .55). Thresholds unchanged: they were proxies for "soft on screen", now measured honestly.
- **Consequence for the bank**: the *hd sets are 4-8x cubic upscales (realbank.phone), so they now take the low-res
  paths their originals take (stacked, no close-ups, no photo close). That is what their pixels deserve; it also means
  NO bank set exercises a truly sharp 12 MP photo any more. Unit fixtures (test_real_px natural(), photo_pan's grain)
  cover the sharp side; a native >= 3000 px CC job photo is NEXT. photo_detail(real=False) lets tests judge the subject
  gate on bank photos.
- **photo_detail needs DETAIL_MIN_H real px** (closes NEXT #4d "a sharpness guard that works").
- **Crew hint soft_photo** ("This photo is soft (out of focus, zoomed in, or a resized copy)..."), only when src_px
  passes (one hint per cause); the stacked hint names softness instead of resolution when that was the cause.
- **Stacked full bleed for soft pairs** was judged on roofhd: the 9:16 slice at ~4x upscale showed a grey blur of
  shingles; stacked cards show the streaked roof above the clean one. Risk for real phones: a 12 MP landscape photo
  needs share < .51 to stack; iPhone output is sharpened, expected 1.0 / .75 (unverified on a real file: NEXT #1).
- **Openverse throttles bursts** (15 anonymous searches -> 12 h block, run 71). Searches: one query per run, never in a
  loop; no API registration (an account = Aron).
- Registered card head rule (old NEXT #3d): the card shows the whole picture, only the 1.12 push crops ~5 % at the top,
  and boardLayers assumes a centred zoom. Not worth a second crop formula; closed.

## Run 72 (2027-01-01, 00:39, no push)
- **Clips get real_px too** (ingest.clip_share): real_share read on 3 full-size frames (.2 / .5 / .8 of the used part,
  after the bar crop and the colour chain), the SHARPEST counts: one whip-blurred frame must not make an honest clip
  soft (test). Bank: sidingvid4k .18 (a ~700 px photo filmed at 3840), sidingvid1080 .32-.42, sidingvid 720p .56,
  Houston 640 1.0. Synthetic 1080p / 4K x264 at crf 18-28: 1.0. Cost: 3 single-frame decodes per clip (~1-2 s at 4K).
- sidingvid4k before: registered full bleed of a 9:16 slice at ~5x real blow-up + 4 s of "Up close" punch-ins of mush
  (20 s reel). After: registered card cleaned in place, stacked, close-ups held wide, 17 s. Same rule as roofhd (run 71).
- Crew hint soft_clip ("This clip is soft ...") instead of the photo wording; dropped like soft_photo when stacked.
- detail_scale (portrait clip re-decoded sharper for close-ups) uses px(): an upscaled 4K clip has nothing to gain.
- Openverse: still throttled at 00:50 from the fetch's own requests (133 s, then 186 s after one retry): NEXT #2
  skipped this run. Run fetch AFTER the one search, not before.

## Run 73 (2027-01-01, 01:13 run, push works): the crew's own path, walked with a fake camera
- **End-to-end walkthroughs are part of self-review now**: `next start` + Playwright on an iPhone 13 page, Chromium's
  fake capture device fed a y4m of a bank photo (`--use-file-for-fake-video-capture`), the worker run once on the job.
  It found three things no renderer test could: photo uploads got clip advice, a lined-up Film-button after next to a
  camera-roll before photo came out "not lined up", and a crew that used the guide was told to use the guide. A
  persistent profile (launchPersistentContext) replays the three visits of a real job (kept clips came back each time).
  Standing test: tests/test_film_flow.py (web build needed).
- **Photo hints speak of photos** (worker.photo_words, by footage kind; same codes so the job page groups them as
  before). Wording decided: a small photo -> "send the original from the phone's photos, not one forwarded through a
  chat app" (WhatsApp shrinks to 1600 px, the commonest cause).
- **ingest.footprint_window**: one landscape picture + one portrait (9:16) view -> the landscape window goes where the
  portrait view was taken (orientation agreement over shift x scale SCALES, >= 85 % of the view inside the picture,
  FOOT_MIN .2; same-spot synthetic .96, a step closer .82, another wall of the SAME siding .62 (the guide can't tell
  those apart either; align judges afterwards), another kind of wall -.4). Runs only when pair_window returns None
  (pair_window needs both landscape). A 3:4 portrait PHOTO is still "landscape" to _still (> 9:16) and goes through
  pair_window as before. CREWREEL_NO_FOOTPRINT=1 turns it off.
- **The guide's state travels with the take** in its file name (`after-<ms>.guide-back.mp4`, lib/lineup guideName /
  guideOf): the File is what lib/keep.ts stores between visits, so no second store to keep in sync. job.filmed = {slot:
  code}; the API keeps only known codes for slots that were sent. The renderer doesn't read it (yet): only the crew
  hint does (worker.guided_words). The change-a-shot page sends it too (a re-shot take brings its own; a replaced / removed one drops it).
- **Not changed: the align gate's 10 % scale cap** for clips. A guided after filmed ~14 % closer (the guide said "Step
  back a little", pressed anyway) is refused (sc .86, shift .135). Loosening the one gate that keeps a split reveal from
  slicing two different views is not worth it for a crew that ignored the tip; the hint now tells them exactly that.
- Openverse search was still throttled at 01:20 (429, ~13 h left): NEXT #2 skipped again. Don't send the "one query"
  until the block has lapsed (check the `detail` of one 429 response: it says when).

## Run 74 (2027-01-02, 00:39, no push): six-photo grids
- **collage.multi() runs before grid()** for (cols, rows) 2 x 3, 3 x 2, 2 x 4, 4 x 2. grid() kept reading these as a
  2 x 2 (a 2 x 3's middle vertical gutter, and a line near each half's middle, are real gutters), so a crew's six-photo post made a
  reel whose before was two photos and a gutter. Probe: 18 / 18 grids from six bank jobs read wrong before, right after.
- **Every line must show** where equal cells put it (+- GRID_AGREE 3 %): divider() on a strip +- MULTI_REACH 10 %
  around it, at full size up to 1600 px (a tall thin strip shrunk to 480 px turned a 10 px gutter into a seam), else a
  butted seam (MULTI_SEAM 1.5 over the picture's typical line, GRID_REL over its neighbours). One gutter kind throughout
  (the picture's main divider says which). A seam found at a gutter's edge is widened into the gutter (_band_of: a deck's
  flat shadow beside the gutter made divider() see one long flat run, too wide to be a band). A finer grid (2C / 2R
  strips all showing) is refused, not read as ours.
- **Pairing by shape, not likeness**: two columns = every row is a pair (left = before), two rows = every column (top =
  before) — both the same pairing whichever way a crew thinks of it. Burned labels turn a pair round when every pair
  says. The pair that lines up best is the reel's (as 2 x 2).
- **Tried and dropped: inferring a butted line nobody can see** (two neighbouring spots of one drive meet with no edge;
  the 3 x 2 of drivehd / windowshd / stuccohd). It read the bank's butted 2 x 2 windows grid as 4 x 2 (a window frame at a quarter of the
  picture is a full-length seam). A butted grid is read only when every line shows; else grid() as before (wrong, but
  no worse than yesterday). Bank (1400 px): 9 / 12 butted read (the three 3 x 2 above missed), 12 / 12 with a gutter.
- Openverse (429: ~20 h left at 00:42 UTC 2027-01-02, longer than run 73 measured — each blocked query may extend
  it) and the Wikimedia Commons API (429 from this sandbox) both refused: NEXT #2 needs Aron's free Openverse API
  client (NEEDS_ARON #7) or a real photo from him. Don't query either before 2027-01-03.

## Run 75 (2027-01-02, 01:13 run, push works): the guided camera, measured on real photos
- **The guide is judged on real photos now, not only synthetic walls**: a sweep of 14 bank befores x 55 live views
  (shift 0-8 px of the 54 x 96 grid, zoom .9-1.1, exact answers known) and 4 real same-spot pairs (the after lined up by
  align.register_wide, plus sensor noise). Scripts were throwaway; the rules they set are in tests/test_lineup.py.
- **Coarse search anchored at "no shift"** (lineup.coarse: every 3rd offset from 0 out to both ends, on 3 x 3-blurred
  edges), then the full score (fine + blurred edges, averaged) on the 3 x 3 around the 4 best coarse peaks. The old grid
  (every 2nd from -11 / -13) held odd offsets only: a crew standing where the before was taken was told "Aim a little
  left" / "Step a little closer" on siding, roof and door. Wrong hints 68 / 770 -> 4 / 770 (all "closer" at 3 % too far:
  harmless); real pairs 32 / 220 -> 11 / 220 (same kind). Blurred edges also stop a wall of lap siding (edges that match
  again one board on) from pulling the answer a board away.
- **grey() draws at 4x and block-averages** (OVER 4): a one-step drawImage of a video frame 20x smaller samples it; an
  aligned siding view scored .49 that way vs .93 averaged. Chromium filters images well (measured) but a browser's video
  path and Safari are unknown: the block average is the same everywhere.
- **Zoom tolerance checked (NEXT #3d)**: the guide calls "ok" only within about +-3-4 % of scale on every bank photo; the
  renderer's 10 % scale cap can never refuse a take the guide called lined up. Nothing to change.
- **Light, live**: once lined up, match.dim_after's rule (median / p75 / p98 <= .90 / .83 / .80 of the before's,
  highlights < 200 and 25 under) runs on the same frames: amber tip "Lined up — but darker than the before". The take
  still records "ok" (it is lined up). No honest bank after fires; 27 / 29 at 60 % exposure do.
- **Roll**: the turn is read from edge-direction histograms (blurred edges, strongest 30 %), three turns up to it are
  tried at the zoom the flat search liked (the histogram peak overshoots on staircased low-res edges) and one is
  kept only if the view lines up clearly better (+.03). From 3 degrees on a clear match (score >= .3: unrelated board walls peak at .27) the tip says "Tilt the
  phone's top a little left / right" (codes tiltleft / tiltright; worker GUIDE_SAID). Bank: 2 / 80 wrong at +-1.5-6
  degrees (drive: gravel has no direction). The renderer straightens up to 8 degrees, but pays with a zoom.
- **Cost**: far zooms (.86 / 1.15) are searched only past a near one (.93 / 1.07) that beat "no step": ~15 ms a read on
  real frames in node (was ~27 before this run), 3 reads a second on the phone's main thread.
- **One cue for the angle**: while a tilt tip shows, the gravity level line is hidden (the before may have been crooked;
  matching it is what lines the reveal up).
- **Kept: the "find" threshold .18.** Unrelated bank pairs reach .27 (25 / 250 get a step / aim tip), but a same-image
  driveway view already drops to .44 and a real dirty -> clean driveway is unmeasured; raising it could hide a real match.
- Run 74's patch applied by hand (git am needs the file; the Projects read returns text: written out and `git apply`d).
