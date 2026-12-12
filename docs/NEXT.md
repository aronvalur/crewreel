# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone, then all five templates +
   `scripts/cutaudit.py`; count aligned (similarity / homography) vs cut. Judge on real video: the hook peek card,
   the made poster, muted VO lines with custom copy, the spray's natural sound (flatness gate: surface cleaner /
   gas engine pass, crew talk doesn't), caption pool + deeper scrim, framed process shots (run 33/34: one 3:2 card;
   is the < 960 px threshold right, does `card_focus` keep the wand + spray in the crop?).
2. ElevenLabs credits reset 2026-12-13 17:09 UTC: if > 8,000 left, (a) the ad A VO (one take, Blain, ≤ 260 chars,
   docs/ADS.md A's VO line; cache in assets/vo/ad-reel-sells_blain.mp3 and wire `vo` lines in the template);
   (b) next run: windows' method line re-record ("A scrub, then the squeegee..." starts on a cut) and driveway's
   ending. Max 400 chars per run.
3. Going online (NEEDS_ARON #2). Only if Aron OKs customer data in the private repo: rework the run-34 proposal
   (Project doc claude/crewreel-patches/run34-durable-storage-PROPOSAL.patch) so leads / sign-ups / push keys are
   never in git history (release assets, deleted for real; VAPID keys from env), then ship. Do NOT re-attempt it
   without his explicit OK in a live chat — a safety check blocked the commit.
4. Framed stills breathe: a framed *photo* sits still for its whole slot (driveway: 4 s of one photo). Slow drift
   of the crop inside the card (the 3:2 crop leaves 11–36 % slack) — needs per-frame crop in the compositor,
   since ingest bakes one PNG.
5. `trim_hairline` misses partial borders (door's brick photo: a light notch at the card's top-right corner);
   trim per-side on the median line, not requiring the whole line flat.
6. Real-footage bank every run (`python scripts/realbank.py fetch`, then render, ~2.5 min per set). Still wanted:
   a windows pair, a same-spot driveway pair, a moving driveway clip **with sound**.
7. Ads A/B/C are built (make_ad.py, capture_film.py): with the first real reel, render all three, look at every
   frame at phone size, add the ad VO once credits allow; then Aron reviews and runs them (NEEDS_ARON #6).
8. Low-res landscape before/after (highrise 640x360, src_px .19; deck2 624x504): the reveal needs full bleed, so a
   detail-preserving upscale or a framed split for both visits when src_px < .3 — decide on a real case.
9. Peek card framing on real footage (340x480 portrait tile); homography magnification cap 1.3x vs 4K detail.
10. New-reel style cards: 2-frame thumbnail per template once real reels exist; landing showcase + OG image;
    quote / sign-up email alerts once a Resend domain exists; music by ear (Aron's one listen); Stripe.
