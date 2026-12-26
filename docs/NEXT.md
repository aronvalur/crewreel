# Next (ranked)
0. **Judge every visual change on the phone-resolution sets** (`realbank.py render drivehd roofhd stuccohd fencehd deckhd
   windowshd sidinghd longtake sidingpan windows driveone sidingone`), then `realbank.py audit` (exit 1 = an after below the
   bar) and `pytest tests/test_text_family.py -k real_bank` (probes every rendered reel's text exits on its real params: hook,
   byline, plate, label, result line, chips, captions, peek chip, process rail). Extend it when new text appears.
   Compare hook frames side by side at full size, not only on contact sheets; look at exits at 15 fps. Before building a
   "fix", check the log. Fresh container: `pip install --break-system-packages -r requirements.txt pytest-xdist`, then
   `realbank.py fetch` (~4 min).
1. Real footage (NEEDS_ARON #1): **every run, check the Project "Software" uploads** (Projects tool, project_info
   -> file uploads; project_read downloads an image) for `<job>-before/after.*` photos or clips (HEIC fine); render them with
   the job's template into footage_cc/real/ (gitignored, never published). Judge: `registered:` line, in-place clean at phone
   size, light match, `moment` / `moments` / `detail` lines, `card:` line (`crew cut` when a person is in a card), where the
   hook, the AFTER peek and the method plate sit relative to any person and the tool.
2. **The nozzle leaves the frame on spray photos** (roof / door / fence / siding step photo; run 61 measured): the rare-colour
   subject is the white fan (centroid ~.49 at any centre prior), so the 9:16 pan shows spray with the green nozzle only in its
   last frames, and a lone photo's close (12 MP copy of roofone) is a soft blur of spray. Run 61 tried a wand-head finder
   (Hough lines from the border) and dropped it: gutters, board edges and window frames passed too (DECISIONS run 61). Next
   idea: the head is where the spray fan narrows to a point (the fan's apex: fit the bright fan's two edges, take their
   meeting point), or a tiny learned tool detector. Test on roofone12 (a 1.25x copy of roofone, private, not in SETS).
3. **Moment picks on more real takes** (run 57 re-tuned on the Houston take only): any CC-licensed long phone take of a crew
   washing as a new bank set; check picks by eye at full size. Also (b) three cuts of one take read as progress; (d)
   plateSteps zone per moment when the wand crosses the frame; (e) a real iPhone HDR clip; (f) a burned-in corner
   watermark (drivehd's after has one: "SupremeCrete" bottom right, visible when its framing shifts).
4. Real handheld test of clip registration as soon as any exists (before + after clip of the same wall): parallax, rolling
   shutter, motion blur, someone walking through. `ALIGN_DEBUG=1` prints `holds` and `align final`.
5. **Process photo close, round 3** (run 61: the plate ends on its cut, the close carries no text): (a) judge it on a real
   12 MP photo (the bank's are upscaled, so it looks soft); (b) roofone's crop is 1667 px (held) and deckone has a leg in it
   (held); (c) the house-wash close of sidingone (a ladder against the wall, no tool) moves off the ladder onto plain
   wall: when the photo has no tool, maybe hold the wide instead; (d) a sharpness guard that works.
6. **People, round 6** (run 60): (a) feed shift reads a before / after's first frame only; (b) windowshd result line on the
   bucket stays (DECISIONS run 59); (c) a person in a registered (in-place) pair: peek / hook / wipe; (d) people.shadow rests
   on one real shadow (a soft cast on a curtain): a hard grey shadow on a sunlit driveway is the next case; (e)
   subject_tiles on a real customer photo with a crew member filling it.
7. Ads A/B/C with the first real reel: render all three, look at every frame at phone size, listen once; Aron reviews and
   runs them (NEEDS_ARON #6). B's capture needs `next build` (~3 min).
8. Going online (NEEDS_ARON #2). Only with Aron's explicit OK on customer data in the private repo: rework the run-34
   proposal so leads / sign-ups / push keys are never in git history, then ship. Don't re-attempt without it.
9. **The words**: (a) the job form's preview (jobs/preview.tsx) shows the chosen photo under the words, but at the default
   zones: the reel moves the hook off the work and the crew (P.busy / people) — once a render exists the preview could
   use its page.json zones (render.py writes `<reel>.page.json` since run 61); (b) a rewritten line silences the voice: waits for an
   API key. Landing /start has no reel showcase: waits for a real reel with the customer's OK (bank footage is never public).
10. In-place card, windows pane by pane (no real registered windows pair exists). Aligned upright clips still use
   plan_alignment; one registration path for all would drop ~200 lines.
11. Real-footage bank: same-spot pairs above all, a dirty -> clean windows pair, a moving driveway clip with sound, more
   photos with crews in them, an 8-9 s phone clip that opens on the phone coming up. WhatsApp (1600 px) and Ultra HDR JPEG:
   one fixture each. Later: style cards, landing showcase + OG image, email alerts once a Resend domain exists, music by
   ear, Stripe.
12. Full suite: ~12 min with `-n 2 --dist loadfile` (web not built; ~3 min more for the 26 web tests after `cd web && npm
   ci && npx next build`); don't edit code while it runs.
