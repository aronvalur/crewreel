# Next (ranked)
0. **Judge every visual change on the bank sets** (since run 71 the `*hd` sets are SEEN as the 4-8x upscales they are:
   stacked / no close-ups; since run 72 sidingvid4k too) (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan windows driveone sidingone windowsport deckport sidingvid4k`), then
   `realbank.py audit` (exit 1 = an after below the bar, the delivered sound off -14 LUFS / over -1.5 dBTP, a dark-after
   or label fault, or roll_guided 'not lined up') and `pytest tests/test_text_family.py -k real_bank`. **For anything that
   touches loading, ingest, labels or the pair: also the camera-roll sweep** (`roll.py make`, `roll.py render`, `roll.py
   audit`; 32 sets incl. roll_guided since run 73 and collage_grid6_* since run 74). **For anything in web/ or worker/: the fake-camera walkthrough**
   (run 73; DECISIONS "Run 73"): `npx next start -p 3100` with CREWREEL_DATA in the scratchpad, Playwright iPhone 13,
   `--use-fake-device-for-media-stream --use-file-for-fake-video-capture=<y4m of a bank photo>`, a persistent profile for
   a job filmed over several visits, then `worker.py --once` and look at the job page + the reel. Fresh container: `pip
   install --break-system-packages -r requirements.txt pytest-xdist`, `cd web && npm ci && npx next build`, then
   `realbank.py fetch` (~4 min) — but send NEXT #2's one search BEFORE the fetch. **For anything in web/lib/lineup.ts: the
   guide probes on real photos** (run 75, DECISIONS "Run 75"): live = a bank before's 9:16 window moved by known shift /
   zoom / roll (54 x 96, area-averaged), and real registered pairs (align.register_wide's crops + noise); count wrong
   tips (baseline: 4 / 770 views, 11 / 220 real pairs, 1 / 80 rolled, 25 / 250 unrelated pairs not "find"), and time a
   read (~15 ms in node).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine) **or a single
   before / after collage**; render them with the job's template into footage_cc/real/ (gitignored, never published).
   Judge the `real` numbers (a real phone photo should measure real_share 1.0 / .75; a real clip 1.0 — CLIP_SOFT .32),
   `collage:` / `labels`, `registered:`, in-place clean at phone size, light match, `card:`, crew in the after, the hook,
   the AFTER peek, the method plate.
2. **A truly sharp 12 MP bank set**: nothing on the bank exercises close-ups from a phone-res photo or the photo close.
   Blocked: Openverse anonymous search 429 (run 74: ~20 h left at 00:42 UTC 2027-01-02; blocked queries may extend it)
   and the Wikimedia Commons API 429 from the sandbox. **Don't query either before 2027-01-03**; then ONE Openverse
   query per run, before `realbank.py fetch`, only once a 429's `detail` says it lapsed (or with Aron's client,
   NEEDS_ARON #7): `?q=pressure+washing&size=large&license=by,by-sa,cc0&page_size=50`; keep max(width, height) >= 3000 and
   real_share >= .75; a before + after of the same job, or one sharp process photo.
3. **The guided camera, round 3** (run 75 measured it on real photos and fixed aim / light / roll): (a) a real phone:
   real hand, auto-exposure drifting between before and after, HEVC / Safari's video drawImage path (grey() now
   block-averages at 4x; Safari unmeasured) — needs a device, so judge the first real filmed job closely; (b) the level
   line (gravity) and the tilt tip (vs the before) can disagree when the before was crooked: say which to follow;
   (c) the BEFORE has no ghost: a framing guide per job type (whole wall, end of the drive) — only if a real job shows a
   badly framed before; (d) done run 75: roll is tried at the zoom the flat search liked (rolled + stepped 0 / 40 wrong);
   left: the real sidingpo after photo (9.5 % closer, sheared: a homography apart) reads "Aim a little left" level; (e) 25 / 250 unrelated bank pairs get a
   step / aim tip instead of "Find the spot" (score .18-.27): a crew at the wrong wall is sent about; peakiness
   separates them on the bank (best minus the median coarse score: unrelated <= .12 at score >= .18, same-photo views >= .38)
   but no real dirty -> clean driveway pair to check a low-contrast true match against; (f) done run 75:
   guide-'ok' views (+-2 % shift, +-3 % zoom, 2.5 degrees) register 54 / 54 on three real same-spot pairs, and the zoom
   tolerance (+-3-4 %) sits well inside the renderer's 10 % cap: no need to make the renderer trust job.filmed.
4. **Camera roll, round 4**: (a) dark-after hint: the honest siding clips sit .02 from the gate; judge on a real dim
   after; (b) thin (< .5 % width) and butted diagonal gutters; (c) butted grid seams at rel 1.5 (JPEG ringing);
   (d) done run 74 for photos (collage.multi: 2 x 3 / 3 x 2 / 2 x 4 / 4 x 2); left: a butted 3 x 2 of look-alike spots
   (3 / 12 bank grids fall back to grid()'s wrong 2 x 2: could refuse a 2 x 2 whose cells are 2:1), 2 x 3 with labels only
   on some cells, a 3 x 3, a video's 3-panel strip, a diagonal VIDEO; (e) ingest.notch on before / afters; (f) TikTok / Reels
   clips with a moving username watermark; (g) a slider screenshot: a 'same picture, two halves' reel; (h) **which pair
   of a grid**: the best-lined-up pair wins, and on the windowshd 3 x 2 probe that was a curtain seen through glass —
   nothing visibly cleaned (run 75 frames). Among pairs that line up about as well, prefer visible change + detail; judge
   only on a real multi-photo post (the probe cells are slices of one photo).
   (i) **the camera-roll landscape pair's screen share**: a registered low-res landscape pair (sidingpo, roll_small /
   dark / png / sideways) plays as one 16:9 card on blur, 24-29 % of the screen for most of the reel, while the same two
   photos with the after filmed on the guide make a full-bleed in-place reveal (run 75 walkthrough). Crews' first reels
   will mostly come from the camera roll: try stacked before / after cards after the in-place wipe (63 % of the screen),
   judged at phone size against today's render; goldens change.
5. **Heads, round 4**: (a) LEGS_Y .6 rests on one man (windowsport); (b) people.tall_look for rows / mask on the whole
   bank; (c) CARD_HEAD_SCORE .25 rests on one backlit washer: probe roll sets for false finds near a photo's top;
   (e) the end card's proof tiles from a wide picture without endTile: check they need none.
6. **real_share, round 2** (run 71 photos; run 72 clips: ingest.clip_share): (a) judge clip_share on a REAL phone clip
   (1080p with noise reduction, 4K HEVC, HDR); (b) a soft BEFORE with a sharp after: check px() of both reads right;
   (c) phone portrait photo with heavy noise reduction; (d) process photo close: judge on #2's sharp set; (e) process
   CLIPS: real_px is in their meta but no punch-in reads it — check whether any should.
7. **Nozzle, round 2**: (a) white (40°) / black (soap) tips; (b) a vivid leaf near a wand taken for a tip; (c) a second
   real spray photo for the bank, ideally red / yellow tip.
8. **Moment picks on more real takes** (tuned on the Houston take only): a CC-licensed long phone take as a bank set;
   (b) three cuts of one take read as progress; (d) plateSteps zone per moment; (e) a real iPhone HDR clip; (f) a burned-in
   corner watermark on a clip.
9. **People, round 6**: (a) feed shift reads a before / after's first frame only; (c) a person in a registered pair:
   peek / hook / wipe; (d) a hard grey shadow on a sunlit driveway; (e) subject_tiles on a real customer photo.
10. **Sound**: (a) Aron hasn't listened yet (NEEDS_ARON #4); (b) the encode fallback (320k, then turn down) never fired.
11. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6).
12. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
13. Later: the job form's preview could use `<reel>.page.json` zones; a rewritten line silences the voice (waits for an API
   key); landing /start reel showcase (waits for a real reel with the customer's OK); in-place card pane by pane for
   windows; one registration path for all; bank: same-spot pairs, a dirty -> clean windows pair, a moving driveway clip with
   sound, Ultra HDR JPEG fixtures; style cards, OG image, email alerts once a Resend domain exists, Stripe.
   Full suite: ~18 min with `-n 2 --dist loadfile` (web built); don't edit code while it runs.
