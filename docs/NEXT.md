# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone (does the line-up hint
   settle in ~5 s? battery at ~3 checks/s?), then all five templates + `scripts/cutaudit.py`; count aligned vs not.
   Watch real video for motion problems bank stills can't show; judge the one-move end card on 1080p+ footage.
2. Real-footage bank every run (`python scripts/realbank.py fetch`, then `nohup python scripts/realbank.py render &`
   — the full bank takes ~25 min, past one shell call): contact sheets **and a few full-res frames per reel**
   (run 28's chip bug was invisible at contact-sheet size for many runs), stills (.still / .still45), loudness.
   Still wanted: a windows pair, a driveway pair truly from the same spot, any moving driveway clip.
3. Layout audit for hidden-at-layout elements: any `offsetLeft/offsetWidth/offsetHeight` read while the element
   is display:none returns 0 (run 28: chips flush on the edge). deck's aligned tag widths read in seek() on the
   first reveal frame are the remaining case; add a generic test (every visible chip/label inside 48 px margins).
4. Homography alignment for "a step aside" pairs (door .13 -> .62 with SIFT+RANSAC; `align.estimate_homography`
   is a diagnostic). Needs warpPerspective through Clip / stabilize / focus / crop_zoom_for; cap the crop
   (<= 1.2x) and fall back. Would also unlock colour matching for those pairs.
5. Unaligned exposure jump at the cut (high-rise 85 -> 116): if real pairs show it, a softer cut (a short luma
   ease across the zoom-through) rather than any grade — never change how clean the after looks.
6. Photos on real pairs (4:3 Google + 4:5 feed): check the proof point framing; on unaligned landscape tiles the
   card's fy (chosen for 2:3 tiles) may sit off the subject — if so, a per-format focus pick.
7. Landing showcase: empty until real reels exist; then hero phone with a real reel, OG image, LCP < 2.5 s.
8. Deck seams vs railing balusters (Maplewood deck: 9 balusters taken as boards; aligned decks only).
9. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks -> S3 multipart, Render free web
   + `worker --remote github`; measure render-to-ready time and match the FAQ.
10. First ad creative (docs/ADS.md concept A/B) once (1) exists; quote + sign-up email alerts once a Resend domain
    exists; music by ear (Aron's one listen); accounts + Stripe.
