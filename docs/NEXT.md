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
   of windows that lines up; (d) WhatsApp-recompressed photos (1600 px), Ultra HDR JPEG: one fixture each.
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
7. **The words, round 2** (run 51: live preview of the three lines on both forms, `jobs/preview.tsx`): (a) the other templates' stock
   lines still make claims a crew didn't (house wash "No damage", deck "then a wood brightener", windows "Frames and sills
   detailed", house wash's voice "hadn't been washed in years"): neutral, or tied to what they ticked; (b) the preview frames the
   photo at its centre, the renderer at the work: fine for words, don't sell it as the final frame; (c) a rewritten line
   silences the voice: waits for an API key.
8. In-place card, windows pane by pane (panes.grid on the registered picture). No real registered windows pair exists.
9. Aligned upright clips still use plan_alignment; one registration path for all would drop ~200 lines. Needs the 4K
   close-up reader on baked clips.
10. **Measure the pay-off on every bank set**: reveal frame vs its source photo (brightness, sharpness), in cutaudit.py or as a test:
   run 51 found the driveway's after playing at 61 % by accident. Look at the 4:5 feed cut every run too (a ghost box sat
   there 4 runs). Settings' service-area example still reads "Reykjavík & Kópavogur".
11. Real-footage bank: same-spot pairs above all, a dirty -> clean windows pair, a moving driveway clip with sound, more
   photos with crews in them (one person in the bank). Later: style cards, landing showcase + OG image, email alerts once a
   Resend domain exists, music by ear, Stripe.
12. Full suite: ~13 min with `-n 2 --dist loadfile`; the five end-to-end renders are most of it.
