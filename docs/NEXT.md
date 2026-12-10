# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone, then all five templates +
   `scripts/cutaudit.py`; count aligned (similarity vs homography) vs cut. Judge the homography split on 1080p+
   video: watch the divider during the wipe, and the tripod lock composed with a 3x3 warp over a whole clip.
2. Real-footage bank every run (`python scripts/realbank.py fetch`, then `nohup python scripts/realbank.py render &`,
   ~25 min): contact sheets **and a few full-res frames per reel**, stills, loudness. Still wanted: a windows pair,
   a driveway pair truly from the same spot, any moving driveway clip.
3. `ingest.pair_window` for perspective pairs: it picks the landscape 9:16 window with a similarity offset, so a
   landscape after shot a step aside (synthetic `sidestep`: siding after warped ~5 %) lost the pair before
   alignment. Use the SIFT homography to map the before window's centre into the after.
4. Homography magnification: the 1.3x cap is a guess. With real 4K video, the detail reader (k > 1) could feed the
   aligned reveal from the upload so a 1.3–1.45x warp stays sharp (would let 'door'-like pairs split).
5. Unaligned exposure jump at the cut (high-rise 85 -> 116): if real pairs show it, a short luma ease across the
   zoom-through — never change how clean the after looks.
6. Photos on real pairs (4:3 Google + 4:5 feed): proof-point framing; per-format focus pick if the card's fy sits
   off the subject on landscape tiles.
7. Landing showcase: empty until real reels exist; then hero phone with a real reel, OG image, LCP < 2.5 s.
8. Deck seams vs railing balusters (Maplewood deck: 9 balusters taken as boards; aligned decks only).
9. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks -> S3 multipart, Render free
   web + `worker --remote github`; measure render-to-ready time and match the FAQ.
10. First ad creative (docs/ADS.md concept A/B) once (1) exists; quote + sign-up email alerts once a Resend domain
    exists; music by ear (Aron's one listen); accounts + Stripe.
