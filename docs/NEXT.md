# Next (ranked)
0. **Judge every visual change on the phone-resolution sets** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan`, plus `windows`: the low-res stacked pair with a person in it), then
   `realbank.py audit` (exit 1 = an after below the bar). Compare hook frames side by side at full size, not only on
   contact sheets; look at exits at 15 fps. Before building a "fix", check the log. Fresh container: `pip install
   --break-system-packages -r requirements.txt pytest-xdist`, then `realbank.py fetch` (~4 min).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine); render them with
   the job's template into footage_cc/real/ (gitignored, never published). Judge: `registered:` line, in-place clean at phone
   size, light match, `moment` / `moments` / `detail` lines, `card:` line (`crew cut` when a person is in a card), where the
   hook and the AFTER peek sit relative to any person (run 59's people.standing rests on one real photo).
2. **Moment picks on more real takes** (run 57 re-tuned on the Houston take only): any CC-licensed long phone take of a crew
   washing as a new bank set; check picks by eye at full size before trusting the numbers. Also (b) three cuts of one take
   read as progress; (d) plateSteps zone per moment when the wand crosses the frame; (e) a real iPhone HDR clip; (f) a
   burned-in corner watermark under the method plate.
3. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall): parallax, rolling
   shutter, motion blur, someone walking through. `ALIGN_DEBUG=1` prints `holds` and `align final`.
4. **Process photo detail shot, round 2** (run 59, every template): (a) judge it on a real 12 MP photo (the bank's are
   upscaled, so the crop looks soft there); (b) bank sets driveone / sidingone / roofone / deckone (one process photo
   each, built by fetch): roofone's crop is 1667 px (< 1700, held) and deckone has a leg in it (held); (c) when the detail crop would cut through the tool
   (a long wand), widen it rather than cut; (d) a sharpness guard that works (the Laplacian ratio didn't).
5. **People, round 5**: (a) stacked `windows` end tiles show more curtain than washer (before x .65 / after x .57): frame
   the tiles on him when he fills a pane; (b) feed shift reads a before / after's first frame only; (c) windowshd result line
   on the bucket stays (no free zone; DECISIONS run 59); (d) a person in a registered (in-place) pair: peek / hook / wipe.
6. **Text motion, round 4** (run 58): (a) the 4:5 feed cut's scrim, not measured (its exits are: crisp, run 59 test); (b) dark footage for
   run 54's lighter scrim (a shaded drive or dark roof set); (c) run test_text_family's probe on every bank set's real params.
7. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (~3 min).
8. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
9. **The words**: (a) the job form's preview sets the words over the photo at its centre with the default text zones; the
   reel moves the hook off the work and the crew (P.busy) — the preview can say where it will go once a render exists;
   (b) a rewritten line silences the voice: waits for an API key.
10. In-place card, windows pane by pane (no real registered windows pair exists). Aligned upright clips still use
   plan_alignment; one registration path for all would drop ~200 lines.
11. Real-footage bank: same-spot pairs above all, a dirty -> clean windows pair, a moving driveway clip with sound, more
   photos with crews in them (only windows has one), an 8-9 s phone clip that opens on the phone coming up. WhatsApp
   (1600 px) and Ultra HDR JPEG: one fixture each. Later: style cards, landing showcase + OG image, email alerts once a
   Resend domain exists, music by ear, Stripe.
12. Full suite: ~18 min with `-n 2 --dist loadfile` (slower with renders alongside); don't edit code while it runs.
