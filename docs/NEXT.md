# Next (ranked)
0. **Judge every visual change on the phone-resolution sets** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan`), then `realbank.py audit` (exit 1 = an after below the bar). Compare hook frames
   side by side at full size, not only on contact sheets. Before building a "fix", check the log: sidinghd is *registered*
   (run 55 nearly built tile levelling for a chevron that is the wall's own perspective).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine); render them with
   the job's template into footage_cc/real/ (gitignored, never published). Judge: `registered:` line, in-place clean at phone
   size, light match, `moment` / `moments` lines on long clips, `card:` line (`crew cut` when a person is in a card).
2. **Long takes, round 3** (run 55: further moments prefer another framing, ALIKE .45 on blurred frames): (a) a take that
   starts or ends on a title card / logo (the Houston take: 0-20 s and 88 s are graphics) — the scan should never offer a
   moment of a graphic: detect flat-colour + text frames; (b) the order of three cuts of one take is clip order: check it reads
   as progress on a real take where the crew moves along the wall; (c) a process slot filled with a photo while another slot
   has a long clip; (d) plateSteps zone per moment on a take where the wand crosses the frame; (e) a real iPhone HDR clip.
3. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall): parallax, rolling
   shutter, motion blur, someone walking through. `ALIGN_DEBUG=1` prints `holds` and `align final`.
4. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (~3 min).
5. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
6. **People, round 4** (run 55: card framing keeps the crew whole or out; peek framed on its own shape; feed cut lowers
   the before / after and process shots to keep heads): (a) the hook's before on windowshd: its person scores .40 (< .5
   gate) so isn't lowered — the .35 gate would also fire on drivehd's before (.36: a box shrub, checked run 55), so it stays .5 unless the detector gets a second opinion;
   (b) feed shift reads a process clip's first + middle frame, the before / after's first frame only (aligned clips would
   need the warp for a middle frame); (c) stacked cards are
   covered by card_framing but no bank set has a person in a stacked pair: add one (a landscape crop of a windowshd frame);
   (d) windowshd result line on the bucket stays (DECISIONS run 49).
7. **Text motion, round 2**: (a) checked run 55 at 10 fps on longtake: the method plate arrives with its words (OK); (b) the
   hook's exit is a plain 0.3 s fade (2 ghost frames): try leaving with the cut; (c) scrim on the 4:5 feed cut: `realbank.py render --feed`
   exists since run 55 (stuccohd / drivehd / windowshd looked right; not measured); (d) dark footage for run 54's lighter scrim (a shaded drive or dark roof set).
8. **The words**: (a) the preview frames the photo at its centre, the renderer at the work; (b) a rewritten line silences the
   voice: waits for an API key. Listen once to the house-wash take ("Look what one wash does.") inside a reel.
9. In-place card, windows pane by pane (panes.grid on the registered picture). No real registered windows pair exists.
10. Aligned upright clips still use plan_alignment; one registration path for all would drop ~200 lines.
11. Real-footage bank: same-spot pairs above all, a dirty -> clean windows pair, a moving driveway clip with sound, more
   photos with crews in them. WhatsApp-recompressed photos (1600 px) and Ultra HDR JPEG: one fixture each. Later: style
   cards, landing showcase + OG image, email alerts once a Resend domain exists, music by ear, Stripe.
12. Full suite: ~15-20 min with `-n 2 --dist loadfile` (slower with renders alongside); don't edit code while it runs.
