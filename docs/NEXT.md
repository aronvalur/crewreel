# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone (does the line-up hint
   settle in ~5 s? battery at ~3 checks/s?), then all five templates + `scripts/cutaudit.py`; count aligned vs not
   (bank: 1 of 10 aligns — siding, the only pair shot from about the same spot).
2. Real-footage bank every run (`python scripts/realbank.py fetch && python scripts/realbank.py render`, ~17 min for
   10 sets on 2 CPUs — render only the sets a change touches): contact sheet + last-second end-card frame before/after
   any change to ingest / align / focus / endcard / rinse. Openverse search (`api.openverse.org/v1/images/?q=...`)
   works from the build machine; ppressurewash composites are the richest source. Still wanted: a windows pair and a
   driveway pair truly from the same spot.
3. Fence end card: both tiles are still ~45 % lawn (the fence is a short band across a wide shot). Try framing the
   unaligned tiles a little higher on tall-and-wide subjects, or a lower proof zoom; judge on fence + door sheets.
4. Homography alignment for "a step aside" pairs. Run 22 measured it (SIFT 4000 + ratio .75 + RANSAC 4 px on the
   540-wide crops, same tile gate): door .13 → .62 (would align), siding .79, Maplewood deck .12, rest ≤ .02. Needs
   warpPerspective through Clip, stabilize.compose, focus.to_render_space, crop_zoom_for (door leaves a ~13 % wedge
   → maybe meet halfway via H^½, or cap the zoom and fall back). Ship only if the door's rinse split reads clean at
   full res. `align.estimate_homography` exists (diagnostic, tested; realbank prints it per unaligned pair) —
   wire it in behind the same tile gate. Caveat measured: the door's H is strong (x .80 / y 1.11) and needs a
   ~1.29x crop even split halfway (scipy sqrtm of H) — on a low-res source that's mush; on 4K phone video it may
   be fine. Cap the crop (≤ 1.2x) and fall back to the zoom-through above it.
5. Before tile of the side-by-side for ground templates: still framed by the generic card framing (fine on the bank
   so far); give it `ground=True` too if a real driveway shows beds/shrubs in the before tile.
6. Pair window crop at the after's scale (siding at scale .098 of the .10 limit); the guided camera keeps real pairs
   within ~5 %, so only for uploads from the phone's own camera.
7. Deck seams vs railing balusters (Maplewood deck: 9 balusters taken as boards); deck2 is a second real railing.
8. Action crop on real video drifts toward a lift's boom root; try a "spray" cue once a real phone action clip exists.
9. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks → S3 multipart, Render free web
   + `worker --remote github`; measure render-to-ready time and match the FAQ.
10. First ad creative (docs/ADS.md concept A/B) once (1) exists; landing polish (hero phone, OG image, LCP < 2.5 s);
    quote + sign-up email alerts once a Resend domain exists; music by ear (Aron's one listen); accounts + Stripe.
