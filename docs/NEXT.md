# Next (ranked)
1. Hook teasers for the other three templates (same rule as run 15): windows — one squeegee pull on the pane under
   the focus (blade drawn, stops at the bars); house wash + roof — one narrow rinse run down through the focus
   (water-front edge, drips). Test like `test_deck_hook_teaser_washes_one_real_board`; check frames.
2. Real footage test set: when Aron drops real before/after clips (or films with the guided camera), render all five
   templates; tune focus/busy thresholds, the deck seam finder (contrast floor 12, line coverage .35), the window pane
   finder (bar contrast 14, edge coverage .45, ≤ 3 bars per axis), the water front, the alignment gate, the colour
   match (stable-pixel spread 0.12–0.30), the close-up framing penalty and the hook teaser widths (driveway r 130 px)
   on real pixels; check 4K, 709 HDR + SDR, the rail over bright siding/sky, the guided camera on a real phone.
   Then list the best reel (with permission) in `web/public/showcase/showcase.json`. Retry Commons once per run
   (still 429) — test-only, never in customer reels.
3. Go online once a bucket exists (NEEDS_ARON): storage adapter (local | R2 via S3 API), resumable chunks → S3
   multipart, job + lead + sign-up records, web on Render free with CREWREEL_PASSWORD + `worker --remote github`.
   Measure real render-to-ready time and make the FAQ's "before you're back in the van" match it.
4. First ad creative (docs/ADS.md concept A or B) as a composition: guided-camera screen capture + quote alert +
   a real customer reel. Blocked on (2).
5. End card: last ~1.6 s is still — try a slow push on the proof card (or a second before|after divider pass) and
   measure that it doesn't pull the eye off the CTA.
6. On real footage: windows pane-centred close-up and faint-change zoom; surface-cleaner swath size; drips on real
   siding/roof; close-up framing fallback zoom 1.45 when the UI zones leave no clean view.
7. Driveway main split: surface-cleaner stripes on the full frame (follow the paver joints from `boards`), only if
   the split reads weaker than the close-up on real footage.
8. Landing page polish once a real reel exists: hero phone with the reel, OG image from the poster, Lighthouse
   (LCP < 2.5 s on 4G).
9. Quote + sign-up alerts by email (Resend once a sending domain exists); push already covers quotes.
10. Music by ear: Aron's one listen → adjust hats/clap/sidechain; licensed library when there is revenue.
11. Accounts + per-business quote pages (`/q/<slug>`) + plan per account with Stripe.
