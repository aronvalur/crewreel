// Public landing page: where the Facebook / Instagram ads land. One job: start a 7-day trial.
// Phone-first (ad traffic is almost all mobile). Real reels only (lib/showcase.ts); without one, the reel is
// explained as an edit timeline instead of shown with test footage.
import type { Metadata } from "next";
import { listShowcase } from "@/lib/showcase";
import { TRADES } from "@/lib/signups";
import Signup from "./signup";
import "./start.css";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Crewreel · Reels that bring in quote requests",
  description: "Your crew films the job on a phone. Crewreel sends back a finished before-and-after reel with your name, " +
    "voiceover and captions, plus a quote link that shows which reel won the work. 7-day free trial.",
  openGraph: { title: "Crewreel · Reels that bring in quote requests", type: "website",
    description: "Film the job. Get back a finished before-and-after reel. 7-day free trial." },
};

const PLANS = [
  { id: "starter", name: "Starter", price: 49, reels: "8 reels a month", lines: ["All five job types", "Reel + 4:5 feed post for every job", "Captions, Google Business post, review request", "Your quote page with request alerts"] },
  { id: "pro", name: "Pro", price: 99, reels: "25 reels a month", lines: ["Everything in Starter", "See which reels bring in quote requests", "For crews posting most days"] },
] as const;

const TIMELINE = [
  { t: "0.0", k: "Hook", v: "The worst of the before, a first glimpse of the after, your name under it" },
  { t: "2.5", k: "The work", v: "Your crew's action clips, steadied, with the method on screen" },
  { t: "9.0", k: "The reveal", v: "Before wipes to after, timed to the music" },
  { t: "14", k: "Up close", v: "Push-ins where the change is biggest" },
  { t: "17", k: "Your button", v: "Before | after card, your logo, ‘Get a free quote’" },
];

const STEPS = [
  { n: "01", h: "Film it on site", p: "Open Crewreel on your phone. It tells the crew which shots to take, holds the before as a see-through guide so the after lines up, and checks the phone is level and steady." },
  { n: "02", h: "Get the reel back", p: "Crewreel cuts the clips into a 13–20 second reel: steadied, colour-corrected, with motion titles, voiceover, captions and music. You get the caption and hashtags with it." },
  { n: "03", h: "Quote requests come in", p: "Every reel links to your own quote page. Requests land on your phone, and each one shows which reel sent it." },
];

const OUTPUTS = [
  ["9:16 reel", "For Instagram Reels, Facebook Reels and TikTok"],
  ["4:5 feed post", "Text re-laid for the feed, not just cropped"],
  ["Caption + hashtags", "Written for the job and your area"],
  ["Google Business post", "Ready to paste into your profile"],
  ["Review request", "A short text to send the customer"],
  ["Quote page", "Tracked links, alerts on your phone"],
];

const JOBS = [
  ["Driveways & patios", "A clean stripe pulls across the pavers"],
  ["House washing", "The rinse runs down the wall and the green comes off"],
  ["Roofs", "The rinse runs down the tiles"],
  ["Windows", "A squeegee pull clears the glass"],
  ["Decks", "Board by board, the grey lifts"],
];

const FAQ = [
  ["Is this AI video?", "No. Every frame in your reel is footage your crew filmed on the job. Crewreel edits it: steadies it, corrects the colour, lines up the before and after and designs the titles around it. Nothing is generated or faked, because homeowners can tell, and it's your reputation."],
  ["We're not good at filming. Does that matter?", "That's what the camera screen is for. It shows each shot to take, how long to hold it, and warns about tilted, shaky or dark clips before you leave the job."],
  ["Can I use photos from jobs we've already done?", "Yes. A before and an after photo from your camera roll are enough for a first reel: it goes from the hook straight to the reveal, with your name and quote button on it. Film the next job with Crewreel to add the work itself and the full split-screen reveal."],
  ["How long does a reel take?", "You upload the clips from the job site and the reel renders in the cloud. It's waiting for you in the app, usually before you're back in the van."],
  ["Can I post it myself?", "Yes. Download the reel and post it wherever you like. The caption, hashtags and your quote link come with it."],
  ["What happens after the trial?", "You pick Starter or Pro, or stop. Nothing is charged during the 7 days."],
];

