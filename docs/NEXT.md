# Next (ranked)
0. **Judge every visual change on the phone-resolution sets too** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd`): that is what a crew uploads. The web-size sets only exercise cards and stacks.
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos; render them with the job's
   template into footage_cc/real/ (gitignored, never published). First thing to judge: does a real same-spot pair
   register (`registered:` line), does the in-place clean read at phone size, is the light match right, and (run 45) does
   align.arrived let it through (`ALIGN_DEBUG=1` prints `arrived` / `left`). Only one real same-spot pair has been through it.
2. Real handheld test of clip registration as soon as any exists (one before + after clip of the same wall, filmed
   sideways or upright): parallax, rolling shutter, motion blur, someone walking through (now checked frame by frame by
   holds() + align.arrived, on synthetic clips only). `ALIGN_DEBUG=1` prints `holds` and `align final`.
3. Ads A/B/C with the first real reel: all three speak. Render all three, look at every frame at phone size, listen
   once; Aron reviews and runs them (NEEDS_ARON #6). B's capture needs `next build`.
4. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the
   run-34 proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
5. **People under the plate** (windowshd step 2: the worker's head). Since run 44 the plate takes a zone per step, but
   photo_subject only finds rare colours. Ideas: skin-tone / dark-blob cue in photo_subject, or a person detector that
   ships with the worker (this OpenCV build has no Haar cascades; saliency and the built-in HOG people detector tried, no
   better; YuNet's face model lives on GitHub's opencv_zoo, not reachable from a nightly run — vendor it if a run can). If both zones are busy: end the
   plate on the cut (M.plateSteps already can).
6. **Unaligned result hold on a weak after** (stuccohd: 3 s of blank beige wall; fencehd: 60 % lawn under the result line).
   Tried in run 45: card_framing at the hold's zoom (framed lower than the detail points; reverted). Left: a tighter hold
   (x1.3-1.6) on hi-res weak afters so the job can be centred, or cutting the hold short into the end card.
7. In-place card, windows pane by pane (panes.grid on the registered picture; deck went board by board in run 45). Judge
   the deck version on the first real same-spot deck pair: band count (boards.seams target 8 merges boards in pairs),
   a sheen leading each board like the full-screen deck. No real registered windows pair exists.
8. Aligned upright clips still use plan_alignment (similarity / mild homography about the centre); landscape and photos use the
   stricter whole-picture registration. One path for all would drop ~200 lines. Needs the 4K close-up reader on baked clips.
9. align.arrived misses a grey figure on a grey wall (colour only; the flip test is the other net). If a real pair shows it:
   add a texture cue restricted to compact blobs (shadows are large and soft-edged, people are compact).
10. Photo-only end card share (~28 %). Scrim floor 0.3 by eye on a real phone under IG's own bottom UI.
11. Real-footage bank: wanted same-spot pairs above all (Openverse searched in run 40: nothing new under CC BY /
   BY-SA), a dirty -> clean windows pair, a moving driveway clip with sound. Later: style cards with thumbnails,
   landing showcase + OG image, email alerts once a Resend domain exists, music by ear, Stripe.
12. Full suite: ~11 min with `-n 2 --dist loadfile`; the five end-to-end renders are most of it.
