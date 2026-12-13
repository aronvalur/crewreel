# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone, then all five templates +
   `scripts/cutaudit.py`; count aligned (similarity / homography) vs cut. Judge on real video: the hook peek card,
   the made poster, muted VO lines with custom copy, the spray's natural sound, caption pool + scrim (run 36: the
   scrim now lifts where no text is — check a real pale driveway / sky reads right with the 0.3 floor), framed
   process shots (< 960 px threshold, `card_focus` keeps wand + spray?), framed-photo drift.
2. ElevenLabs credits reset 2026-12-13 17:09 UTC: if > 8,000 left, (a) the ad A VO (one take, Blain, ≤ 260 chars,
   docs/ADS.md A's VO line; cache in assets/vo/ad-reel-sells_blain.mp3 and wire `vo` lines in the template);
   (b) next run: windows' method line re-record and driveway's ending. Max 400 chars per run.
3. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the
   run-34 proposal (Project doc claude/crewreel-patches/run34-durable-storage-PROPOSAL.patch) so leads / sign-ups /
   push keys are never in git history, then ship. Do NOT re-attempt without his OK in a live chat.
4. Landscape before/after from a gallery (bank: windows 500x375, highrise 640x360, deck2 624x504; src_px < .3 is
   soft at full bleed). Decide: a stacked split (before top / after bottom, each full width ~1x — the classic
   pressure-washing reel) for the reveal when both are landscape and src_px < .4, vs the full-bleed wipe. Prototype
   on driveway first (one template), measure sharpness (Laplacian var) vs the current reveal.
5. Scrim by eye on a real phone: is the 0.3 floor right under IG's own bottom UI (username / caption)? Does the
   step-on-cut read as natural on aligned wipes (no cut there: eases)?
6. Real-footage bank every run (`python scripts/realbank.py fetch`, then render, ~2 min per set). Still wanted: a
   dirty -> clean windows pair (current set is the same glass both times), a same-spot driveway pair, a moving
   driveway clip **with sound**.
7. Ads A/B/C are built (make_ad.py, capture_film.py): with the first real reel, render all three, look at every
   frame at phone size, add the ad VO once credits allow; then Aron reviews and runs them (NEEDS_ARON #6).
8. Peek card framing on real footage (340x480 portrait tile); homography magnification cap 1.3x vs 4K detail.
9. New-reel style cards: 2-frame thumbnail per template once real reels exist; landing showcase + OG image;
   quote / sign-up email alerts once a Resend domain exists; music by ear (Aron's one listen); Stripe.
10. Framed photos: drift direction vs the cleaning direction on real clips; a 1–2 % inset on dark/light edge bands
   (door's brick top course reads as an outline on the card).
