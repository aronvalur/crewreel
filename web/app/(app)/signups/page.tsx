// Trial sign-ups from the landing page (/start), newest first, with the ad they came from.
// Behind sign-in. Until accounts + Stripe exist, each one is set up by hand from here.
import { listSignups } from "@/lib/signups";

export const dynamic = "force-dynamic";

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const source = (s: Record<string, string>) =>
  [s.utm_source, s.utm_campaign, s.utm_content].filter(Boolean).join(" · ") || (s.fbclid ? "Facebook / Instagram ad" : "Direct");

export default async function Signups() {
  const list = await listSignups();
  return (
    <>
      <div className="head">
        <div>
          <h1>Trial sign-ups</h1>
          <p className="muted">From the landing page at /start. {list.length} so far.</p>
        </div>
      </div>
      {list.length === 0 ? (
        <div className="card muted">No sign-ups yet. They appear here as soon as someone fills in the trial form.</div>
      ) : (
        <div className="stack">
          {list.map(s => (
            <div key={s.id} className="card">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <h2>{s.business}</h2>
                <span className="muted small">{when(s.createdAt)}</span>
              </div>
              <p style={{ marginTop: 6 }}>{s.name} · <a href={`mailto:${s.email}`}>{s.email}</a>{s.phone && <> · {s.phone}</>}</p>
              <p className="muted small" style={{ marginTop: 4 }}>
                {s.plan === "pro" ? "Pro" : "Starter"}{s.trade && ` · ${s.trade}`}{s.country && ` · ${s.country}`} · {source(s.src)}
              </p>
            </div>
          ))}
        </div>
      )}
    </>
  );
}
