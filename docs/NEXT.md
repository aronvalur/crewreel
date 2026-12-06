# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone (does the line-up hint
   settle in ~5 s? battery at ~3 checks/s?), then all five templates + `scripts/cutaudit.py`; count aligned vs not
   (bank: 1 of 7 aligns — the siding pair, the only one shot from about the same spot).
2. Real-footage bank every run (`python scripts/realbank.py fetch && python scripts/realbank.py render`): look at
   each contact sheet before/after any change to ingest / align / focus / endcard / rinse. Keep looking on Openverse
   for same-spot pairs (search "before after" + trade words; composites from ppressurewash are the best source so
   far) — a windows pair and a driveway pair from the same spot would exercise those templates' aligned paths.
3. Unaligned house wash holds the same still after for ~6 s (zoom-through 11.2 s → "Same day" → "The result" →
   "Finished"): try giving the end card's side-by-side the second detail's 1.5 s, or cut to the before held wide
   for contrast; judge on stucco/highrise contact sheets.
4. Alignment for bigger viewpoint changes: homography (RANSAC on ORB + ECC refine, same tile gate) for pairs like
   the roof chimney / walkway; the gentle affine (run 21) covers small ones. Needs warpPerspective through Clip,
   stabilize.compose, focus.to_render_space, crop_zoom_for. Ship only if the split reads clean at full res.
5. Pair window crop at the after's scale: the after window is cropped full-height, so a 10 % closer after leaves a
   .90 scale for align (limit .10 — siding is at .098). Crop the after window 1/s narrower-and-shorter instead
   (needs a crop zoom in ingest) so a crew a step closer still has headroom.
6. Deck seams vs railing balusters (Maplewood deck: 9 balusters taken as boards); needs more real decks.
7. Action crop on real video drifts toward a lift's boom root; try a "spray" cue once a real phone action clip exists.
8. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks → S3 multipart, Render free web
   + `worker --remote github`; measure render-to-ready time and match the FAQ.
9. First ad creative (docs/ADS.md concept A/B): guided-camera screen capture + quote alert + a real customer reel.
   Blocked on (1).
10. Landing page polish once a real reel exists (hero phone, OG image from poster, LCP < 2.5 s on 4G); quote +
    sign-up email alerts once a Resend domain exists; music by ear (Aron's one listen); accounts + Stripe.
