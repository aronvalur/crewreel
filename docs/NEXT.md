# Next (ranked)
1. Real footage test set: when Aron drops real before/after clips (or films with the guided camera), render all five
   templates and run `scripts/cutaudit.py <reel> templates/<t>` on each; tune focus/busy thresholds, the deck seam
   finder (contrast floor 12, line coverage .35), the window pane finder (bar contrast 14, edge coverage .45, ≤ 3 bars
   per axis), the water front, the alignment gate, the colour match (stable-pixel spread 0.12–0.30), the close-up
   framing penalty, the hook teasers + their held units in the reveal, and `proof_point` (slice penalty .85, divider
   margin 8 %, faint-change bar .1) on real pixels; check 4K, 709 HDR + SDR, the rail over bright siding/sky, the
   guided camera on a real phone, the end-card join on a handheld after shot (detail→base reader switch mid-shrink).
   Count how many real pairs fail the alignment gate (≤ 10 % scale, ≤ 8°, ≤ 12 % shift: a step closer = ~15 % scale
   fails today) and fall back to the zoom-through cut; if many do, try ≤ 18 % scale with the detail reader.
   Then list the best reel (with permission) in `web/public/showcase/showcase.json`. Retry Commons once per run (429).
2. Go online once a bucket exists (NEEDS_ARON): storage adapter (local | R2 via S3 API), resumable chunks → S3
   multipart, job + lead + sign-up records, web on Render free with CREWREEL_PASSWORD + `worker --remote github`.
   Measure real render-to-ready time and make the FAQ's "before you're back in the van" match it.
3. Guided camera on a real phone: the after clip now runs to ~5.4 s of clip time (roof); slot minimums (3–3.5 s)
   still hold via ≤ 0.5x slow motion, guidance says 5 s. If real reels show visible slow-mo on the after, ask for 6 s.
4. Poster per output: Google Business post image as the end-card proof still (split + name + CTA) instead of the
   mid-reveal frame, if real reels show the mid-reveal frame reads poorly as a still.
5. First ad creative (docs/ADS.md concept A or B) as a composition: guided-camera screen capture + quote alert +
   a real customer reel. Blocked on (1).
6. On real footage: windows pane-centred close-up and faint-change zoom; surface-cleaner swath size; drips on real
   siding/roof; close-up framing fallback zoom 1.45 when the UI zones leave no clean view; the bar cross-fade width.
7. Driveway main split: surface-cleaner stripes on the full frame (follow the paver joints from `boards`), only if
   the split reads weaker than the close-up on real footage.
8. Landing page polish once a real reel exists: hero phone with the reel, OG image from the poster, Lighthouse
   (LCP < 2.5 s on 4G).
9. Quote + sign-up alerts by email (Resend once a sending domain exists); push already covers quotes.
10. Music by ear: Aron's one listen → adjust hats/clap/sidechain; licensed library when there is revenue.
11. Accounts + per-business quote pages (`/q/<slug>`) + plan per account with Stripe.
