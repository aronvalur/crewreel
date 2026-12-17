# Next (ranked)
0. **Judge every visual change on the phone-resolution sets too** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd`): that is what a crew uploads. The web-size sets only exercise cards and stacks.
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos; render them with the job's
   template into footage_cc/real/ (gitignored, never published). First thing to judge: does a real same-spot pair
   register (`registered:` line), does the in-place clean read at phone size, is the light match right. Only one real
   same-spot pair has been through it (siding).
2. In-place clean for **video** pairs: landscape 720p / 1080p clips from one spot still become two cards
   (register_photos / register_full take photos only). Needs the registration warp per frame (Clip warp + stabilize).
3. Ads A/B/C with the first real reel: all three speak. Render all three, look at every frame at phone size, listen
   once; Aron reviews and runs them (NEEDS_ARON #6). B's capture needs `next build`.
4. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the
   run-34 proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
5. Registration misses on featureless surfaces (stucco, pool concrete: right warp, tile agreement ~.23, gate .5).
   Weighting tiles by how much structure they hold may separate them from false pairs (deck2 parallax: .26). Don't
   lower the gate without that: a misfit inside the card is worse than two cards.
6. (Run 42: unaligned landscape pairs come half-way back to the middle, render.recentre.) Left: the method plate still covers
   part of the tool when every zone is busy (roof: rinse photo + cleaner photo share one plate spot). Choose the zone
   per step, or a shorter plate. Process shots below 960 px high still play as a small card on a ~65 % dark screen.
7. In-place card: deck could wipe board by board and windows pane by pane when seams / panes are found on the
   registered picture (boards.seams / panes.grid on the wide copies); today deck rinses, windows get one pull.
8. Photo-only end card share (~28 %). Scrim floor 0.3 by eye on a real phone under IG's own bottom UI.
9. Real-footage bank: wanted same-spot pairs above all (Openverse searched in run 40: nothing new under CC BY /
   BY-SA), a dirty -> clean windows pair, a moving driveway clip with sound. Later: style cards with thumbnails,
   landing showcase + OG image, email alerts once a Resend domain exists, music by ear, Stripe.
10. Full suite takes ~13 min on 2 cores: run the Playwright template tests in parallel (pytest-xdist) so a run can afford
   it more often.
11. Stacked end card: its side-by-side tiles are slices, so the real roof shows as much chimney as roof. Ideas: keep the
   two landscape cards with the CTA block under them (card_framing on the wide originals was tried and failed).
