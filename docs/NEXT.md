# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone, then all five templates +
   `scripts/cutaudit.py`; count aligned (similarity / homography) vs cut. Judge on real video: the hook peek card,
   the made poster, muted VO lines with custom copy, **the spray's natural sound** (run 32: gate by flatness —
   check a real surface cleaner / gas engine passes and crew talk doesn't), the caption pool and deeper scrim.
2. ElevenLabs credits reset 2026-12-13 17:09 UTC: if > 8,000 left, (a) the ad A VO (one take, Blain, ≤ 260 chars,
   docs/ADS.md A's VO line; cache in assets/vo/ad-reel-sells_blain.mp3 and wire `vo` lines in the template);
   (b) next run: windows' method line re-record ("A scrub, then the squeegee..." starts on a cut) and driveway's
   ending. Max 400 chars per run.
3. Real-footage bank every run (`python scripts/realbank.py fetch`, then render, ~2.5 min per set): contact sheets
   and full-res frames, stills, loudness. Still wanted: a windows pair, a same-spot driveway pair, a moving driveway
   clip **with sound** (the nat sound has only houston to test on).
4. Ads A/B/C are built (make_ad.py, capture_film.py): with the first real reel, render all three, look at every
   frame at phone size, and add the ad VO once credits allow; then Aron reviews and runs them (NEEDS_ARON #6).
5. Going online without a card: weigh GitHub (private repo releases as upload/output storage + a `data` branch as
   the job store via the Contents API) against R2. It removes the Cloudflare card from NEEDS_ARON #2 (still needs
   the GitHub token + a Render web service). Needs a `Storage` interface in web/lib/store.ts first (fs today).
6. Peek card framing: uses the end card's `proofAfter`; on real footage check it lands on the clean-up in a 340x480
   portrait tile — if not, a per-format focus pick (same for the 4:5 / 4:3 / poster tiles).
7. Homography magnification: cap 1.3x is fixed; with 4K uploads the aligned reveal could read from the detail
   reader so 1.3–1.45x warps stay sharp ('door'-like pairs).
8. New-reel style cards have no picture: once real reels exist, a 2-frame thumbnail per template (hook | reveal).
9. Landing showcase: empty until real reels exist; then hero phone with a real reel, OG image, LCP < 2.5 s.
10. Quote + sign-up email alerts once a Resend domain exists; music by ear (Aron's one listen); accounts + Stripe.
