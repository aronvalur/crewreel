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
4. Real-footage bank every run (`python scripts/realbank.py fetch`, then render, ~2.5 min per set). Still wanted:
   a windows pair, a same-spot driveway pair, a moving driveway clip **with sound**.
5. Ads A/B/C are built (make_ad.py, capture_film.py): with the first real reel, render all three, look at every
   frame at phone size, add the ad VO once credits allow; then Aron reviews and runs them (NEEDS_ARON #6).
6. Low-res landscape before/after (highrise 640x360, src_px .19; deck2 624x504): the reveal needs full bleed, so a
   detail-preserving upscale or a framed split for both visits when src_px < .3 — decide on a real case.
7. Peek card framing on real footage (340x480 portrait tile); homography magnification cap 1.3x vs 4K detail.
8. New-reel style cards: 2-frame thumbnail per template once real reels exist; landing showcase + OG image;
    quote / sign-up email alerts once a Resend domain exists; music by ear (Aron's one listen); Stripe.
9. Framed-photo drift by eye on a real phone: is 5 % push + 5 % pan right next to a framed *video*'s motion, and does
   the pan direction (toward the side with more room, nudged toward the detail) ever drift away from the wand?
   Maybe aim the pan along the cleaning direction once real clips show which way crews move.
10. Card top edge on dark-topped photos (door's brick: the wall's own dark top course + a light mortar line read as
   an outline on the card). Content, not a border — consider a 1–2 % inset on dark/light edge bands of framed photos.
