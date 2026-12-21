"use client";
import { useEffect, useState } from "react";
import type { Slot } from "@/lib/templates";
import Camera from "./new/camera";

const mb = (n: number) => n < 100 * 1024 ? "<0.1 MB" : (n / 1024 / 1024).toFixed(n > 10 * 1024 * 1024 ? 0 : 1) + " MB";

// One shot of the job: what to film, or the clip that was picked (`file`) / is already in the reel (`current`).
export type Current = { url: string; video: boolean; bad?: boolean };   // bad: the renderer couldn't open it

export default function SlotInput({ slot, file, current, removed, ghost, onPick, onRemove }: {
  slot: Slot; file?: File; current?: Current; removed?: boolean; ghost?: File;
  onPick: (f?: File) => void; onRemove?: () => void;       // onRemove: this (optional) shot can be left out
}) {
  const [filming, setFilming] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!file) return setUrl(current && !current.bad && !removed ? current.url : null);
    const u = URL.createObjectURL(file);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file, current, removed]);
  const isVideo = file ? file.type.startsWith("video/") || /\.(mov|mp4|m4v|webm|mkv)$/i.test(file.name) : !!current?.video;
  const has = !!file || (!!current && !removed);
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
    <label className={`drop${has ? " filled" : ""}`}>
      <input type="file" accept={slot.kind === "video" ? "video/*" : "video/*,image/*"}
        onChange={e => { const f = e.target.files?.[0]; if (f) onPick(f); e.target.value = ""; }} />
      <div className="pv">
        {url ? (isVideo ? <video src={url + "#t=0.5"} muted playsInline preload="metadata"
          onLoadedMetadata={e => { const v = e.currentTarget; setMeta({ dur: v.duration, w: v.videoWidth, h: v.videoHeight }); }} /> : noPreview ? "Photo added" : <img src={url} alt="" onError={() => setNoPreview(true)} />) : "9:16"}
      </div>
      <div>
        <b>{slot.label}</b>{slot.optional && <span className="muted small"> · optional</span>}
        <p className="muted small">{file ? `${current ? "New: " : ""}${file.name} · ${mb(file.size)}`
          : removed ? "Left out of the reel."
          : current ? (current.bad ? null : "In the reel now.") : slot.hint}</p>
        {current?.bad && !file && !removed && <p className="small warn">⚠ We couldn&apos;t open this one. Pick it again or use another.</p>}
        {notes.map(n => <p key={n} className="small warn">⚠ {n}</p>)}
      </div>
      <span className="drop-acts">
        <button type="button" className={`btn sm${has ? " ghost" : ""}`} onClick={e => { e.preventDefault(); setFilming(true); }}>
          {has ? "Refilm" : "Film"}</button>
        <span className="btn ghost sm">{has ? "Change" : "Choose"}</span>
        {onRemove && (has || removed) && (
          <button type="button" className="btn ghost sm" onClick={e => { e.preventDefault(); onRemove(); }}>
            {removed ? "Put back" : "Leave out"}</button>
        )}
      </span>
    </label>
    </>
  );
}

