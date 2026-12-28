# Next (ranked)
0. **Judge every visual change on the phone-resolution sets** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan windows driveone sidingone windowsport deckport`), then `realbank.py audit` (exit 1
   = an after below the bar, or the delivered sound off -14 LUFS / over -1.5 dBTP) and `pytest tests/test_text_family.py -k
   real_bank` (probes every rendered reel's text exits on its real params). **For anything that touches loading, ingest,
   labels or the pair: also the camera-roll sweep** (`roll.py make`, `roll.py render`, `roll.py audit`: WhatsApp, gallery
   screenshots dark / light, screen recording, mixed orientation, tiny, PNG, EXIF-sideways, underexposed, burned text,
   Instagram square, and collages as the only picture). Compare hook frames at full size, not only on contact sheets. Before
   building a "fix", check the log. Fresh container: `pip install --break-system-packages -r requirements.txt pytest-xdist`,
   then `realbank.py fetch` (~4 min; drive / stucco now cut at their measured dividers).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine) **or a single
   before / after collage** (since run 65 a collage alone makes a reel); render them with the job's template into
   footage_cc/real/ (gitignored, never published). Judge: `collage:` / `labels` lines, `registered:` line, in-place clean at
   phone size, light match, `card:` line, `crew in the after`, where the hook, the AFTER peek and the method plate sit.
2. **Camera roll, round 2** (run 65 shipped screen_box / screen recordings / collage split / label banners): (a) a dark
   after undersells the job (roll_dark: after luma 105 vs before 146; the +35 % lift cap stays): at least a crew hint
   ("the after looks darker than the before: retake it dry, in the same light") from the worker, like the not-lined-up
   hint. NOT on whole-frame luma: fencehd's honest after reads 115 vs 151 (more lawn in its framing); compare the surface
   itself (the registered / matched region, or the card's subject) or don't warn;
   (b) 2 x 2 grids and diagonal-split collages (collage.panels handles 2-4 panels in a row only); judge a real before |
   during | after strip; (c) the collage split for a pair of CLIPS stitched side by side (a CapCut before / after video);
   (d) ingest.notch shaves a partial flat black bar on PROCESS photos only (run 65); on before / afters it would also
   trim windowshd's before top (101 px) and the siding after's bottom (52 px): judge on the whole bank incl. registration
   before turning it on for pairs; photo_detail's close still reads the untrimmed photo; (e) a Facebook post screenshot works (run 65, roll_fbpost: the photo is the longest run);
   an Instagram post screenshot (square photo, carousel dots) and a post photo narrower than the screen are untested; (f) a WhatsApp 16:9 photo (1600 x 900) takes the framed card path: decided, but check a
   real one at phone size.
3. **Heads, round 3** (run 63: M.headroom / still.view(heads) / focus.headroom / people_cut legs; run 64: the hook's
   before push on every template + the AFTER peek card): (a) deck / windows hooks with an in-place teaser still push at
   fy .5: pass the headroom'd fy into teaser() / panePass; the stacked hook's peek (P.peekWide) has no head rule; (b)
   LEGS_Y .6 + "a box as long again below" rests on one man (windowsport); (c) the end tile of windowsport still trims his
   cap; (d) people.tall_look for people.rows and people.mask, judged on the whole bank.
4. **Process photo close, round 4** (run 63: a set-up photo with no tool is held, photo_conc < DETAIL_CONC 1.1): (a) the
   gate rests on 8 distinct photos; (b) judge on a real 12 MP photo; (c) roofone's crop is 1667 px (held), deckone has a
   leg in it (held); (d) a sharpness guard that works.
5. **Nozzle, round 2** (run 62: ingest.photo_tip): (a) white (40°) / black (soap) tips are not found; (b) one vivid leaf near
   a wand would be taken for a tip; (c) a second real spray photo for the bank (CC-licensed), ideally red / yellow tip.
6. **Moment picks on more real takes** (run 57 tuned on the Houston take only): any CC-licensed long phone take as a bank
   set; (b) three cuts of one take read as progress; (d) plateSteps zone per moment when the wand crosses the frame; (e) a
   real iPhone HDR clip; (f) a burned-in corner watermark on a clip (labels.py reads photos only).
7. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall). `ALIGN_DEBUG=1`.
8. **People, round 6** (run 60): (a) feed shift reads a before / after's first frame only; (c) a person in a registered
   (in-place) pair: peek / hook / wipe; (d) a hard grey shadow on a sunlit driveway; (e) subject_tiles on a real customer
   photo with a crew member filling it.
9. **Sound**: (a) Aron hasn't listened yet (NEEDS_ARON #4); (b) the encode fallback (320k, then turn down) never fired.
10. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (~3 min).
11. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
12. Later: the job form's preview could use `<reel>.page.json` zones; a rewritten line silences the voice (waits for an API
   key); landing /start reel showcase (waits for a real reel with the customer's OK); in-place card pane by pane for
   windows; one registration path for all; bank: same-spot pairs, a dirty -> clean windows pair, a moving driveway clip with
   sound, Ultra HDR JPEG fixtures; style cards, OG image, email alerts once a Resend domain exists, Stripe.
   Full suite: ~15 min with `-n 2 --dist loadfile` (web built: `cd web && npm ci && npx next build`, ~3 min); don't edit
   code while it runs.
