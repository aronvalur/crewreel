# Next (ranked)
0. **Judge every visual change on the phone-resolution sets too** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd`): that is what a crew uploads. The web-size sets only exercise cards and stacks.
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos; render them with the job's
   template into footage_cc/real/ (gitignored, never published). First thing to judge: does a real same-spot pair
   register (`registered:` line), does the in-place clean read at phone size, is the light match right. Only one real
   same-spot pair has been through it (siding).
2. Real handheld test of run 43's clip registration as soon as any exists (one before + after clip of the same wall, filmed
   sideways or upright): parallax, rolling shutter, motion blur, someone walking through. Only simulated hand motion so far.
   `ALIGN_DEBUG=1` prints `holds` (fit once a second) and `align final`.
3. Ads A/B/C with the first real reel: all three speak. Render all three, look at every frame at phone size, listen
   once; Aron reviews and runs them (NEEDS_ARON #6). B's capture needs `next build`.
4. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the
   run-34 proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
5. Process shots are now the weakest part of most reels: below 960 px high they play as a 968 x 646 card on a ~65 % dark
   screen (the in-place card may be 820 high), and the method plate + rail + top scrim sit on the work. Ideas: a taller card when
   the source has the pixels (4:3 loses nothing), the plate only over step 1, zone per step.
6. Aligned upright clips still use plan_alignment (similarity / mild homography about the centre); landscape and photos use the
   stricter whole-picture registration. One path for all would drop ~200 lines. Needs the 4K close-up reader on baked clips.
7. In-place card: deck could wipe board by board and windows pane by pane when seams / panes are found on the
   registered picture (boards.seams / panes.grid on the wide copies); today deck rinses, windows get one pull.
8. Photo-only end card share (~28 %). Scrim floor 0.3 by eye on a real phone under IG's own bottom UI.
9. Real-footage bank: wanted same-spot pairs above all (Openverse searched in run 40: nothing new under CC BY /
   BY-SA), a dirty -> clean windows pair, a moving driveway clip with sound. Later: style cards with thumbnails,
   landing showcase + OG image, email alerts once a Resend domain exists, music by ear, Stripe.
10. Full suite: ~10-13 min with `-n 3 --dist loadfile`; the five end-to-end renders are most of it.
11. Stacked end card: its side-by-side tiles are slices, so the real roof shows as much chimney as roof. Ideas: keep the
   two landscape cards with the CTA block under them (card_framing on the wide originals was tried and failed).
