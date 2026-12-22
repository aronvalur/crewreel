# Next (ranked)
0. **Judge every visual change on the phone-resolution sets** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan`), then `realbank.py audit` (exit 1 = an after below the bar). Compare hook frames
   side by side at full size, not only on contact sheets (run 53: the stucco hook was mud grey on every sheet).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine); render them with
   the job's template into footage_cc/real/ (gitignored, never published). Judge: `registered:` line, in-place clean at phone
   size, light match, `moment` / `moments` lines on long clips, `ALIGN_DEBUG=1` for align.arrived / people_moved.
2. **Long takes, round 2** (run 53 shipped more_moments + pair_starts, tested on the Houston take and re-filmed photos only):
   (a) moments that look alike (longtake's 62 s and 70 s: lift parked, the wall a little cleaner): tried a "visible change"
   measure in run 53 (aligned frame difference) — running water swamps it (62.0 vs 62.5 s differs more than 62 vs 70), so
   it needs a structure-only measure (heavy blur, edges) before it can gate anything; (b) a process slot the
   crew filled with a *photo* while another slot has a long clip: still one shot each (fine) — check the order reads; (c) the
   plate's zone per moment (plateSteps) uses the first moment's zone for the merged step: check on a real take where the
   wand moves across the frame; (d) a real iPhone HDR clip through color.py (KNEE by eye).
3. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall): parallax, rolling
   shutter, motion blur, someone walking through. `ALIGN_DEBUG=1` prints `holds` and `align final`.
4. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (~3 min).
5. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
6. **Scrim, round 2** (run 53: ellipse at x 380): (a) a text block that isn't left-aligned (a caption centred by capSpot) sits
   at the ellipse's right edge: centre the ellipse on the measured text box (motion.js could record x0/x1 like y); (b) 4:5
   feed: check the ellipse on the feed cut of every bank set (looked right on 4 stills, not measured); (c) hook befores still
   keep 76-89 %: the ground behind the text could be measured per frame and the depth set to the contrast the text needs.
7. **People, round 3**: end card tiles and stacked framing (focus.card_framing) don't know about people (a tile halving a
   face). windowshd result line on the bucket stays (DECISIONS run 49). Don't lower the text gate for his shadow.
8. **The words**: (a) the preview frames the photo at its centre, the renderer at the work; (b) a rewritten line silences the
   voice: waits for an API key. Listen once to the new house-wash take ("Look what one wash does.") inside a reel.
9. In-place card, windows pane by pane (panes.grid on the registered picture). No real registered windows pair exists.
10. Aligned upright clips still use plan_alignment; one registration path for all would drop ~200 lines. Needs the 4K
   close-up reader on baked clips.
11. Real-footage bank: same-spot pairs above all, a dirty -> clean windows pair, a moving driveway clip with sound, more
   photos with crews in them. WhatsApp-recompressed photos (1600 px) and Ultra HDR JPEG: one fixture each. Later: style
   cards, landing showcase + OG image, email alerts once a Resend domain exists, music by ear, Stripe.
12. Full suite: ~14 min with `-n 2 --dist loadfile`; don't edit code while it runs (docs are fine).
