# Next (ranked)
0. **Judge every visual change on the bank sets** (since run 71 the `*hd` sets are SEEN as the 4-8x
   upscales they are: they take the low-res paths, stacked / no close-ups; none is a true 12 MP photo any more) (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan windows driveone sidingone windowsport deckport`), then `realbank.py audit` (exit 1
   = an after below the bar, or the delivered sound off -14 LUFS / over -1.5 dBTP) and `pytest tests/test_text_family.py -k
   real_bank` (probes every rendered reel's text exits on its real params). **For anything that touches loading, ingest,
   labels or the pair: also the camera-roll sweep** (`roll.py make`, `roll.py render`, `roll.py audit`: WhatsApp, gallery
   screenshots dark / light, screen recording, mixed orientation, tiny, PNG, EXIF-sideways, underexposed, burned text,
   Instagram square, collages as the only picture, 2 x 2 grids (also butted), before / after videos (also labelled),
   diagonal collages, Instagram / Facebook post screenshots, WhatsApp-size burned labels). Compare hook frames at full size, not only on contact sheets. Before
   building a "fix", check the log. Fresh container: `pip install --break-system-packages -r requirements.txt pytest-xdist`,
   then `realbank.py fetch` (~4 min; drive / stucco now cut at their measured dividers).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine) **or a single
   before / after collage** (since run 65 a collage alone makes a reel); render them with the job's template into
   footage_cc/real/ (gitignored, never published). Judge also the new `real` numbers in the `stacked:` line / `close-ups:` line (a real phone photo should measure
   real_share 1.0 / .75; if it stacks or holds wide, REAL_TAU is wrong). Judge: `collage:` / `labels` lines, `registered:` line, in-place clean at
   phone size, light match, `card:` line, `crew in the after`, where the hook, the AFTER peek and the method plate sit.
2. **A truly sharp 12 MP bank set** (run 71): the hd sets are upscales, so nothing on the bank exercises close-ups from a
   phone-res photo or the photo close. ONE Openverse query per run (anonymous throttle: run 71's burst of 15 cost a 12 h
   block), e.g. `?q=pressure+washing&page=N`, keep results with max(width, height) >= 3000 and real_share >= .75, CC BY /
   BY-SA / CC0; a before + after of the same job, or one sharp process photo. Then make it a set in realbank.fetch.
3. **Camera roll, round 4** (run 65: screenshots / screen recordings / 2-4 panel collages / label banners; run 67: 2 x 2
   grids, before / after VIDEOS; run 68: dark-after ramp gate; run 69: white labels on light surfaces, Instagram carousel
   counter, labels on clips, butted grids, diagonal collages): (a) dark-after hint: the honest siding clips sit .02 from
   the gate on two measures; a dark after whose sky / white trim stays bright still escapes; judge on a real dim after;
   (b) thin diagonal gutters (< .5 % of the width, 6 px at 1600) and butted diagonals are not seen; (c) butted grid
   cross seams at rel 1.5 (roof columns at 1080 q70) are missed: a rel that ignores JPEG ringing next to the line;
   (d) 2 x 3 grids, a video's 3-panel strip, a diagonal VIDEO; (e) ingest.notch on before / afters, judged on the whole
   bank incl. registration; (f) TikTok / Reels-saved clips with a moving username watermark (labels read stills only);
   (g) a slider screenshot (before | after with a round handle) splits fine, but its halves are two halves of one scene:
   a 'same picture, two halves' reel (one wide wipe) would be truer.
4. **Heads, round 4** (run 63: M.headroom / still.view(heads) / focus.headroom / people_cut legs; run 64: hook push + AFTER
   peek; run 70: in-place teaser crop, P.peekWide, every stacked card via M.wideHead + crewAt.*Wide heads >= .25):
   (a) LEGS_Y .6 + "a box as long again below" rests on one man (windowsport); (b) people.tall_look for people.rows and
   people.mask, judged on the whole bank; (c) CARD_HEAD_SCORE .25 rests on one backlit washer: probe the roll sets and a
   crowd-free bank sweep for false finds near a photo's top; (d) the registered (in-place) card (regWipe box) has no head
   rule — closed run 71 (5 % push only); (e) the end card's proof tiles from a wide picture without endTile (endcard.js) show full height: check they
   need none.
5. **real_share, round 2** (run 71): (a) clips (a 720p export re-saved at 4K, digital zoom on video) still count
   pixels: measure a few frames of each clip the same way; (b) a soft BEFORE with a sharp after: only px() of both
   decides stacking, check it reads right; (c) phone portrait photo with heavy noise reduction: judge on a real one.
   (d) process photo close (was #4): its subject gate rests on 8 distinct photos; the bank's photos are now all held
   for softness, so judge it on #2's sharp set (#4d sharpness guard: done run 71).
6. **Nozzle, round 2** (run 62: ingest.photo_tip): (a) white (40°) / black (soap) tips are not found; (b) one vivid leaf near
   a wand would be taken for a tip; (c) a second real spray photo for the bank (CC-licensed), ideally red / yellow tip.
7. **Moment picks on more real takes** (run 57 tuned on the Houston take only): any CC-licensed long phone take as a bank
   set; (b) three cuts of one take read as progress; (d) plateSteps zone per moment when the wand crosses the frame; (e) a
   real iPhone HDR clip; (f) a burned-in corner watermark on a clip (labels.py reads photos only).
8. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall). `ALIGN_DEBUG=1`.
9. **People, round 6** (run 60): (a) feed shift reads a before / after's first frame only; (c) a person in a registered
   (in-place) pair: peek / hook / wipe; (d) a hard grey shadow on a sunlit driveway; (e) subject_tiles on a real customer
   photo with a crew member filling it.
10. **Sound**: (a) Aron hasn't listened yet (NEEDS_ARON #4); (b) the encode fallback (320k, then turn down) never fired.
11. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (~3 min).
12. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
13. Later: the job form's preview could use `<reel>.page.json` zones; a rewritten line silences the voice (waits for an API
   key); landing /start reel showcase (waits for a real reel with the customer's OK); in-place card pane by pane for
   windows; one registration path for all; bank: same-spot pairs, a dirty -> clean windows pair, a moving driveway clip with
   sound, Ultra HDR JPEG fixtures; style cards, OG image, email alerts once a Resend domain exists, Stripe.
   Full suite: ~15 min with `-n 2 --dist loadfile` (web built: `cd web && npm ci && npx next build`, ~3 min); don't edit
   code while it runs.
