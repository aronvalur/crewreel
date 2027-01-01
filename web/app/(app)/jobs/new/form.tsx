"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { TEMPLATES } from "@/lib/templates";
import { keepClip, keptClips, forgetClips } from "@/lib/keep";
import { sendAll } from "@/lib/send";
import SlotInput from "../slot";
import Words from "../words";
import Preview from "../preview";
import type { Look } from "@/lib/look";
import { guideOf } from "@/lib/lineup";

// the job-name example follows the job (was "Driveway, Kópavogur" on every template)
const JOB_NOUN: Record<string, string> = { driveway: "Driveway", "house-wash": "House wash", roof: "Roof", windows: "Windows", deck: "Deck" };

function isPhoto(f: File) {
  return f.type.startsWith("image/") || /\.(jpe?g|png|webp|heic)$/i.test(f.name);
}

export default function NewReel({ look }: { look: Look }) {
  const router = useRouter();
  const [tplId, setTplId] = useState(TEMPLATES[0].id);
  const [files, setFiles] = useState<Record<string, File | undefined>>({});
  const [text, setText] = useState<Record<string, string>>({});
  const [surfaceId, setSurfaceId] = useState("");
  const [title, setTitle] = useState("");
  const [feed, setFeed] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState("");
  const tpl = TEMPLATES.find(t => t.id === tplId)!;
  const surface = tpl.surfaces?.find(s => s.id === surfaceId) || tpl.surfaces?.[0];
  // a before / after collage (one picture with both) goes in Before alone: the renderer splits it (render/collage.py)
  const collage = !files.after && !!files.before && isPhoto(files.before);
  const missing = tpl.slots.filter(s => !s.optional && !files[s.name] && !(s.name === "after" && collage));
  // clips stay on the phone between visits (film the before on arrival, the after when done)
  useEffect(() => {
    let alive = true;
    keptClips(tplId, tpl.slots.map(s => s.name)).then(k => { if (alive && Object.keys(k).length) setFiles(prev => ({ ...k, ...prev })); });
    return () => { alive = false; };
  }, [tplId]);  // eslint-disable-line react-hooks/exhaustive-deps
  // another style after picking: the before and after are the same job, so they come along (the steps differ per style)
  function restyle(id: typeof tplId) {
    const both = Object.fromEntries(["before", "after"].filter(s => files[s]).map(s => [s, files[s]]));
    Object.entries(both).forEach(([s, f]) => { keepClip(id, s, f); keepClip(tplId, s); });   // moved, not copied: a copy would turn up in a later job
    setFiles(both);
    setTplId(id);
  }
  const pick = (slot: string, f?: File) => { setFiles(prev => ({ ...prev, [slot]: f })); keepClip(tplId, slot, f); };

  // Clips go up one by one in resumable chunks (lib/send.ts): a dropped signal on site retries from
  // where it stopped, and pressing the button again after a failure reuses the same draft.
  const draft = useRef<string | null>(null);
  const [note, setNote] = useState("");
  // monthly allowance (lib/plan.ts): say so before anyone films for a reel they can't make this month
  const [quota, setQuota] = useState<{ blocked: boolean; message: string; left: number; enforced: boolean } | null>(null);
  useEffect(() => { fetch("/api/usage").then(r => r.ok ? r.json() : null).then(setQuota).catch(() => {}); }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (missing.length) return setError(`Still missing: ${missing.map(s => s.label).join(", ")}.`);
    setError("");
    setProgress(0);
    try {
      if (!draft.current) {
        const d = await fetch("/api/drafts", { method: "POST" });
        if (!d.ok) throw new Error((await d.json().catch(() => ({}))).error || "Couldn't start the upload. Try again.");
        draft.current = (await d.json()).id as string;
      }
      const id = draft.current;
      await sendAll(id, tpl.slots.filter(s => files[s.name]).map(s => ({ slot: s.name, file: files[s.name]! })), setProgress, setNote);
      const r = await fetch("/api/jobs", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft: id, template: tpl.id, title, fields: text, feed, surface: surface?.id,
          // takes filmed on the before's ghost: what the guide said at record time (the reel's tip says it back)
          filmed: Object.fromEntries(tpl.slots.map(s => [s.name, guideOf(files[s.name]?.name)]).filter(([, g]) => g)) }),
      });
      const body = await r.json().catch(() => ({}));
      if (r.status !== 201) throw new Error(body.error || "Couldn't start the render. Try again.");
      await forgetClips(tpl.id, tpl.slots.map(s => s.name));
      router.push(`/jobs/${id}`);
    } catch (err) {
      setProgress(null);
      setNote("");
      const msg = (err as Error).message;
      if (/expired/i.test(msg)) draft.current = null;            // start a fresh draft next time
      setError(msg === "Connection dropped." ? "No signal for a while. What's sent is kept: press the button again to carry on." : msg);
    }
  }

  return (
    <form onSubmit={submit} style={{ maxWidth: 720 }}>
      <h1>New reel</h1>
      <p className="muted" style={{ marginTop: 6 }}>Three steps. Takes about a minute once you have the clips.
        Photos from a past job work too: a before and an after are enough.</p>
      {quota?.blocked && (
        <div className="card limit" role="status" style={{ marginTop: 20 }}>
          <h2>No reels left this month</h2>
          <p className="muted" style={{ marginTop: 6 }}>{quota.message} Clips you film now stay on this phone until then.</p>
        </div>
      )}
      {quota && !quota.blocked && quota.enforced && quota.left <= 2 && (
        <p className="muted small" style={{ marginTop: 10 }}>{quota.left === 1 ? "1 reel" : `${quota.left} reels`} left this month.</p>
      )}

      <section className="section">
        <h2>1. Style</h2>
        <p className="muted small">Pick the reel that fits the job.</p>
        <div className="choices">
          {TEMPLATES.map(t => (
            <label key={t.id} className="choice">
              <input type="radio" name="template" checked={t.id === tplId} onChange={() => restyle(t.id)} />
              <b>{t.title}</b>
              <p className="muted small" style={{ marginTop: 4 }}>{t.length} · {t.blurb}</p>
            </label>
          ))}
        </div>
      </section>

      <section className="section">
        <h2>2. Footage</h2>
        <p className="muted small">Phone upright. Before and after from the same spot so we can line them up. Film here and we&apos;ll
          guide you; clips stay on this phone until you send them, so you can film the after later. Photos and
          sideways clips from a past job work too: when the before and after were taken from about the same place, the reel
          cleans the picture on screen. Only have a before / after collage? Put it in Before and leave After empty: we
          split it.</p>
        <div className="slots">
          {tpl.slots.map(s => (
            <SlotInput key={tpl.id + s.name} slot={s} file={files[s.name]}
              ghost={s.name === "after" ? files.before : undefined} onPick={f => pick(s.name, f)} />
          ))}
        </div>
        {collage && <p className="muted small">One picture with the before and the after side by side? We&apos;ll split it.</p>}
      </section>

      <section className="section">
        <h2>3. Words</h2>
        <p className="muted small">Optional. Leave blank to use the suggestions. The voiceover reads the suggested lines, so a line you rewrite shows on screen and the voice stays quiet there.</p>
        <div className="stack">
          <label className="field"><span>Job name</span>
            <input type="text" value={title} maxLength={60} placeholder={`${surface && surface !== tpl.surfaces?.[0] ? surface.label.split(" /")[0] : JOB_NOUN[tpl.id]}, 14 Oak Street`}
              onChange={e => setTitle(e.target.value)} />
            <small>Only you see this.</small>
          </label>
          <Preview tpl={tpl} look={look} text={text} surfaceId={surface?.id} files={files} />
          <Words tpl={tpl} text={text} onText={setText} surfaceId={surface?.id} onSurface={setSurfaceId} />
        </div>
      </section>

      <section className="section stack">
        <label className="check">
          <input type="checkbox" checked={feed} onChange={e => setFeed(e.target.checked)} />
          <span><b>Also make a 4:5 feed version</b><small className="muted">For Facebook and Instagram feed posts. Adds about 2 minutes.</small></span>
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        {progress !== null ? (
          <div className="stack">
            <div className="bar"><i style={{ width: `${Math.round(progress * 100)}%` }} /></div>
            <p className="muted small" aria-live="polite">{note || `Uploading… ${Math.round(progress * 100)}%. Keep this page open.`}</p>
          </div>
        ) : (
          <button className="btn" type="submit">Make my reel</button>
        )}
      </section>
    </form>
  );
}
