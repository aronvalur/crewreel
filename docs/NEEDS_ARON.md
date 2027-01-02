# Needs Aron
Only things that physically need you (accounts, money, publishing, messaging). Everything else is decided in DECISIONS.md.

0a. **Two scheduled tasks build Crewreel every night** — "Crewreel daily build" (00:39) and "Crewreel nightly
   build" (01:13). They overlap: tonight both built the ad voiceover and the stacked before/after, so half the work
   and ~180 voice credits were wasted. Please turn off "Crewreel daily build" (Claude app -> scheduled tasks); I
   can't change your tasks myself. The 01:13 one has push access and the newer instructions. (Still both running
   on 2026-12-20: they now split the work through a handoff note, and the 01:13 one applies the 00:39 one's patch, which
   has no push; on 2026-12-16 both fixed the same sound bug, so one fix was thrown away.) Still both running on 2027-01-02 (the 00:39 one still without push; its patch was applied by hand within 25 minutes); the split works (tonight the 00:39 run's patch
   was applied by git am in minutes), but the two runs still have to keep out of each other's code.
0. (Intermittent) nightly runs sometimes lose push access (runs 15–35 odd, and the 00:39 run again on 2026-12-17 and
   2026-12-18: its work arrives a night late, as a patch). If it comes back: in a new claude.ai chat, ask Claude to add the
   aronvalur/crewreel repository (with push) and to replace this nightly scheduled task with a new one created in
   that chat. Until then I save each run as a patch in the project and apply it the next time push works.
1. **Before and after photos from any past job** (straight from an iPhone is fine: HEIC works since run 49) (yours or a contractor friend's, with their OK to use them for
   testing). As of run 37 a before + an after is enough for a reel — no video needed. **Since run 65 even one
   before / after collage (the side-by-side picture you'd post on Facebook, labels and all) is enough**, and
   screenshots or WhatsApp-forwarded copies work too. Since run 67 a 4-photo grid (two before / afters) or a side-by-side / stacked before / after video
   (the kind CapCut makes) works too, BEFORE / AFTER text and all; since run 69 diagonal collages and a screenshot of
   your Instagram post too. Easiest way to get them to
   me: upload them to the claude.ai Project "Software" (name them e.g. `driveway-before.jpg`, `driveway-after.jpg`;
   job type in the name). **Best of all: a pair taken from about the same place** — since run 40 the reel then cleans
   the photo on screen, and only one such pair has ever been tested. Two short clips of the same wall work too since run 43 (any phone, sideways is fine). Every nightly run checks the Project's uploads and renders any new pair, privately, for
   testing only. Still the biggest lever: no real customer picture has been through the pipeline yet. Next step up:
   one job filmed with the app's Film button once it's online (sound on for the cleaning shot). With one real reel
   + the customer's OK, all three ads (docs/ADS.md A/B/C) render in one command each — all three now have voiceover.
2. **Your OK on where customer data lives during a beta.** Run 34 built going online with no card: the private
   GitHub repo stores the job records, homeowners' quote requests (name + phone) and finished reels, restored when
   the free web box wakes up. A safety check stopped me committing it, because it copies personal data into the
   repo. It's saved, tested, as Project doc claude/crewreel-patches/run34-durable-storage-PROPOSAL.patch. If you're
   fine with it, say so in a chat ("OK to keep beta customer data in the private crewreel repo"); I'll first change
   it so quote requests can be truly deleted (not kept in git history), then ship it. Otherwise the R2 route below.
   Old route —  a Cloudflare R2 bucket (free tier, but Cloudflare asks for a card) —
   without durable storage the free web host loses uploads when it sleeps. Plus a fine-grained GitHub token
   for aronvalur/crewreel with Contents + Actions write (the web box uses it to send jobs to the free render
   runners). I'll do the rest (sign-in is built; I'll set the password and send it to you).
3. Later: a domain + Resend sending domain (quote-request alerts to contractors), ElevenLabs API key for the
   product (reels that say the business name — and per-job VO, so a rewritten line is spoken instead of muted),
   Stripe, the Meta ad account. (ElevenLabs credits are fine this month: runs 40-43 spent none.)
4. Listen to one reel and tell me if the music sits right under the voice (I can only measure it).
5. Review the landing page copy at /start (pricing, "No card needed for the trial", FAQ) before any ad points at it.
   Trial sign-ups show at /signups; until Stripe exists you set each one up and email them the login.
6. Anything public (ads, posts, emails) stays yours to approve.
7. (Small, optional) A free Openverse API client, so the nightly run can find more openly licensed job photos for testing
   (the anonymous search has been blocked since 2026-12-31). It's a one-time sign-up with an email address
   (api.openverse.org/v1/#tag/auth); send me the client id + secret in a chat, or just upload one sharp before / after
   of your own (NEEDS #1), which is worth more.
