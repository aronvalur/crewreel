# Next (ranked)
1. Real footage test set: as soon as Aron drops real before/after clips (or films with the guided camera),
   render all five templates, tune focus/busy thresholds and the alignment gate on real pixels; check the
   4K close-ups and the 709 colour on a real iPhone clip (HDR + SDR), and the guided camera on a real phone.
2. Go online once a bucket exists (NEEDS_ARON): storage adapter (local | R2 via S3 API), map resumable chunks to
   S3 multipart (presigned part URLs, same client loop), job + lead records, web on Render free with
   CREWREEL_PASSWORD + `worker --remote github`.
3. Render memory: measured peak ~2.1 GiB (1080 input) / ~3.3 GiB (4K input, detail readers) per render; the
   worker renders one job at a time, so a 7 GB runner is fine. Readers now close after their last frame (output
   identical); the peak is elsewhere (overlay/stabilise phase) — profile before trimming more. Never >1 render/runner.
4. Quote alerts by email/SMS as a fallback to push (Resend once a sending domain exists).
5. Music: synth bed is still the part I can't judge by ear. Measure against reference loudness/spectrum; licensed
   library once there is revenue (no unverifiable CC uploads, see DECISIONS run 9).
6. Process rail polish on real footage: check contrast of the rail over bright skies/white siding (it relies on
   the top scrim + text shadow); consider a subtle backing if real frames need it.
7. Feed version polish: own poster, end card and hooks checked on real footage in 4:5.
8. Accounts + per-business quote pages (`/q/<slug>`) when the second customer exists (Postgres).
9. Per-job VO with business name/area once a product API key exists ({business} lines).
10. Deck reveal on real footage: detect board direction (Hough lines) and align the bands to real boards.
