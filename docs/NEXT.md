# Next (ranked)
0. **Judge every visual change on the bank sets** (since run 71 the `*hd` sets are SEEN as the 4-8x upscales they are:
   stacked / no close-ups; since run 72 sidingvid4k too) (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan windows driveone sidingone windowsport deckport sidingvid4k`), then
   `realbank.py audit` (exit 1 = an after below the bar, the delivered sound off -14 LUFS / over -1.5 dBTP, a dark-after
   or label fault, or roll_guided 'not lined up') and `pytest tests/test_text_family.py -k real_bank`. **For anything that
   touches loading, ingest, labels or the pair: also the camera-roll sweep** (`roll.py make`, `roll.py render`, `roll.py
   audit`; 28 sets incl. roll_guided since run 73). **For anything in web/ or worker/: the fake-camera walkthrough**
   (run 73; DECISIONS "Run 73"): `npx next start -p 3100` with CREWREEL_DATA in the scratchpad, Playwright iPhone 13,
   `--use-fake-device-for-media-stream --use-file-for-fake-video-capture=<y4m of a bank photo>`, a persistent profile for
   a job filmed over several visits, then `worker.py --once` and look at the job page + the reel. Fresh container: `pip
   install --break-system-packages -r requirements.txt pytest-xdist`, `cd web && npm ci && npx next build`, then
   `realbank.py fetch` (~4 min) — but send NEXT #2's one search BEFORE the fetch.
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine) **or a single
   before / after collage**; render them with the job's template into footage_cc/real/ (gitignored, never published).
   Judge the `real` numbers (a real phone photo should measure real_share 1.0 / .75; a real clip 1.0 — CLIP_SOFT .32),
   `collage:` / `labels`, `registered:`, in-place clean at phone size, light match, `card:`, crew in the after, the hook,
   the AFTER peek, the method plate.
2. **A truly sharp 12 MP bank set**: nothing on the bank exercises close-ups from a phone-res photo or the photo close.
   ONE Openverse query per run, sent before `realbank.py fetch`, and only once the last 429's `detail` says the block has
   lapsed (run 73: still blocked at 01:20 UTC 2027-01-01, ~13 h left), e.g. `?q=pressure+washing&size=large&license=
   by,by-sa,cc0&page_size=50`; keep max(width, height) >= 3000 and real_share >= .75; a before + after of the same job, or
   one sharp process photo. Wikimedia Commons' one big pressure-washing photo is industrial (pressure vessels): no use.
3. **The guided camera, round 2** (run 73 walked it with a fake camera): (a) job.filmed is read only by the crew hint:
   the renderer could trust a guided 'ok' after (e.g. let align try harder / a homography first) — only with a real
   handheld pair to judge; (b) the change-a-shot page (jobs/[id]/edit) doesn't send `filmed`; (c) handheld drift measured run 73
   (±2.5 % sway: 23 / 24 reads "Lined up"; ±5.5 %: left / right as it swings); a before + after both filmed with
   that drift (brighter after) align ok .94, stabilise locks both (zoom 1.06); (d) the guide's zoom tolerance (.95-1.05) vs the renderer's 10 % scale cap: a take the guide calls 'ok' should never
   be refused for scale; measure the guide's real zoom error on a y4m stepped 3 / 6 / 9 % closer; (e) the Film button
   on the BEFORE has no ghost: a level / framing guide per job type (whole wall, end of the drive) is the next lever.
4. **Camera roll, round 4**: (a) dark-after hint: the honest siding clips sit .02 from the gate; judge on a real dim
   after; (b) thin (< .5 % width) and butted diagonal gutters; (c) butted grid seams at rel 1.5 (JPEG ringing);
   (d) 2 x 3 grids, a video's 3-panel strip, a diagonal VIDEO; (e) ingest.notch on before / afters; (f) TikTok / Reels
   clips with a moving username watermark; (g) a slider screenshot: a 'same picture, two halves' reel.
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
