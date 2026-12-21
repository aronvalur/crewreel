# Next (ranked)
0. **Judge every visual change on the phone-resolution sets too** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd`): that is what a crew uploads. The web-size sets only exercise cards and stacks.
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos (HEIC is fine since run 49);
   render them with the job's template into footage_cc/real/ (gitignored, never published). Judge: does a real same-spot
   pair register (`registered:` line), does the in-place clean read at phone size, light match, align.arrived /
   people_moved (`ALIGN_DEBUG=1`). First real check of render/people.py on crews other than one window washer.
2. **Real phone input, round 3** (run 50 fixed HDR grey, P3 photos, 4K60 speed, first-seconds-only, partial uploads). Left:
   (a) a real iPhone HDR clip through color.py: is white right by eye (KNEE)? (b) more than one moment from one long clip: a
   house wash with a single 60 s clip shows one 4.8 s shot; two or three cuts of it under the same step title would be livelier
   (moment.best_start for the next-best window, 8+ s apart); (c) before and after moments are picked separately: prefer the pair
   of windows that lines up; (d) the job form's hints say "3-5 seconds": say "keep filming, we pick the best part";
   (e) WhatsApp-recompressed photos (1600 px), Ultra HDR JPEG: one fixture each.
3. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall): parallax, rolling
   shutter, motion blur, someone walking through. `ALIGN_DEBUG=1` prints `holds` and `align final`.
4. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (builds fine as of run 49, ~3 min).
5. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
6. **People, round 3**: (a) end card tiles and the stacked cards' framing (focus.card_framing) don't know about people — a
   tile that halves a face is as bad as text on it (none in the bank does today); (b) windowshd result line sits on the
   bucket: the only other zone is his face, so it stays (DECISIONS run 49) unless a real job shows a mid zone is needed.
   Not to do: lower the text gate for the windows before's ".40 silhouette" — it is his shadow on the curtain (run 49).
7. **Surfaces, round 2**: driveway / patio / pool-deck surfaces; a per-surface VO take (~150 credits) once a real fence /
   stucco job shows the trimmed stock lines sound clipped.
8. In-place card, windows pane by pane (panes.grid on the registered picture). No real registered windows pair exists.
9. Aligned upright clips still use plan_alignment; one registration path for all would drop ~200 lines. Needs the 4K
   close-up reader on baked clips.
10. Photo-only end card share (~28 %). Scrim floor 0.3 by eye on a real phone under IG's own bottom UI. Settings' service-area
   example still reads "Reykjavík & Kópavogur" (fine for Aron's demo; international users see an Icelandic example).
11. Real-footage bank: same-spot pairs above all, a dirty -> clean windows pair, a moving driveway clip with sound, more
   photos with crews in them (one person in the bank). Later: style cards, landing showcase + OG image, email alerts once a
   Resend domain exists, music by ear, Stripe.
12. Full suite: ~13 min with `-n 2 --dist loadfile`; the five end-to-end renders are most of it.
