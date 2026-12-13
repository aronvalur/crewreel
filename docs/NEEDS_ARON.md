# Needs Aron
Only things that physically need you (accounts, money, publishing, messaging). Everything else is decided in DECISIONS.md.

0. (Intermittent) nightly runs sometimes lose push access (runs 15, 17, 19, 21, 23, 25, 27, 29, 31, 33 and 35; runs 18, 20, 22, 24, 26, 28, 30, 32 and 34 were fine — each good run applies the previous run's patch; run 34 applied run 33's): the scheduled task's run isn't given aronvalur/crewreel.
   Fix once: in a new claude.ai chat, ask Claude to add the aronvalur/crewreel repository (with push) and to replace
   this nightly scheduled task with a new one created in that chat. Until then I save each run as a patch in the
   project and apply it the next time push works.
1. Real before/after clips from any job you or a contractor friend does (driveway, house, roof or windows). Phone
   upright, same spot before and after, 5–10 s each. Easiest now: open the app's New reel → "Film" on each shot
   (it guides you, shows the before as a ghost, and now says "aim a little left / step back" until it's lined
   up). Still the biggest lever: run 20 found a few openly licensed contractor photos + one archive.org clip and
   they exposed real problems at once (fixed) — but no real phone video of a whole job yet. Leave the sound on for
   the cleaning shot (the reel now plays the spray under the music). With one real reel + the customer's OK, all
   three ads (docs/ADS.md A/B/C) render in one command each — they're built and waiting for real footage.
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
   Stripe, the Meta ad account. The shared ElevenLabs account had 5,872 characters left this month (Crewreel only
   spends above 8,000), so new stock takes wait for the reset or more credits.
4. Listen to one reel and tell me if the music sits right under the voice (I can only measure it).
5. Review the landing page copy at /start (pricing, "No card needed for the trial", FAQ) before any ad points at it.
   Trial sign-ups show at /signups; until Stripe exists you set each one up and email them the login.
6. Anything public (ads, posts, emails) stays yours to approve.
