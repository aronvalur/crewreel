# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone (does the line-up hint
   settle in ~5 s? battery at ~3 checks/s?), then all five templates + `scripts/cutaudit.py`; count aligned vs not.
   Watch real video for motion problems bank stills can't show; judge the one-move end card on 1080p+ footage.
2. Real-footage bank every run (`python scripts/realbank.py fetch && python scripts/realbank.py render [sets]`):
   contact sheet + 10 fps end-card strip + loudness before/after any change to ingest / align / focus / endcard /
   audio. Still wanted: a windows pair, a driveway pair truly from the same spot, any moving driveway clip.
3. Homography alignment for "a step aside" pairs (door .13 -> .62 with SIFT+RANSAC; `align.estimate_homography`
   is a diagnostic). Needs warpPerspective through Clip / stabilize / focus / crop_zoom_for; cap the crop
   (<= 1.2x) and fall back. Would also unlock colour matching for those pairs (run 26: similarity warp can't).
4. Unaligned exposure jump at the cut (high-rise 85 -> 116): if real pairs show it, a softer cut (a short luma
   ease across the zoom-through) rather than any grade — never change how clean the after looks.
5. Landing showcase: empty until real reels exist; then hero phone with a real reel, OG image, LCP < 2.5 s.
6. `_offset` scale search tops out at 1.17 (door ~1.25): widen to 1.25/.8 for `matched` only if real pairs keep
   saturating.
7. Deck seams vs railing balusters (Maplewood deck: 9 balusters taken as boards).
8. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks -> S3 multipart, Render free web
   + `worker --remote github`; measure render-to-ready time and match the FAQ.
9. First ad creative (docs/ADS.md concept A/B) once (1) exists; quote + sign-up email alerts once a Resend domain
   exists; music by ear (Aron's one listen); accounts + Stripe.
10. Aligned end card: the card narrows onto the clean-up and drops whatever sits above it (siding: the window) —
    fine today; revisit if a real aligned reel loses its subject there.
