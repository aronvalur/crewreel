# Next (ranked)
1. Real footage from Aron or a contractor (NEEDS_ARON #1): guided camera on a real phone, then all five templates +
   `scripts/cutaudit.py`; count aligned (similarity / homography) vs cut. Judge on real video: the hook peek card
   (reads at phone size? gives away too much?), the made poster in the grid, muted VO lines with custom copy.
2. Real-footage bank every run (`python scripts/realbank.py fetch`, then `nohup python scripts/realbank.py render &`,
   ~25 min): contact sheets **and full-res frames**, stills (.still / .still45 / .poster), loudness. `sidestep` is
   derived from siding in fetch. Still wanted: a windows pair, a same-spot driveway pair, any moving driveway clip
   (archive.org search found no licensed ones this run).
3. Stock VO takes when the credit rule allows (> 8,000 left): re-record windows' method line to start naturally
   ("A scrub, then the squeegee..." is a cut) and driveway's ending; listen to both trims once (energy says clean).
4. Muted VO leaves silence where the crew rewrote a line (music only): if it reads empty on real reels, a short
   caption-free music lift there, or per-job VO once the product API key exists (NEEDS_ARON #3).
5. Peek card framing: uses the end card's `proofAfter`; on real footage check it lands on the clean-up in a
   340x480 portrait tile — if not, a per-format focus pick (same for the 4:5 / 4:3 / poster tiles).
6. Homography magnification: cap 1.3x is fixed; with 4K uploads the aligned reveal could read from the detail
   reader so 1.3–1.45x warps stay sharp ('door'-like pairs).
7. Unaligned exposure jump at the cut (high-rise 85 -> 116): a short luma ease across the zoom-through if real pairs
   show it — never change how clean the after looks.
8. Landing showcase: empty until real reels exist; then hero phone with a real reel, OG image, LCP < 2.5 s.
9. Go online once a bucket exists (NEEDS_ARON #2): storage adapter, resumable chunks -> S3 multipart, Render free
   web + `worker --remote github`; measure render-to-ready time (siding reel: 118 s on 2 cores) and match the FAQ.
10. First ad creative (docs/ADS.md concept A/B) once (1) exists; quote + sign-up email alerts once a Resend domain
    exists; music by ear (Aron's one listen); accounts + Stripe.
