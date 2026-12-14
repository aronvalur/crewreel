# Next (ranked)
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos; render them with the job's
   template into footage_cc/real/ (gitignored, never published). The bar is now much lower: **before + after photos from any past job** (with the
   contractor's OK) make a reel. Judge on real gallery photos: stacked cards (soft landscape), full-bleed (sharp
   landscape: a 12 MP 4:3 photo is src_px 1.57 -> full bleed, but the 9:16 slice keeps only ~42 % of the scene —
   decide whether sharp landscape should stack too, by eye on a real one), photo-only timing (~10 s), the made
   vs grabbed poster. Then real phone video: guided camera, all five templates + `scripts/cutaudit.py`.
2. Ad C VO (next run, ≤ 400 chars, Blain, one take, `[pause]` between lines): C's copy ("No AI video. Just your
   work, edited properly." / "Every frame is your crew's footage." / "Steadied, coloured, cut to music, with your
   name on it." / offer). Cache as assets/vo/ad-real-footage_blain.mp3, wire `vo` in DEF_C + make_ad VO map + test.
3. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the
   run-34 proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
4. Hook window on landscape befores frames the most salient object, not what the hook names (real roof: chimney
   bricks under "Black streaks? That's algae."). Solved for very low-res stacked reels (the hook shows the whole
   before card); still open for full-bleed hooks of src_px .45–.8 landscape. Judge on real footage before tuning
   pair_window (don't overfit one bank pair).
5. Photo-only reels: is ~10 s too short for the music bed / does the end card hold too long (roof: 4 s of 10.8)?
   Consider a 1.5 s "up close" on the after card for stacked reels (a push inside the card, from the wide reader:
   sharp), or a shorter end card when noProcess.
6. Scrim by eye on a real phone: is the 0.3 floor right under IG's own bottom UI? Does the stacked layout's dark
   backdrop need any scrim at all (currently the floor still applies over the cards)?
7. Real-footage bank every run (`python scripts/realbank.py fetch`, render ~2 min per set). Wanted: a dirty ->
   clean windows pair, a same-spot driveway pair, a moving driveway clip with sound, a sharp (>= 2000 px) landscape
   photo pair to test the full-bleed vs stacked decision.
8. Ads A/B/C with the first real reel: render all three, look at every frame at phone size; Aron reviews and runs
   them (NEEDS_ARON #6). B's capture needs `next build` (built fine this run: npm ci + next build in web/).
9. Peek card framing on real footage (340x480 tile); homography magnification cap 1.3x vs 4K detail; framed-photo
   inset for dark/light edge bands (door's brick top course).
10. New-reel style cards with 2-frame thumbnails once real reels exist; landing showcase + OG image; quote / sign-up
   email alerts once a Resend domain exists; music by ear (Aron's one listen); Stripe.
