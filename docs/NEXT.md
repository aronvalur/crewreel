# Next (ranked)
1. Real footage test set: when Aron drops real before/after clips (or films with the guided camera), render all five
   templates; tune focus/busy thresholds, the deck seam finder (contrast floor 12, line coverage .35), the window pane
   finder (bar contrast 14, edge coverage .45, ≤ 3 bars per axis), the water front, the alignment gate, the colour
   match (stable-pixel spread 0.12–0.30), the close-up framing penalty and the hook teasers (driveway stripe r 130 px,
   rinse lane .2 of the frame, which pane/board/lane the focus picks) on real pixels; check 4K, 709 HDR + SDR, the
   rail over bright siding/sky, the guided camera on a real phone. Then list the best reel (with permission) in
   `web/public/showcase/showcase.json`. Retry Commons once per run (still 429) — test-only, never in customer reels.
2. Go online once a bucket exists (NEEDS_ARON): storage adapter (local | R2 via S3 API), resumable chunks → S3
   multipart, job + lead + sign-up records, web on Render free with CREWREEL_PASSWORD + `worker --remote github`.
   Measure real render-to-ready time and make the FAQ's "before you're back in the van" match it.
3. Hook teaser continuity: the teased unit (stripe / board / pane / lane) is dirty again when the main reveal starts.
   Across the action-clip cut it isn't noticed on placeholder footage; on real footage consider starting the main
   reveal with that unit already clean (needs the same unit in both: easy for deck/windows, lane/stripe by mask).
4. First ad creative (docs/ADS.md concept A or B) as a composition: guided-camera screen capture + quote alert +
   a real customer reel. Blocked on (1).
5. On real footage: windows pane-centred close-up and faint-change zoom; surface-cleaner swath size; drips on real
   siding/roof; close-up framing fallback zoom 1.45 when the UI zones leave no clean view; the bar cross-fade width.
6. Driveway main split: surface-cleaner stripes on the full frame (follow the paver joints from `boards`), only if
   the split reads weaker than the close-up on real footage.
7. Landing page polish once a real reel exists: hero phone with the reel, OG image from the poster, Lighthouse
   (LCP < 2.5 s on 4G).
8. Quote + sign-up alerts by email (Resend once a sending domain exists); push already covers quotes.
9. Music by ear: Aron's one listen → adjust hats/clap/sidechain; licensed library when there is revenue.
10. Accounts + per-business quote pages (`/q/<slug>`) + plan per account with Stripe.
