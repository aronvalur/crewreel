"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { TEMPLATES, type Slot } from "@/lib/templates";
import { keepClip, keptClips, forgetClips } from "@/lib/keep";
import Camera from "./camera";
import { sendClip } from "@/lib/send";

const mb = (n: number) => n < 100 * 1024 ? "<0.1 MB" : (n / 1024 / 1024).toFixed(n > 10 * 1024 * 1024 ? 0 : 1) + " MB";

function SlotInput({ slot, file, ghost, onPick }: { slot: Slot; file?: File; ghost?: File; onPick: (f?: File) => void }) {
  const [filming, setFilming] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!file) return setUrl(null);
    const u = URL.createObjectURL(file);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  const isVideo = file?.type.startsWith("video/") || /\.(mov|mp4|m4v|webm|mkv)$/i.test(file?.name || "");
  // Same rules the renderer's footage check uses (render/ingest.py), said before the upload, not after.
  const [meta, setMeta] = useState<{ dur: number; w: number; h: number } | null>(null);
  useEffect(() => setMeta(null), [file]);
  // Chrome / Android can't show a HEIC (iPhone) photo in an <img>; the renderer reads it fine, so say so, no broken icon
  const [noPreview, setNoPreview] = useState(false);
  useEffect(() => setNoPreview(false), [file]);
  const notes: string[] = [];
  if (meta && isVideo) {
    if (slot.min && meta.dur > 0 && meta.dur < slot.min * .8)
      notes.push(`${meta.dur.toFixed(1)} s: needs ~${slot.min} s, will play slow-mo`);
    if (meta.w > meta.h * 1.1) notes.push("Sideways: we'll crop it to vertical");
    if (Math.min(meta.w, meta.h) > 0 && Math.min(meta.w, meta.h) < 700) notes.push("Low resolution: will look soft");
  }
  return (
    <>
    {filming && <Camera slot={slot} ghost={ghost} onClose={() => setFilming(false)}
      onDone={f => { setFilming(false); onPick(f); }} />}
    <label className={`drop${file ? " filled" : ""}`}>
      <input type="file" accept={slot.kind === "video" ? "video/*" : "video/*,image/*"}
        onChange={e => onPick(e.target.files?.[0])} />
      <div className="pv">
        {url ? (isVideo ? <video src={url + "#t=0.5"} muted playsInline preload="metadata"
          onLoadedMetadata={e => { const v = e.currentTarget; setMeta({ dur: v.duration, w: v.videoWidth, h: v.videoHeight }); }} /> : noPreview ? "Photo added" : <img src={url} alt="" onError={() => setNoPreview(true)} />) : "9:16"}
      </div>
      <div>
        <b>{slot.label}</b>{slot.optional && <span className="muted small"> · optional</span>}
        <p className="muted small">{file ? `${file.name} · ${mb(file.size)}` : slot.hint}</p>
        {notes.map(n => <p key={n} className="small warn">⚠ {n}</p>)}
      </div>
      <span className="drop-acts">
        <button type="button" className="btn sm" onClick={e => { e.preventDefault(); setFilming(true); }}>
          {file ? "Refilm" : "Film"}</button>
        <span className="btn ghost sm">{file ? "Change" : "Choose"}</span>
      </span>
    </label>
    </>
  );
}

// the job-name example follows the job (was "Driveway, Kópavogur" on every template)
const JOB_NOUN: Record<string, string> = { driveway: "Driveway", "house-wash": "House wash", roof: "Roof", windows: "Windows", deck: "Deck" };

export default function NewReel() {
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
  const missing = tpl.slots.filter(s => !s.optional && !files[s.name]);
  // clips stay on the phone between visits (film the before on arrival, the after when done)
  useEffect(() => {
    let alive = true;
    keptClips(tplId, tpl.slots.map(s => s.name)).then(k => { if (alive && Object.keys(k).length) setFiles(k); });
    return () => { alive = false; };
  }, [tplId]);  // eslint-disable-line react-hooks/exhaustive-deps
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
      const todo = tpl.slots.filter(s => files[s.name]).map(s => ({ slot: s, file: files[s.name]! }));
      const total = todo.reduce((n, t) => n + t.file.size, 0) || 1;
      let done = 0;
      for (const t of todo) {
        await sendClip(id, t.slot.name, t.file, loaded => setProgress((done + loaded) / total), setNote);
        done += t.file.size;
      }
      const r = await fetch("/api/jobs", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft: id, template: tpl.id, title, fields: text, feed, surface: surface?.id }),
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
              <input type="radio" name="template" checked={t.id === tplId} onChange={() => { setTplId(t.id); setFiles({}); }} />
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
          cleans the picture on screen.</p>
        <div className="slots">
          {tpl.slots.map(s => (
            <SlotInput key={tpl.id + s.name} slot={s} file={files[s.name]}
              ghost={s.name === "after" ? files.before : undefined} onPick={f => pick(s.name, f)} />
          ))}
        </div>
      </section>

      <section className="section">
        <h2>3. Words</h2>
        <p className="muted small">Optional. Leave blank to use the suggestions. The voiceover reads the suggested lines, so a line you rewrite shows on screen and the voice stays quiet there.</p>
        <div className="stack">
          <label className="field"><span>Job name</span>
            <input type="text" value={title} maxLength={60} placeholder={`${surface && surface.id !== "siding" ? surface.label.split(" /")[0] : JOB_NOUN[tpl.id]}, 14 Oak Street`}
              onChange={e => setTitle(e.target.value)} />
            <small>Only you see this.</small>
          </label>
          {tpl.surfaces && (
            <label className="field"><span>What did you wash?</span>
              <select value={surface?.id} onChange={e => setSurfaceId(e.target.value)}>
                {tpl.surfaces.map(s => <option key={s.id} value={s.id}>{s.label}</option>)}
              </select>
              <small>Sets the suggested opening line and method below.</small>
            </label>
          )}
          {tpl.fields.map(f => (
            <label key={tpl.id + f.name} className="field"><span>{f.label}</span>
              <textarea rows={2} maxLength={f.max}
                placeholder={(surface && (f.name === "hook" || f.name === "method") ? surface[f.name] : f.placeholder)} value={text[f.name] || ""}
                onChange={e => setText(prev => ({ ...prev, [f.name]: e.target.value }))} />
              {f.hint && <small>{f.hint}</small>}
            </label>
          ))}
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