export default async function Start({ searchParams }: { searchParams: Promise<{ plan?: string }> }) {
  const { plan } = await searchParams;
  const reels = await listShowcase();
  const hero = reels[0];
  return (
    <div className="lp">
      <header className="lp-top">
        <div className="lp-wrap lp-bar">
          <span className="lp-mark">Crewreel</span>
          <a className="lp-btn sm" href="#trial">Start free trial</a>
        </div>
      </header>

      <section className="lp-hero">
        <div className="lp-wrap lp-hero-in">
          <div className="lp-hero-copy">
            <h1>Your crew films the job. You post a reel that brings in quotes.</h1>
            <p className="lp-lede">Crewreel turns phone clips from a driveway, house wash or roof job into a finished
              before-and-after reel with your name on it, ready to post the same day.</p>
            <div className="lp-cta">
              <a className="lp-btn" href="#trial">Start 7-day free trial</a>
              <a className="lp-link" href="#how">See how it works</a>
            </div>
            <p className="lp-fine">For pressure washing, soft washing and window cleaning crews.</p>
          </div>
          {hero ? (
            <figure className="lp-phone" aria-label={`Reel for ${hero.business}`}>
              <video src={hero.video} poster={hero.poster} autoPlay muted loop playsInline preload="metadata" />
              <figcaption>{hero.trade} · {hero.business}{hero.area ? `, ${hero.area}` : ""}</figcaption>
            </figure>
          ) : (
            <ol className="lp-edit" aria-label="What's in a reel">
              {TIMELINE.map(s => (
                <li key={s.k}><span className="lp-t">{s.t}s</span><b>{s.k}</b><span className="lp-v">{s.v}</span></li>
              ))}
            </ol>
          )}
        </div>
      </section>

      <section id="how" className="lp-sec">
        <div className="lp-wrap">
          <h2>How it works</h2>
          <div className="lp-steps">
            {STEPS.map(s => (
              <div key={s.n} className="lp-step"><span className="lp-n">{s.n}</span><h3>{s.h}</h3><p>{s.p}</p></div>
            ))}
          </div>
        </div>
      </section>

      <section className="lp-sec lp-alt">
        <div className="lp-wrap lp-split">
          <div>
            <h2>Real footage. Nothing faked.</h2>
            <p className="lp-body">Homeowners scroll past stock clips and AI video. What makes them ask for a quote is
              their kind of driveway, in their area, actually getting clean. Crewreel only uses what your crew filmed and
              puts the work up front: the reveal, the close-ups, then your name and a big quote button.</p>
          </div>
          <dl className="lp-list">
            {OUTPUTS.map(([k, v]) => (<div key={k}><dt>{k}</dt><dd>{v}</dd></div>))}
          </dl>
        </div>
      </section>

      <section className="lp-sec">
        <div className="lp-wrap">
          <h2>A reel made for each kind of job</h2>
          <p className="lp-sub">Each job type has its own edit and its own reveal.</p>
          <ul className="lp-jobs">
            {JOBS.map(([k, v]) => (<li key={k}><b>{k}</b><span>{v}</span></li>))}
          </ul>
        </div>
      </section>

      <section id="pricing" className="lp-sec lp-alt">
        <div className="lp-wrap">
          <h2>Pricing</h2>
          <p className="lp-sub">Both plans start with 7 days free. Cancel any time.</p>
          <div className="lp-plans">
            {PLANS.map(p => (
              <div key={p.id} className={`lp-plan${p.id === "pro" ? " pro" : ""}`}>
                <h3>{p.name}</h3>
                <p className="lp-price"><b>${p.price}</b><span>/month</span></p>
                <p className="lp-reels">{p.reels}</p>
                <ul>{p.lines.map(l => <li key={l}>{l}</li>)}</ul>
                <a className={`lp-btn${p.id === "pro" ? "" : " ghost"}`} href={`/start?plan=${p.id}#trial`}>Try {p.name} free</a>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="trial" className="lp-sec">
        <div className="lp-wrap lp-split">
          <div>
            <h2>Start your free trial</h2>
            <p className="lp-body">Tell us who you are and we&apos;ll set up your Crewreel and email you the login.
              Your first reel can come from a before and an after photo already on your phone.</p>
          </div>
          <Signup trades={[...TRADES]} plan={plan === "pro" ? "pro" : "starter"} />
        </div>
      </section>

      <section className="lp-sec lp-alt">
        <div className="lp-wrap lp-faq">
          <h2>Questions</h2>
          {FAQ.map(([q, a]) => (<details key={q}><summary>{q}</summary><p>{a}</p></details>))}
        </div>
      </section>

      <footer className="lp-foot"><div className="lp-wrap"><span className="lp-mark">Crewreel</span></div></footer>
    </div>
  );
}
