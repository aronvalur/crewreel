# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1) — now with the guided camera's line-up check on a real
   phone: does "Aim a little right / Step back" settle within ~5 s (a hint shows after it repeats once), battery
   OK at ~3 checks/s (~25 ms each on the build machine)? Then render all five templates + `scripts/cutaudit.py`; count aligned vs not (bank: 0 of 6).
2. Real-footage bank every run (`python scripts/realbank.py fetch && python scripts/realbank.py render`): look at
   each reel's contact sheet before and after any change to ingest / align / focus / endcard. Add sets when
   Openverse turns up more (windows before/after, a house wash pair, a portrait phone video). Test only, never ads.
3. Alignment for viewpoint changes: try a homography (RANSAC on ORB + ECC refine, then the same tile gate) for
   pairs like the roof chimney / walkway; needs warpPerspective through Clip, stabilize.compose, focus.to_render_space
   and crop_zoom_for. Only ship if the split reads clean at full res on the bank, else zoom-through stays.
4. Deck seams vs railing balusters: on the Maplewood deck the seam finder took 9 balusters as boards when the crop
   framed the railing (gap/spacing .35 vs .28 on placeholder boards — not separable alone); needs more real decks.
5. Action crop on real video: still drifts toward a lift's boom root at times; try a "spray" cue (fine, bright,
   fast-changing texture) once a real phone action clip exists.
6. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks → S3 multipart, Render free
   web + `worker --remote github`; measure render-to-ready time and match the FAQ.
7. First ad creative (docs/ADS.md concept A/B): guided-camera screen capture (now with the line-up check — a good
   demo moment) + quote alert + a real customer reel. Blocked on (1).
8. Landing page polish once a real reel exists (hero phone, OG image from poster, Lighthouse LCP < 2.5 s on 4G).
9. Quote + sign-up alerts by email (Resend once a sending domain exists); push already covers quotes.
10. Music by ear (Aron's one listen); accounts + per-business quote pages + Stripe.
11. Unaligned house wash: the second held-wide detail ("Finished") repeats the first on blank walls — give the
    end card that 1.5 s if real reels show it.
