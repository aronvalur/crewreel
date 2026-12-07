# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone (does the line-up hint
   settle in ~5 s? battery at ~3 checks/s?), then all five templates + `scripts/cutaudit.py`; count aligned vs not
   (bank: 1 of 10 aligns — siding). Judge the new equal-scale side-by-side on real 1080p+ footage.
2. Real-footage bank every run (`python scripts/realbank.py fetch && python scripts/realbank.py render [sets]`,
   ~1.5 min/set on 2 CPUs): contact sheet + end-card frame before/after any change to ingest / align / focus /
   endcard / rinse. Still wanted: a windows pair and a driveway pair truly from the same spot (Openverse search).
3. Driveway held wide (unaligned): after on screen ~8.5 -> 12 s with a "The result" hold at nearly the same
   framing; driveway kept its close section (run 22) for the aligned passes — apply the held rule to the
   unaligned/held case only if a real driveway reel shows the stall.
4. Fence landing: the card lands (after alone) on the panel middle with the lattice cut at the top for ~1 s before
   the tile settles; try near_fy weaker or a "fits" penalty on the landing for frame-filling subjects.
5. Homography alignment for "a step aside" pairs (door .13 -> .62 with SIFT+RANSAC; `align.estimate_homography`
   exists as a diagnostic). Needs warpPerspective through Clip / stabilize / focus / crop_zoom_for; cap the crop
   (<= 1.2x) and fall back. Only worth it on 4K phone video.
6. Side-by-side tile on a low-res after (fence at x1.30 on a ~450 px source is soft): cap the tile zoom by source
   resolution (report src_px) — bank-only until a real low-res upload shows it.
7. `_offset` scale search tops out at 1.17 (door ~1.25): widen to 1.25/.8 for `matched` only (not the pair window)
   if real pairs keep saturating.
8. Deck seams vs railing balusters (Maplewood deck: 9 balusters taken as boards); deck2 is a second real railing.
9. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks -> S3 multipart, Render free web
   + `worker --remote github`; measure render-to-ready time and match the FAQ.
10. First ad creative (docs/ADS.md concept A/B) once (1) exists; landing polish (hero phone, OG image, LCP < 2.5 s);
    quote + sign-up email alerts once a Resend domain exists; music by ear (Aron's one listen); accounts + Stripe.
