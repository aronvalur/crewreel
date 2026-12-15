# First ad creatives (drafts — Aron approves and runs every ad)

Destination for all: `https://<host>/start?utm_source=facebook&utm_medium=paid&utm_campaign=<concept>&utm_content=<variant>`
(sign-ups land in /signups with these params, so each concept is judged by trial sign-ups, not clicks).
Format: 9:16, 15–20 s, captions burned in, first frame readable with sound off. Built as Hyperframes-style HTML
compositions (same pipeline as the reels) + ElevenLabs VO. **Needs one real customer reel first** — no placeholder
footage in any ad (DECISIONS).

## A — "The reel did the selling" (campaign `reel-sells`) — BUILT (run 32)
Render: `python scripts/make_ad.py <customer-reel.mp4> ad-a.mp4 --job roof [--params ad.json]` (templates/ad-reel-sells, 16.5 s,
−14 LUFS, music bed + sfx, every line on screen so it works muted). Copy in params: `noteP` should name the job
("Roof · from your roof reel"). VO (run 37): Blain, one cached take (`assets/vo/ad-reel-sells_blain.mp3`, 108 credits), five lines on the beats
(hook / reel / reel / alert / offer), not captioned; make_ad passes it for A only. The reel is cued so the alert
lands on its poster frame (the clean result), and the phone shows the reel's own quote button as it drops away.
Audience: owners of pressure-washing / soft-wash businesses, 1–10 staff.
- 0–2 s  Hook on screen: "This 20-second reel got 4 quote requests." (only with real numbers from a real customer;
  otherwise "Your best job of the week. Posted in 5 minutes.")
- 2–9 s  The real customer reel playing inside a phone frame, slightly zoomed on the reveal.
- 9–14 s Phone notification slides in: "New quote request · Driveway · from your driveway reel" (the app's real alert).
- 14–18 s End card: Crewreel wordmark, "Film the job. Get the reel. 7 days free." Button: "Start free trial".
- VO (recorded): "You did the work. / Crewreel makes it look like it. / Film the job on your phone, and get back a
  finished reel with your name on it. / Then see which reels bring in quotes. / Seven days free."

## B — "Filming takes 60 seconds" (campaign `guided-camera`) — BUILT (run 32)
Capture: `python scripts/capture_film.py <before> <after> capture.mp4` (needs `next build`; the real Film UI over the
customer's clips through Chrome's fake camera, 1080x1920). Then
`python scripts/make_ad.py <reel.mp4> ad-b.mp4 --job roof --capture capture.mp4` (same template, concept B: capture at
1.8x under "Your crew already has the camera." / "It tells them what to film and lines up the after.", cut into the
reel 2 s before its poster frame with "You get this back.", offer card).
VO (run 37): Blain, `assets/vo/ad-guided-camera_blain.mp3` (94 credits): "Your crew already has the camera. / Crewreel
tells them what to film, and lines up the after. / You get back a reel that looks like an agency made it. / Seven days
free." on the hook / capture / reveal / offer beats; make_ad passes it for B.
Objection handled: "we're not content people".
- 0–2 s  Hook: "Your crew already has the camera."
- 2–8 s  Screen capture of the guided camera: shot list, before-ghost lining up the after, length ring turning green.
- 8–14 s Cut to the finished reel's reveal (real footage).
- 14–18 s End card as A.
- VO: "Before. The work. After. Crewreel tells your crew exactly what to film and lines up the after with the before.
  You get back a reel that looks like an agency made it."

## C — "Not AI. Your work." (campaign `real-footage`) — BUILT (run 32)
`python scripts/make_ad.py <reel.mp4> ad-c.mp4 --job driveway --reel2 <roof reel.mp4>` (two different jobs; the
first plays the 9 s ending just past its poster frame, the second from 2.5 s before its poster frame).
For people tired of AI-video tools.
VO (run 39): Blain, `assets/vo/ad-real-footage_blain.mp3` (89 credits): "No AI video. Just your work, edited properly. /
Every frame is your crew's footage. / Steadied, coloured, cut to music, with your name on it. / Seven days free." C holds
its hook to 4.2 s (and its note beat starts at 9.0 s) so the spoken hook and the on-screen hook end together; make_ad passes the take for C.
- 0–2 s  Hook: "No AI video. Just your work, edited properly."
- 2–12 s Two real reels back to back (different job types), each cut to its reveal.
- 12–17 s Copy line: "Every frame is your footage. We steady it, colour it, cut it to music and put your name on it."
- End card as A.

## Primary text (post copy), shared
"Homeowners hire the crew whose work they've seen. Crewreel turns the clips your crew films on site into a finished
before-and-after reel, with your logo, voiceover and captions, plus a quote page that tells you which reel brought the
job in. Driveways, house washes, roofs, decks, windows. $49/month after a 7-day free trial."
Headline: "Reels that bring in quote requests" · CTA button: "Sign up"
