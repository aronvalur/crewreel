"use client";
import { useEffect, useState } from "react";
import type { Template } from "@/lib/templates";
import type { Look } from "@/lib/look";
import type { Current } from "./slot";

const isVideo = (f: File) => f.type.startsWith("video/") || /\.(mov|mp4|m4v|webm|mkv)$/i.test(f.name);

// One still of the reel: the crew's shot, and the template's own graphics over it (api/preview).
function Still({ src, label, title, hash }: { src?: Current; label: string; title: string; hash: string }) {
  const [broken, setBroken] = useState(false);               // a HEIC in Chrome: words on a plain ground
  useEffect(() => setBroken(false), [src?.url]);
  return (
    <figure className="still">
      <div className="still-f">
        {src && !broken && (src.video ? <video src={src.url + "#t=0.5"} muted playsInline preload="metadata" onError={() => setBroken(true)} />
          : <img src={src.url} alt="" onError={() => setBroken(true)} />)}
        <iframe src={`/api/preview/${title}/index.html#${hash}`} title={label} tabIndex={-1} aria-hidden="true" scrolling="no" />
      </div>
      <figcaption className="muted small">{label}</figcaption>
    </figure>
  );
}

// The words as the reel will set them, updated as the crew types.
export default function Preview({ tpl, look, text, surfaceId, files, current = {}, out = [] }: {
  tpl: Template; look: Look; text: Record<string, string>; surfaceId?: string;
  files: Record<string, File | undefined>; current?: Record<string, Current>; out?: string[];
}) {
  const [urls, setUrls] = useState<Record<string, Current>>({});
  useEffect(() => {
    const made: Record<string, Current> = {};
    for (const [slot, f] of Object.entries(files)) if (f) made[slot] = { url: URL.createObjectURL(f), video: isVideo(f) };
    setUrls(made);
    return () => Object.values(made).forEach(m => URL.revokeObjectURL(m.url));
  }, [files]);
  const shot = (slot?: string) => !slot || out.includes(slot) ? undefined : urls[slot] || (current[slot]?.bad ? undefined : current[slot]);
  const action = tpl.slots.map(s => s.name).find(s => s.startsWith("action") && shot(s));

  const words = Object.fromEntries(tpl.fields.map(f => [f.name, (text[f.name] || "").trim()]).filter(([, v]) => v));
  const now = JSON.stringify({ ...words, surface: surfaceId, ...look });
  const [said, setSaid] = useState(now);                     // settle first: every change reloads the frames
  useEffect(() => { const t = setTimeout(() => setSaid(now), 450); return () => clearTimeout(t); }, [now]);
  const hash = (at: string) => encodeURIComponent(JSON.stringify({ ...JSON.parse(said), at }));

  return (
    <div>
    <div className="stills" aria-label="How it will look">
      <Still key={tpl.id + "h"} title={tpl.id} src={shot("before")} label="Opening" hash={hash("hook")} />
      {action && <Still key={tpl.id + "m"} title={tpl.id} src={shot(action)} label="At work" hash={hash("method")} />}
      {tpl.fields.some(f => f.name === "result") && <Still key={tpl.id + "r"} title={tpl.id} src={shot("after")} label="Result" hash={hash("result")} />}
    </div>
    <p className="muted small">Your words as the reel sets them. The framing may shift a little.</p>
    </div>
  );
}
