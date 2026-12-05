# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1) — now with the guided camera's line-up check on a real
   phone: does "Aim a little right / Step back" settle within ~5 s, does it flicker (add hysteresis if so), battery
   OK at ~3 checks/s? Then render all five templates + `scripts/cutaudit.py`; count aligned vs not (bank: 2 of 6).
2. Real-footage bank every run (`python scripts/realbank.py fetch && python scripts/realbank.py render`): look at
   each reel's contact sheet before and after any change to ingest / align / focus / endcard. Add sets when
   Openverse turns up more (windows before/after, a house wash pair, a portrait phone video). Test only, never ads.
3. Alignment for viewpoint changes: try a homography (RANSAC on ORB + ECC refine, gate on the same score) for pairs
   like the roof chimney (similarity fails at 6.8° / 27 % shift); only if it lines up on frames, else zoom-through.
4. Unaligned close-ups: when held wide (P.closeScale), the "Up close" / "Clean to the edges" labels over a calm
   hold read odd — swap to "The result" or drop the second detail and give the end card the time.
5. Deck seams vs railing balusters: on the Maplewood deck the seam finder took 9 balusters as boards when the crop
   framed the railing (gap/spacing .35 vs .28 on placeholder boards — not separable alone); needs more real decks.
6. Action crop on real video: still drifts toward a lift's boom root at times; try a "spray" cue (fine, bright,
   fast-changing texture) once a real phone action clip exists.
7. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks → S3 multipart, Render free
   web + `worker --remote github`; measure render-to-ready time and match the FAQ.
8. First ad creative (docs/ADS.md concept A/B): guided-camera screen capture (now with the line-up check — a good
   demo moment) + quote alert + a real customer reel. Blocked on (1).
9. Landing page polish once a real reel exists (hero phone, OG image from poster, Lighthouse LCP < 2.5 s on 4G).
10. Quote + sign-up alerts by email (Resend once a sending domain exists); push already covers quotes.
11. Music by ear (Aron's one listen); accounts + per-business quote pages + Stripe.
