"use client";
import { useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TEMPLATES } from "@/lib/templates";
import { sendAll } from "@/lib/send";
import SlotInput, { type Current } from "../../slot";
import Words from "../../words";
import Preview from "../../preview";
import type { Look } from "@/lib/look";
import { guideOf } from "@/lib/lineup";

// Change a finished (or failed) reel: only what's different is sent, the other clips are already here.
export default function EditForm({ id, tplId, title: title0, params, feed: feed0, current, failed, look }: {
  id: string; tplId: string; title: string; params: Record<string, string>; feed: boolean;
  current: Record<string, Current>; failed: boolean; look: Look;
}) {
  const router = useRouter();
  const tpl = TEMPLATES.find(t => t.id === tplId)!;
  const [files, setFiles] = useState<Record<string, File | undefined>>({});
  const [out, setOut] = useState<string[]>([]);
  const [text, setText] = useState<Record<string, string>>(params);
  const [surface, setSurface] = useState(params.surface || tpl.surfaces?.[0].id);
  const [title, setTitle] = useState(title0);
  const [feed, setFeed] = useState(feed0);
  const [progress, setProgress] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const draft = useRef<string | null>(null);

  const shots = tpl.slots.filter(s => files[s.name]);
  const bad = tpl.slots.filter(s => current[s.name]?.bad && !files[s.name] && !out.includes(s.name));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (bad.length) return setError(`Pick ${bad.map(s => s.label).join(" and ")} again first.`);
    setError("");
    setProgress(0);
    try {
      if (shots.length) {
        if (!draft.current) {
          const d = await fetch("/api/drafts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ for: id }) });
          const b = await d.json().catch(() => ({}));
          if (!d.ok) throw new Error(b.error || "Couldn't start the upload. Try again.");
          draft.current = b.id as string;
        }
        await sendAll(draft.current!, shots.map(s => ({ slot: s.name, file: files[s.name]! })), setProgress, setNote);
      }
      const r = await fetch(`/api/jobs/${id}`, {
        method: "PATCH", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft: shots.length ? draft.current : undefined, remove: out, title, fields: text, surface, feed,
          filmed: Object.fromEntries(shots.map(s => [s.name, guideOf(files[s.name]?.name)]).filter(([, g]) => g)) }),
      });
      const b = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(b.error || "Couldn't start the render. Try again.");
      router.push(`/jobs/${id}`);
      router.refresh();
    } catch (err) {
      setProgress(null);
      setNote("");
      const msg = (err as Error).message;
      if (/expired/i.test(msg)) draft.current = null;
      setError(msg === "Connection dropped." ? "No signal for a while. What's sent is kept: press the button again to carry on." : msg);
    }
  }

  // a clip that didn't open is why they're here: shots first then
  const anyBad = Object.values(current).some(c => c.bad);
  const wordsPart = (
      <section key="words" className="section">
        <h2>Words</h2>
        <p className="muted small">Leave a line blank to use the suggestion. The voiceover reads the suggested lines, so a line you rewrite shows on screen and the voice stays quiet there.</p>
        <div className="stack">
          <Preview tpl={tpl} look={look} text={text} surfaceId={surface} files={files} current={current} out={out} />
          <Words tpl={tpl} text={text} onText={setText} surfaceId={surface} onSurface={setSurface} />
        </div>
      </section>
  );
  const shotsPart = (
      <section key="shots" className="section">
        <h2>Shots</h2>
        <p className="muted small">Swap any clip or photo for a better one.</p>
        <div className="slots">
          {tpl.slots.map(s => (
            <SlotInput key={s.name} slot={s} file={files[s.name]} current={current[s.name]} removed={out.includes(s.name)}
              onPick={f => { setFiles(p => ({ ...p, [s.name]: f })); setOut(p => p.filter(x => x !== s.name)); }}
              onRemove={s.optional && current[s.name] ? () => {
                setFiles(p => ({ ...p, [s.name]: undefined }));
                setOut(p => p.includes(s.name) ? p.filter(x => x !== s.name) : [...p, s.name]);
              } : undefined} />
          ))}
        </div>
      </section>
  );

  return (
    <form onSubmit={submit} style={{ maxWidth: 720 }}>
      <h1>{failed ? "Fix this reel" : "Change this reel"}</h1>
      <p className="muted" style={{ marginTop: 6 }}>Change only what you want different. Your other clips are already here.</p>

      {anyBad ? [shotsPart, wordsPart] : [wordsPart, shotsPart]}

      <section className="section stack">
        <label className="field"><span>Job name</span>
          <input type="text" value={title} maxLength={60} onChange={e => setTitle(e.target.value)} />
          <small>Only you see this.</small>
        </label>
        <label className="check">
          <input type="checkbox" checked={feed} onChange={e => setFeed(e.target.checked)} />
          <span><b>Also make a 4:5 feed version</b><small className="muted">For Facebook and Instagram feed posts. Adds about 2 minutes.</small></span>
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        {progress !== null ? (
          <div className="stack">
            <div className="bar"><i style={{ width: `${Math.round(progress * 100)}%` }} /></div>
            <p className="muted small" aria-live="polite">{note || (shots.length ? `Uploading… ${Math.round(progress * 100)}%. Keep this page open.` : "Saving…")}</p>
          </div>
        ) : (
          <div className="row">
            <button className="btn" type="submit">{failed ? "Make my reel" : "Make the new version"}</button>
            <Link className="btn ghost" href={`/jobs/${id}`}>Cancel</Link>
          </div>
        )}
      </section>
    </form>
  );
}
