# Next (ranked)
0. **Judge every visual change on the phone-resolution sets** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan`), then `realbank.py audit` (exit 1 = an after below the bar). Compare hook frames
   side by side at full size, not only on contact sheets; look at exits at 15 fps (run 57 found 4-10 ghost frames per text
   exit that no sheet showed). Before building a "fix", check the log. Fresh container: `pip install
   --break-system-packages -r requirements.txt pytest-xdist` (pillow-heif + xdist were missing in run 57).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine); render them with
   the job's template into footage_cc/real/ (gitignored, never published). Judge: `registered:` line, in-place clean at phone
   size, light match, `moment` / `moments` lines on long clips, `card:` line (`crew cut` when a person is in a card).
2. **Moment picks on more real takes** (run 57 fixed the in-place window and re-tuned WORK_FLOOR 1.5 / AS_GOOD .55 on the
   Houston take only): any CC-licensed long phone take of a crew washing (a driveway with a surface cleaner, a roof) as a new
   bank set; check its picks by eye at full size (spray visible in the window?) before trusting the numbers. Also (b) three
   cuts of one take read as progress where the crew moves along the wall; (d) plateSteps zone per moment when the wand
   crosses the frame; (e) a real iPhone HDR clip; (f) a burned-in corner watermark under the method plate.
3. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall): parallax, rolling
   shutter, motion blur, someone walking through. `ALIGN_DEBUG=1` prints `holds` and `align final`.
4. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (~3 min). (ad-reel-sells uses M.TEXT_OUT / M.leave since run 57.)
5. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
6. **People, round 4**: (a) the hook's before on windowshd: its person scores .40 (< .5 gate) so isn't lowered — the .35
   gate would also fire on drivehd's before (.36: a box shrub), so it stays .5 unless the detector gets a second opinion;
   (b) feed shift reads a process clip's first + middle frame, the before / after's first frame only; (c) no bank set has a
   person in a stacked pair: add one (a landscape crop of a windowshd frame); (d) windowshd result line on the bucket stays.
7. **Text motion, round 3** (run 57: one exit language, M.TEXT_OUT / M.leave): (a) entries still differ (hook words rise
   46 px with blur, plate rises 28 px, labels 16 px): check they read as one family at 15 fps; (b) exits through `show()`
   drop by dy as they fade (plate, labels) while the hook rises: make plates rise too if it reads better; (c) scrim on the
   4:5 feed cut, not measured; (d) dark footage for run 54's lighter scrim (a shaded drive or dark roof set); (e) captions
   (Captions.seek) weren't in the ghost audit: default params show none — audit them with a VO timing.
8. **The words**: (a) the preview frames the photo at its centre, the renderer at the work; (b) a rewritten line silences the
   voice: waits for an API key. Listen once to the house-wash take ("Look what one wash does.") inside a reel.
9. In-place card, windows pane by pane (panes.grid on the registered picture). No real registered windows pair exists.
10. Aligned upright clips still use plan_alignment; one registration path for all would drop ~200 lines.
11. Real-footage bank: same-spot pairs above all, a dirty -> clean windows pair, a moving driveway clip with sound, more
   photos with crews in them, an 8-9 s phone clip that opens on the phone coming up (run 57's MIN_SCAN is tested on
   synthetic clips only). WhatsApp-recompressed photos (1600 px) and Ultra HDR JPEG: one fixture each. Later: style cards,
   landing showcase + OG image, email alerts once a Resend domain exists, music by ear, Stripe.
12. Full suite: ~17 min with `-n 2 --dist loadfile` (slower with renders alongside); don't edit code while it runs.
