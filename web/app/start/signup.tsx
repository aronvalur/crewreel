"use client";
// Trial form. Keeps the ad's tracking params (utm_*, fbclid) with the sign-up so ads can be judged by sign-ups.
import { useEffect, useRef, useState } from "react";

const SRC = ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "fbclid", "ref"];

export default function Signup({ trades, plan: initial }: { trades: string[]; plan: "starter" | "pro" }) {
  const [plan, setPlan] = useState(initial);
  const [state, setState] = useState<"idle" | "sending" | "done">("idle");
  const [error, setError] = useState("");
  const src = useRef<Record<string, string>>({});

  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    for (const k of SRC) { const v = q.get(k); if (v) src.current[k] = v; }
    if (q.get("plan") === "pro" || q.get("plan") === "starter") setPlan(q.get("plan") as "starter" | "pro");
  }, []);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(""); setState("sending");
    const f = Object.fromEntries(new FormData(e.currentTarget).entries());
    try {
      const r = await fetch("/api/signups", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...f, plan, src: src.current }) });
      if (r.ok) { setState("done"); return; }
      setError((await r.json().catch(() => ({}))).error || "Something went wrong. Try again.");
    } catch {
      setError("No connection. Check your signal and try again.");
    }
    setState("idle");
  }

  if (state === "done") {
    return (
      <div className="lp-form lp-done" role="status">
        <h3>You&apos;re in.</h3>
        <p>We&apos;ll email your login within one working day. Until then, keep the before shots of your next job: the
          dirtier, the better.</p>
      </div>
    );
  }

  return (
    <form className="lp-form" onSubmit={submit} noValidate>
      <fieldset className="lp-plan-pick">
        <legend>Plan</legend>
        {(["starter", "pro"] as const).map(p => (
          <label key={p} className={plan === p ? "on" : ""}>
            <input type="radio" name="planPick" checked={plan === p} onChange={() => setPlan(p)} />
            <b>{p === "pro" ? "Pro" : "Starter"}</b><span>{p === "pro" ? "$99 · 25 reels" : "$49 · 8 reels"}</span>
          </label>
        ))}
      </fieldset>
      <label className="lp-f"><span>Your name</span><input name="name" autoComplete="name" required /></label>
      <label className="lp-f"><span>Business name</span><input name="business" autoComplete="organization" required /></label>
      <label className="lp-f"><span>Email</span><input name="email" type="email" autoComplete="email" inputMode="email" required /></label>
      <div className="lp-two">
        <label className="lp-f"><span>Phone <i>optional</i></span><input name="phone" type="tel" autoComplete="tel" /></label>
        <label className="lp-f"><span>Country</span><input name="country" autoComplete="country-name" /></label>
      </div>
      <label className="lp-f"><span>Main work</span>
        <select name="trade" defaultValue="">
          <option value="" disabled>Choose one</option>
          {trades.map(t => <option key={t}>{t}</option>)}
        </select>
      </label>
      <input name="website" tabIndex={-1} autoComplete="off" className="lp-hp" aria-hidden="true" />
      {error && <p className="lp-err" role="alert">{error}</p>}
      <button className="lp-btn wide" disabled={state === "sending"}>{state === "sending" ? "Sending…" : "Start 7-day free trial"}</button>
      <p className="lp-fine">No card needed for the trial.</p>
    </form>
  );
}
