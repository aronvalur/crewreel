# Next (ranked)
1. Real footage test set: when Aron drops real before/after clips (or films with the guided camera), render all five
   templates; tune focus/busy thresholds, the deck seam finder (contrast floor 12, line coverage .35), the window pane finder (bar contrast 14, edge
   coverage .45, ≤ 3 bars per axis), the roof water front (runs 110 px, feather 70, sheen), the alignment gate, the colour match (stable-pixel spread threshold
   0.12–0.30) and the close-up framing penalty on real pixels; check 4K close-ups, 709 colour (HDR + SDR), the rail
   over bright siding/sky, the guided camera on a real phone. Then list the best reel (with permission) in
   `web/public/showcase/showcase.json` so /start shows it. Retry Commons media (CC BY clips exist; 429 from the
   build IP) once per run, a single request, with a proper User-Agent — test-only, never in customer reels.
2. Go online once a bucket exists (NEEDS_ARON): storage adapter (local | R2 via S3 API), resumable chunks → S3
   multipart, job + lead + sign-up records, web on Render free with CREWREEL_PASSWORD + `worker --remote github`.
   Measure real render-to-ready time and make the FAQ's "before you're back in the van" match it.
3. First ad creative (docs/ADS.md concept A or B) as a composition: guided-camera screen capture + quote alert +
   a real customer reel. Blocked on (1).
4. Close-ups know the grid: on windows, frame the up-close view on one pane (between mullions) instead of a
   mullion cross; on decks, along a board. Weak change scores (< ~3, e.g. lightly spotted glass): push in less
   (1.35) and hold longer instead of a 1.6x zoom on nothing.
5. Close-up framing when the UI zones leave no clean view: allow a slightly lower zoom (1.45) so the window fits
   whole, instead of slicing it. Measure on real footage first.
6. Landing page polish once a real reel exists: hero phone with the reel, OG image from the poster, Lighthouse
   (LCP < 2.5 s on 4G).
7. Quote + sign-up alerts by email (Resend once a sending domain exists); push already covers quotes.
8. Music by ear: Aron's one listen → adjust hats/clap/sidechain; licensed library when there is revenue.
9. Feed version polish on real footage in 4:5 (poster, end card backdrop falloff inside the crop, hooks).
10. House wash + driveway reveals: same audit (does the wipe respect what's in the frame? siding courses,
    paver joints) — self-review on frames, do it only if the edge reads as fake.
11. Accounts + per-business quote pages (`/q/<slug>`) + plan per account (now env per deployment) with Stripe.
