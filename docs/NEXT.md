# Next (ranked)
0. **Judge every visual change on the phone-resolution sets** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan windows driveone sidingone windowsport deckport`), then `realbank.py audit` (exit 1
   = an after below the bar, or the delivered sound off -14 LUFS / over -1.5 dBTP) and `pytest tests/test_text_family.py -k
   real_bank` (probes every rendered reel's text exits on its real params). Extend it when new text appears. Compare hook
   frames side by side at full size, not only on contact sheets; look at exits at 15 fps. Before building a "fix", check
   the log. Fresh container: `pip install --break-system-packages -r requirements.txt pytest-xdist`, then
   `realbank.py fetch` (~4 min).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine); render them with
   the job's template into footage_cc/real/ (gitignored, never published). Judge: `registered:` line, in-place clean at phone
   size, light match, `moment` / `moments` / `detail` lines, `card:` line (`crew cut` when a person is in a card), `crew in
   the after` line, where the hook, the AFTER peek and the method plate sit relative to any person and the tool.
2. **Heads, round 2** (run 63 shipped M.headroom / still.view(heads) / focus.headroom / people_cut legs): (a) the hook's
   before push and the AFTER peek don't use headroom yet (no bank case cuts a head there: windowshd's before head is at .12);
   (b) people.people boxes only the upper body of a seated / occluded washer: LEGS_Y .6 + "a box as long again below" rests
   on one man (windowsport); a crew member standing whole on a driveway with the box ending above .6 would wrongly charge
   views of the ground below him; (c) the end card tile of windowsport still trims his cap: the tile already sits on the
   photo's top (fy .288 = half its height), only a smaller zoom would help; (d) people.tall_look (whole frame + top /
   bottom squares) feeds P.crewAt and the feed shift only: try it for people.rows (text zones: windowsport's 4:5 hook line
   touches his hair) and people.mask (close-ups), judged on the whole bank (new finds: only the hand in the brick photo).
3. **Process photo close, round 4** (run 63: a set-up photo with no tool is held, photo_conc < DETAIL_CONC 1.1): (a) the
   gate rests on 8 distinct photos (tools 1.33-1.93, the ladder .87); a real tool photo with spread-out colour would be held
   (the safe side); (b) judge on a real 12 MP photo; (c) roofone's crop is 1667 px (held) and deckone has a leg in it (held);
   (d) a sharpness guard that works.
4. **Nozzle, round 2** (run 62 shipped ingest.photo_tip: colour-coded tips): (a) a white (40°) / black (soap) tip is
   not found: maybe the brass / steel coupler just behind it; (b) one vivid leaf near a wand would be taken for a tip:
   require the blob to sit at the narrow end of a bright region (the fan) or at the end of a dark line (the wand);
   (c) any second real spray photo for the bank (CC-licensed), ideally a red or yellow tip and a soft-wash fan.
5. **Moment picks on more real takes** (run 57 re-tuned on the Houston take only): any CC-licensed long phone take of a crew
   washing as a new bank set; check picks by eye at full size. Also (b) three cuts of one take read as progress; (d)
   plateSteps zone per moment when the wand crosses the frame; (e) a real iPhone HDR clip; (f) a burned-in corner
   watermark (drivehd's after has one: "SupremeCrete" bottom right, visible when its framing shifts).
6. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall): parallax, rolling
   shutter, motion blur, someone walking through. `ALIGN_DEBUG=1` prints `holds` and `align final`.
7. **People, round 6** (run 60): (a) feed shift reads a before / after's first frame only; (b) windowshd result line on the
   bucket stays (DECISIONS run 59); (c) a person in a registered (in-place) pair: peek / hook / wipe; (d) people.shadow rests
   on one real shadow (a soft cast on a curtain): a hard grey shadow on a sunlit driveway is the next case; (e)
   subject_tiles on a real customer photo with a crew member filling it.
8. **Sound** (run 63: true-peak limiter, AAC 256k, audit measures the mp4): (a) Aron hasn't listened yet (NEEDS_ARON #4);
   (b) the encode fallback (320k, then turn the mix down) never fired on the bank; if it does, the reel can land ~1 dB under
   -14 LUFS (audit tolerance 1 dB).
9. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (~3 min).
10. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
11. **The words**: (a) the job form's preview (jobs/preview.tsx) shows the chosen photo under the words at the default
   zones; once a render exists it could use its `<reel>.page.json` zones (needs the 9:16 window framing too, or the zones
   don't match the photo under them); (b) a rewritten line silences the voice: waits for an API key. Landing /start has no
   reel showcase: waits for a real reel with the customer's OK (bank footage is never public).
12. Later: in-place card pane by pane for windows (no real registered windows pair); one registration path for all (~200
   lines); bank: same-spot pairs, a dirty -> clean windows pair, a moving driveway clip with sound, WhatsApp (1600 px) and
   Ultra HDR JPEG fixtures; style cards, landing showcase + OG image, email alerts once a Resend domain exists, Stripe.
   Full suite: ~14 min with `-n 2 --dist loadfile` (web not built; ~3 min more for the 26 web tests after `cd web && npm
   ci && npx next build`); don't edit code while it runs.
