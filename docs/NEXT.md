# Next (ranked)
0. **Judge every visual change on the phone-resolution sets too** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd`): that is what a crew uploads. The web-size sets only exercise cards and stacks.
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos; render them with the job's
   template into footage_cc/real/ (gitignored, never published). First thing to judge: does a real same-spot pair
   register (`registered:` line), does the in-place clean read at phone size, is the light match right, do align.arrived
   and people_moved let it through (`ALIGN_DEBUG=1` prints `arrived` / `left` / `people`). Only one real same-spot pair
   has been through it. Also the first real check of render/people.py on crews other than one window washer.
2. Real handheld test of clip registration as soon as any exists (one before + after clip of the same wall, filmed
   sideways or upright): parallax, rolling shutter, motion blur, someone walking through (holds() + align.arrived +
   people_moved, on synthetic clips only). `ALIGN_DEBUG=1` prints `holds` and `align final`.
3. Ads A/B/C with the first real reel: all three speak. Render all three, look at every frame at phone size, listen
   once; Aron reviews and runs them (NEEDS_ARON #6). B's capture needs `next build`.
4. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the
   run-34 proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
5. **People, round 2** (run 47 shipped the detector): (a) a backlit silhouette scores ~.40 (windowshd before) and the hook
   sits partly over him; try the detector on the hook's 9:16 frame at two scales / a contrast-stretched copy before
   lowering the .5 gate (a wet leaf scored .36); (b) when both text zones hold a person or the work (windowshd result
   line over the bucket), a third, mid zone or a smaller line; (c) the end card tiles and the stacked cards' framing
   (focus.card_framing) don't know about people yet — a tile that halves a face is as bad as text on it.
6. **Hook copy follows the template, not the job** (run 46's #13): fencehd opens "Green siding? One visit." over a fence.
   A surface word from the job form (fence / wall / siding) in the default hook, or a neutral default; the stock VO says
   the default line, so a changed line is muted (M.honestVo) — check the hook still has a voice when it changes.
7. Blank-after stacks (run 46): judge deckhd stacked vs `CREWREEL_NO_STACK=1` by eye at phone size (not done yet).
8. In-place card, windows pane by pane (panes.grid on the registered picture; deck went board by board in run 45). Judge
   the deck version on the first real same-spot deck pair. No real registered windows pair exists.
9. Aligned upright clips still use plan_alignment (similarity / mild homography about the centre); landscape and photos use the
   stricter whole-picture registration. One path for all would drop ~200 lines. Needs the 4K close-up reader on baked clips.
10. Photo-only end card share (~28 %). Scrim floor 0.3 by eye on a real phone under IG's own bottom UI.
11. Real-footage bank: wanted same-spot pairs above all (Openverse searched in run 40: nothing new under CC BY /
   BY-SA), a dirty -> clean windows pair, a moving driveway clip with sound, more photos with crews in them (only one
   person in the bank). Later: style cards with thumbnails, landing showcase + OG image, email alerts once a Resend
   domain exists, music by ear, Stripe.
12. Full suite: ~12-18 min with `-n 2 --dist loadfile`; the five end-to-end renders are most of it.
